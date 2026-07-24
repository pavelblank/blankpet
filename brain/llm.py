"""
BLANKPET Brain — Multi-Provider LLM Engine
===========================================
Auto-failover chain: Primary → Secondary → ... → Ollama (local fallback)
Health checks, rate limiting, and provider status tracking.
Ported patterns from Local NotebookLM and FinancialPET.
"""

import json
import time
import asyncio
import logging
from pathlib import Path
from typing import Optional, AsyncGenerator
from dataclasses import dataclass, field

import httpx

logger = logging.getLogger("blankpet.brain")

try:
    import ollama
    HAS_OLLAMA = True
except ImportError:
    ollama = None
    HAS_OLLAMA = False
    logger.warning("ollama package not installed - Ollama provider will be unavailable")

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"
PROVIDERS_FILE = CONFIG_DIR / "providers.json"


def _ollama_client(base_url: str = ""):
    """Ollama client bound to the configured address.

    Module-level ollama.chat() reads OLLAMA_HOST from the environment. That
    variable is commonly set to 0.0.0.0 to make the Ollama *server* listen on
    every interface — but the client then tries to CONNECT to 0.0.0.0, which is
    not a routable destination, and every call died with "Failed to connect to
    Ollama" while the server was running perfectly well on 127.0.0.1. Passing the
    host explicitly also means the base_url in providers.json finally matters.
    """
    host = (base_url or "").strip() or "http://127.0.0.1:11434"
    if host in ("http://0.0.0.0:11434", "0.0.0.0", "http://0.0.0.0"):
        host = "http://127.0.0.1:11434"
    return ollama.Client(host=host)


@dataclass
class ProviderStatus:
    """Runtime status of a single provider."""
    id: str
    name: str
    model: str
    type: str
    priority: int
    enabled: bool
    is_fallback: bool = False
    healthy: bool = True
    last_health_check: float = 0.0
    consecutive_failures: int = 0
    rate_limit_remaining: int = 60
    rate_limit_reset: float = 0.0


