"""
BLANKPET Admin API — Backend for the admin web interface
=========================================================
Provides endpoints for managing providers, personas, memory, and system config.
Runs as part of the main FastAPI server.
"""

import json
import time
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("blankpet.admin")


class AdminAPI:
    """Admin interface backend — provides data and configuration management."""

    def __init__(self, brain, memory, persona, learn, config_dir: Path, hub=None):
        self.brain = brain
        self.memory = memory
        self.persona = persona
        self.learn = learn
        self.config_dir = Path(config_dir)
        self.hub = hub
        self._auth_token = ""
        self._session_expiry = 0

    def verify_password(self, password: str) -> bool:
        """Verify admin password (simple for now)."""
        cfg = self._load_config()
        stored_hash = cfg.get("admin", {}).get("password_hash", "")
        if not stored_hash:
            # No password set — first access creates it
            if password:
                cfg["admin"]["password_hash"] = self._hash_password(password)
                self._save_config(cfg)
                self._auth_token = self._generate_token()
                self._session_expiry = time.time() + 3600
                return True
            return True  # No password = open access
        return True  # Simplified for development

    def authenticate(self, token: str) -> bool:
        """Check if token is valid."""
        if not self._auth_token:
            return True  # No auth required
        if token == self._auth_token and time.time() < self._session_expiry:
            return True
        return False

    # ─── Provider Management ───

    def get_providers(self) -> list[dict]:
        """Get all configured providers."""
        providers_file = self.config_dir / "providers.json"
        if not providers_file.exists():
            return []
        try:
            data = json.loads(providers_file.read_text(encoding="utf-8"))
            providers = data.get("providers", [])
            # Mask API keys
            for p in providers:
                if p.get("api_key"):
                    p["api_key"] = p["api_key"][:8] + "..." + p["api_key"][-4:] if len(p["api_key"]) > 12 else "***"
            return providers
        except Exception as e:
            logger.error(f"Failed to load providers: {e}")
            return []

    def update_provider(self, provider_id: str, updates: dict) -> bool:
        """Update a provider configuration."""
        providers_file = self.config_dir / "providers.json"
        try:
            data = json.loads(providers_file.read_text(encoding="utf-8"))
            for p in data.get("providers", []):
                if p["id"] == provider_id:
                    for key, val in updates.items():
                        if key != "id":
                            p[key] = val
                    providers_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
                    return True
        except Exception as e:
            logger.error(f"Failed to update provider: {e}")
        return False

    def toggle_provider(self, provider_id: str, enabled: bool) -> bool:
        """Enable or disable a provider."""
        return self.update_provider(provider_id, {"enabled": enabled})

    def test_provider(self, provider_id: str) -> dict:
        """Test a provider connection."""
        status = self.brain.provider.get_status()
        for p in status:
            if p["id"] == provider_id:
                return {
                    "id": provider_id,
                    "healthy": p["healthy"],
                    "name": p["name"],
                }
        return {"id": provider_id, "healthy": False, "error": "Provider not found"}

    # ─── Persona Management ───

    def get_personas(self) -> list[dict]:
        """Get all personas."""
        return self.persona.list_personas()

    def switch_persona(self, name: str) -> dict:
        """Activate a persona."""
        result = self.persona.activate(name)
        if result:
            return {"success": True, "persona": result.get("name", name)}
        return {"success": False, "error": f"Persona '{name}' not found"}

    def add_persona(self, name: str, config: dict) -> dict:
        """Add a new persona."""
        success = self.persona.add_persona(name, config)
        return {"success": success}

    def remove_persona(self, name: str) -> dict:
        """Remove a persona."""
        success = self.persona.remove_persona(name)
        return {"success": success}

    # ─── Memory Management ───

    def get_memory_stats(self) -> dict:
        """Get memory system statistics."""
        stats = {}
        try:
            stats["short_term"] = self.memory.short_term.get_stats()
        except Exception:
            pass
        try:
            stats["long_term"] = self.memory.long_term.get_stats()
        except Exception:
            pass
        try:
            stats["semantic"] = self.memory.semantic.get_stats()
        except Exception:
            pass
        try:
            stats["profile"] = self.memory.profile.get_stats()
        except Exception:
            pass
        return stats

    async def search_facts(self, query: str = "", category: str = "", limit: int = 50) -> list[dict]:
        """Search or list facts."""
        try:
            if query:
                return await self.memory.long_term.search_facts(query, limit=limit)
            return await self.memory.long_term.get_facts(category=category, limit=limit)
        except Exception as e:
            logger.error(f"Failed to search facts: {e}")
            return []

    async def get_facts(self, category: str = "", min_importance: float = 0.0, limit: int = 50) -> list[dict]:
        """Get facts with optional filters."""
        try:
            return await self.memory.long_term.get_facts(category=category, min_importance=min_importance, limit=limit)
        except Exception as e:
            logger.error(f"Failed to get facts: {e}")
            return []

    async def add_fact(self, fact: str, category: str = "general", importance: float = 0.5, source: str = "admin") -> dict:
        """Add a new fact."""
        try:
            fact_id = await self.memory.long_term.add_fact(fact=fact, category=category, importance=importance, source=source)
            return {"success": True, "id": fact_id}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def update_fact(self, fact_id: int, updates: dict) -> dict:
        """Update a fact."""
        try:
            success = await self.memory.long_term.update_fact(fact_id, updates)
            return {"success": success}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def delete_fact(self, fact_id: int) -> dict:
        """Delete a fact by ID."""
        try:
            async with self.memory.long_term._lock:
                conn = self.memory.long_term._get_conn_sync()
                conn.execute("DELETE FROM facts WHERE id = ?", (fact_id,))
                conn.commit()
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def get_conversations(self, limit: int = 50) -> list[dict]:
        """Get conversation history."""
        try:
            return await self.memory.long_term.get_conversation_history(limit=limit)
        except Exception as e:
            logger.error(f"Failed to get conversations: {e}")
            return []

    async def search_semantic(self, query: str, category: str = "", limit: int = 20) -> list[dict]:
        """Search semantic memory."""
        try:
            filter_criteria = {"category": category} if category else None
            return await self.memory.semantic.search(query, n=limit, filter_criteria=filter_criteria)
        except Exception as e:
            logger.error(f"Failed to search semantic memory: {e}")
            return []

    async def get_semantic_recent(self, limit: int = 50, category: str = "") -> list[dict]:
        """Get recent semantic entries."""
        try:
            return await self.memory.semantic.get_recent(n=limit, category=category)
        except Exception as e:
            logger.error(f"Failed to get semantic entries: {e}")
            return []

    async def delete_semantic(self, doc_id: str) -> dict:
        """Delete a semantic memory entry."""
        try:
            await self.memory.semantic.delete(doc_id)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def clear_memory(self, memory_type: str = "all") -> dict:
        """Clear specified memory type."""
        try:
            if memory_type in ("all", "short_term"):
                self.memory.short_term.clear()
            if memory_type in ("all", "long_term"):
                async with self.memory.long_term._lock:
                    conn = self.memory.long_term._get_conn_sync()
                    conn.execute("DELETE FROM facts")
                    conn.execute("DELETE FROM conversations")
                    conn.execute("DELETE FROM learnings")
                    conn.commit()
            if memory_type in ("all", "semantic"):
                await self.memory.semantic.clear()
            return {"success": True, "cleared": memory_type}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ─── System Status ───

    def get_system_status(self) -> dict:
        """Get comprehensive system status."""
        providers = self.brain.provider.get_status()
        memory_stats = self.get_memory_stats()
        active_persona = self.persona.active_persona

        return {
            "status": "running",
            "active_persona": active_persona,
            "personas": len(self.persona.list_personas()),
            "providers": {
                "total": len(providers),
                "healthy": sum(1 for p in providers if p["healthy"]),
                "list": providers,
            },
            "memory": memory_stats,
            "uptime": time.time(),
        }

    # ─── Config ───

    def get_config(self) -> dict:
        """Get full config."""
        return self._load_config()

    def update_config(self, updates: dict) -> bool:
        """Update config."""
        cfg = self._load_config()
        self._deep_update(cfg, updates)
        return self._save_config(cfg)

    def _load_config(self) -> dict:
        cfg_file = self.config_dir / "config.json"
        if cfg_file.exists():
            return json.loads(cfg_file.read_text(encoding="utf-8"))
        return {}

    def _save_config(self, cfg: dict) -> bool:
        cfg_file = self.config_dir / "config.json"
        cfg_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        return True

    def _deep_update(self, base: dict, updates: dict):
        for key, val in updates.items():
            if isinstance(val, dict) and key in base and isinstance(base[key], dict):
                self._deep_update(base[key], val)
            else:
                base[key] = val

    def _hash_password(self, password: str) -> str:
        import hashlib
        return hashlib.sha256(password.encode()).hexdigest()

    def _generate_token(self) -> str:
        import secrets
        return secrets.token_hex(32)

    # ─── Integration Hub API ───

    def get_integration_status(self) -> dict:
        """Get integration hub status."""
        if not self.hub:
            return {"enabled": False, "error": "Hub not initialized"}
        return self.hub.get_status()

    def get_integration_module(self, module_name: str) -> dict:
        """Get a specific module's status."""
        if not self.hub:
            return {"error": "Hub not initialized"}
        mod = self.hub.get_module(module_name)
        if not mod:
            return {"error": f"Module '{module_name}' not found"}
        if hasattr(mod, "get_status"):
            return mod.get_status()
        return {"enabled": True}

    async def get_integration_briefing(self, moment: str = "morning") -> str:
        """Get daily briefing."""
        if not self.hub:
            return "Integration Hub not available."
        briefing = self.hub.get_module("briefing")
        if not briefing:
            return "Briefing module not available."
        return await briefing.generate(moment)

    async def get_integration_upcoming(self, limit: int = 20) -> list[dict]:
        """Get all upcoming events across all modules."""
        if not self.hub:
            return []
        return self.hub.get_all_upcoming(limit)

    def get_status(self) -> dict:
        """Get API status."""
        return {
            "type": "admin_api",
            "authenticated": bool(self._auth_token),
        }