class ProviderManager:
    """Manages LLM providers with auto-failover, health checks, and rate limiting."""

    def __init__(self, config_path: Path = PROVIDERS_FILE):
        self.config_path = config_path
        self.providers: list[ProviderStatus] = []
        self._current_index: int = 0
        self._lock = asyncio.Lock()
        self._health_task: Optional[asyncio.Task] = None
        self._load_providers()

    def _load_providers(self):
        """Load provider config from JSON file."""
        if not self.config_path.exists():
            logger.warning(f"Providers file not found: {self.config_path}")
            return

        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
            raw_providers = data.get("providers", [])
            settings = data.get("settings", {})

            self.providers = []
            for p in sorted(raw_providers, key=lambda x: x.get("priority", 99)):
                if p.get("enabled", False):
                    self.providers.append(ProviderStatus(
                        id=p["id"],
                        name=p["name"],
                        model=p["model"],
                        type=p["type"],
                        priority=p.get("priority", 99),
                        enabled=True,
                        is_fallback=p.get("is_fallback", False),
                    ))

            # Sort by priority (1 = highest)
            self.providers.sort(key=lambda p: p.priority)
            logger.info(f"Loaded {len(self.providers)} providers: {[p.name for p in self.providers]}")

        except Exception as e:
            logger.error(f"Failed to load providers: {e}")

    @property
    def current(self) -> Optional[ProviderStatus]:
        """Get currently active provider."""
        if 0 <= self._current_index < len(self.providers):
            return self.providers[self._current_index]
        return None

    async def health_check_all(self):
        """Check health of all providers asynchronously."""
        async with self._lock:
            for provider in self.providers:
                try:
                    healthy = await self._check_single(provider)
                    provider.healthy = healthy
                    provider.last_health_check = time.time()
                    if not healthy:
                        provider.consecutive_failures += 1
                    else:
                        provider.consecutive_failures = 0
                except Exception as e:
                    provider.healthy = False
                    provider.consecutive_failures += 1
                    logger.debug(f"Health check failed for {provider.name}: {e}")

    async def _check_single(self, provider: ProviderStatus) -> bool:
        """Check if a single provider is reachable."""
        try:
            config = await self._load_provider_config(provider.id)
            if not config:
                return False
            base_url = config.get("base_url", "")
            api_key = config.get("api_key", "")

            if provider.type == "ollama":
                async with httpx.AsyncClient(timeout=5.0) as client:
                    r = await client.get(f"{base_url}/api/tags")
                    return r.status_code == 200
            elif provider.type == "openai":
                if not api_key:
                    return False
                async with httpx.AsyncClient(timeout=5.0) as client:
                    headers = {"Authorization": f"Bearer {api_key}"}
                    r = await client.get(f"{base_url}/models", headers=headers)
                    return r.status_code == 200
            elif provider.type == "anthropic":
                if not api_key:
                    return False
                async with httpx.AsyncClient(timeout=5.0) as client:
                    headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01"}
                    r = await client.get(f"{base_url}/models", headers=headers)
                    return r.status_code == 200
            elif provider.type == "google":
                async with httpx.AsyncClient(timeout=5.0) as client:
                    r = await client.get(f"{base_url}/models")
                    return r.status_code == 200
            return False
        except Exception:
            return False

    async def _load_provider_config(self, provider_id: str) -> Optional[dict]:
        """Load full config for a specific provider from file."""
        try:
            data = json.loads(PROVIDERS_FILE.read_text(encoding="utf-8"))
            for p in data.get("providers", []):
                if p["id"] == provider_id:
                    return p
        except Exception:
            pass
        return None

    async def chat(
        self,
        messages: list[dict],
        temperature: float = 0.7,
        max_tokens: int = 4096,
        stream: bool = False,
    ) -> str:
        """Send a chat completion through the provider chain with auto-failover.

        Tries each provider in priority order. Falls back to Ollama if all fail.
        """
        errors = []
        start_idx = self._current_index

        for offset in range(len(self.providers)):
            idx = (start_idx + offset) % len(self.providers)
            provider = self.providers[idx]

            if not provider.healthy:
                continue

            config = await self._load_provider_config(provider.id)
            if not config:
                continue

            try:
                # Remember who actually served the request, so `current` (which
                # the admin page and /api/smart-answer report) names the provider
                # that answered rather than whichever one happens to be first.
                self._current_index = idx
                if provider.type == "ollama":
                    return await self._chat_ollama(config, messages, stream)
                elif provider.type == "openai":
                    return await self._chat_openai(config, messages, temperature, max_tokens, stream)
                elif provider.type == "anthropic":
                    return await self._chat_anthropic(config, messages, temperature, max_tokens, stream)
                elif provider.type == "google":
                    return await self._chat_google(config, messages, temperature, max_tokens, stream)
                else:
                    errors.append(f"{provider.name}: Unknown type {provider.type}")
            except Exception as e:
                errors.append(f"{provider.name}: {e}")
                provider.consecutive_failures += 1
                if provider.consecutive_failures >= 3:
                    provider.healthy = False
                continue

        # Final fallback: direct Ollama call
        if HAS_OLLAMA:
            try:
                logger.warning("All providers failed, attempting Ollama direct fallback")
                # Read the list from providers.json rather than hardcoding it.
                # The hardcoded names had drifted from what Ollama actually has
                # installed, so this "last resort" could never succeed — every
                # model in the list 404'd and the chat failed with a misleading
                # "No local models available".
                fallback_models = []
                ollama_base_url = ""
                try:
                    data = json.loads(PROVIDERS_FILE.read_text(encoding="utf-8"))
                    for p in data.get("providers", []):
                        if p.get("type") == "ollama":
                            fallback_models = p.get("fallback_models") or [p.get("model")]
                            ollama_base_url = p.get("base_url", "")
                            break
                except Exception:
                    pass
                fallback_models = [m for m in fallback_models if m] or ["llama3.2:3b"]
                client = _ollama_client(ollama_base_url)
                for model in fallback_models:
                    try:
                        response = client.chat(model=model, messages=messages)
                        return response.message.content
                    except Exception:
                        continue
            except Exception as e:
                errors.append(f"Ollama fallback: {e}")
        else:
            errors.append("Ollama not installed - cannot use local fallback")

        raise RuntimeError(
            "All AI providers failed. No local models available.\n"
            + "\n".join(errors)
        )

    async def _chat_openai(
        self, config: dict, messages: list[dict],
        temperature: float, max_tokens: int, stream: bool
    ) -> str:
        """Call OpenAI-compatible API."""
        api_key = config.get("api_key", "") or self._get_env_key("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("No API key for OpenAI provider")

        base_url = config.get("base_url", "https://api.openai.com/v1")
        model = config.get("model", "gpt-4o-mini")

        async with httpx.AsyncClient(timeout=config.get("timeout", 30)) as client:
            payload = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }
            r = await client.post(
                f"{base_url}/chat/completions",
                json=payload,
                headers=headers,
            )
            r.raise_for_status()
            data = r.json()
            return data["choices"][0]["message"]["content"]

    async def _chat_anthropic(
        self, config: dict, messages: list[dict],
        temperature: float, max_tokens: int, stream: bool
    ) -> str:
        """Call Anthropic Claude API."""
        api_key = config.get("api_key", "") or self._get_env_key("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("No API key for Anthropic")

        base_url = config.get("base_url", "https://api.anthropic.com/v1")
        model = config.get("model", "claude-3-5-sonnet-20241022")

        # Convert to Anthropic format
        system_msg = ""
        claude_messages = []
        for m in messages:
            if m["role"] == "system":
                system_msg += m["content"] + "\n"
            else:
                claude_messages.append({"role": m["role"], "content": m["content"]})

        async with httpx.AsyncClient(timeout=config.get("timeout", 45)) as client:
            payload = {
                "model": model,
                "max_tokens": max_tokens,
                "messages": claude_messages,
            }
            if system_msg:
                payload["system"] = system_msg
            if temperature:
                payload["temperature"] = temperature

            headers = {
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            }
            r = await client.post(f"{base_url}/messages", json=payload, headers=headers)
            r.raise_for_status()
            data = r.json()
            return data["content"][0]["text"]

    async def _chat_google(
        self, config: dict, messages: list[dict],
        temperature: float, max_tokens: int, stream: bool
    ) -> str:
        """Call Google Gemini API."""
        api_key = config.get("api_key", "") or self._get_env_key("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("No API key for Google")

        model = config.get("model", "gemini-1.5-pro")
        base_url = config.get("base_url", "https://generativelanguage.googleapis.com/v1")

        # Convert to Gemini format
        gemini_contents = []
        for m in messages:
            if m["role"] == "system":
                gemini_contents.append({
                    "role": "user",
                    "parts": [{"text": f"[System Instruction]: {m['content']}"}]
                })
            elif m["role"] == "assistant":
                gemini_contents.append({
                    "role": "model",
                    "parts": [{"text": m["content"]}]
                })
            else:
                gemini_contents.append({
                    "role": "user",
                    "parts": [{"text": m["content"]}]
                })

        async with httpx.AsyncClient(timeout=config.get("timeout", 30)) as client:
            payload = {
                "contents": gemini_contents,
                "generationConfig": {
                    "temperature": temperature,
                    "maxOutputTokens": max_tokens,
                }
            }
            r = await client.post(
                f"{base_url}/models/{model}:generateContent?key={api_key}",
                json=payload,
            )
            r.raise_for_status()
            data = r.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]

    async def _chat_ollama(self, config: dict, messages: list[dict], stream: bool) -> str:
        """Call local Ollama model."""
        if not HAS_OLLAMA:
            raise RuntimeError("Ollama package not installed. Install with: pip install ollama")

        model = config.get("model", "llama3.2:3b")
        client = _ollama_client(config.get("base_url"))

        try:
            response = client.chat(model=model, messages=messages)
            return response.message.content
        except Exception:
            # Try fallback models
            fallback_models = config.get("fallback_models", ["llama3.2:3b"])
            for fb_model in fallback_models:
                if fb_model == model:
                    continue
                try:
                    logger.info(f"Trying fallback Ollama model: {fb_model}")
                    response = client.chat(model=fb_model, messages=messages)
                    return response.message.content
                except Exception:
                    continue
            raise

    def _get_env_key(self, name: str) -> str:
        """Get API key from environment variable."""
        import os
        return os.environ.get(name, "")

    def get_status(self) -> list[dict]:
        """Get status of all providers for admin interface."""
        return [
            {
                "id": p.id,
                "name": p.name,
                "model": p.model,
                "type": p.type,
                "priority": p.priority,
                "healthy": p.healthy,
                "is_fallback": p.is_fallback,
                "consecutive_failures": p.consecutive_failures,
            }
            for p in self.providers
        ]

    async def start_health_checks(self, interval: int = 60):
        """Start periodic health checks."""
        async def _loop():
            while True:
                await self.health_check_all()
                await asyncio.sleep(interval)

        self._health_task = asyncio.create_task(_loop())

    async def stop(self):
        """Stop health checks."""
        if self._health_task:
            self._health_task.cancel()
            self._health_task = None


class LLMEngine:
    """High-level LLM interface combining providers, memory context, and personality."""

    def __init__(self, provider_manager: ProviderManager):
        self.provider = provider_manager
        self.system_prompt = (
            "You are BLANKPET, a personal AI companion. "
            "You are helpful, knowledgeable, and always learning about the user. "
            "You have access to memory, RAG, and tools via MCP."
        )

    async def chat(
        self,
        messages: list[dict],
        temperature: float = 0.7,
        max_tokens: int = 4096,
        stream: bool = False,
    ) -> str:
        """Send a chat request through the provider chain."""
        return await self.provider.chat(messages, temperature, max_tokens, stream)

    async def chat_with_context(
        self,
        user_message: str,
        conversation_history: list[dict] = None,
        personality_context: str = "",
        memory_context: str = "",
        rag_context: str = "",
    ) -> str:
        """Chat with full context: personality, memory, RAG."""
        messages = []

        # System prompt + personality
        system = self.system_prompt
        if personality_context:
            system += f"\n\n{personality_context}"
        if memory_context:
            system += f"\n\n## MEMORY CONTEXT\n{memory_context}"
        if rag_context:
            system += f"\n\n## RELEVANT KNOWLEDGE\n{rag_context}"
        messages.append({"role": "system", "content": system})

        # Conversation history (last N messages)
        history = (conversation_history or [])[-20:]
        for msg in history:
            messages.append(msg)

        # Current user message
        messages.append({"role": "user", "content": user_message})

        return await self.chat(messages)
