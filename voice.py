"""
BLANKPET Voice Module — TTS/STT Support
========================================
Inspired by xiaodouding's voice.js and DesktopDuck's LLM server.
Uses browser Web Speech API for STT/TTS (no external API key needed).
Also supports optional DashScope/OpenAI voice APIs for higher quality.
"""
import json
import time
import logging
import io
import base64
from typing import Optional
from pathlib import Path

logger = logging.getLogger("blankpet.voice")


class VoiceModule:
    """Voice interaction module — handles TTS/STT configuration and API."""

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.storage_path = Path("storage")
        self.settings_file = self.storage_path / "voice_settings.json"
        self._settings = self._load_settings()

    def _load_settings(self) -> dict:
        defaults = {
            "enabled": True,
            "provider": "browser",  # browser, dashscope, openai, elevenlabs
            "stt_provider": "browser",  # browser, dashscope, whisper
            "tts_provider": "browser",  # browser, dashscope, elevenlabs
            "tts_voice": "default",
            "tts_rate": 1.0,
            "tts_pitch": 1.0,
            "language": "en-US",
            "auto_speak": True,  # Auto-speak responses
            "voice_trigger": "",  # Wake word (empty = disabled)
            "dashscope_api_key": "",
            "elevenlabs_api_key": "",
            "elevenlabs_voice_id": "",
            "openai_api_key": "",
        }
        if self.settings_file.exists():
            try:
                saved = json.loads(self.settings_file.read_text(encoding="utf-8"))
                defaults.update(saved)
            except Exception:
                pass
        return defaults

    def _save_settings(self):
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.settings_file.write_text(
            json.dumps(self._settings, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

    def get_settings(self) -> dict:
        return dict(self._settings)

    def update_settings(self, updates: dict) -> bool:
        for key, val in updates.items():
            if key in self._settings:
                self._settings[key] = val
        self._save_settings()
        return True

    def get_status(self) -> dict:
        return {
            "enabled": self._settings.get("enabled", True),
            "provider": self._settings.get("provider", "browser"),
            "stt_provider": self._settings.get("stt_provider", "browser"),
            "tts_provider": self._settings.get("tts_provider", "browser"),
            "language": self._settings.get("language", "en-US"),
            "auto_speak": self._settings.get("auto_speak", True),
        }

    def get_browser_config(self) -> dict:
        """Get configuration for browser-side Web Speech API."""
        return {
            "enabled": self._settings.get("enabled", True),
            "stt": {
                "language": self._settings.get("language", "en-US"),
                "continuous": False,
                "interimResults": True,
                "maxAlternatives": 1,
            },
            "tts": {
                "voice": self._settings.get("tts_voice", "default"),
                "rate": self._settings.get("tts_rate", 1.0),
                "pitch": self._settings.get("tts_pitch", 1.0),
                "volume": 1.0,
                "auto_speak": self._settings.get("auto_speak", True),
            },
            "language": self._settings.get("language", "en-US"),
        }

    def get_available_voices(self) -> list:
        """Get list of available TTS voices (browser will provide actual list)."""
        # This is a placeholder - browser will fetch actual voices
        return [
            {"name": "default", "lang": "en-US", "label": "Default"},
            {"name": "Google US English", "lang": "en-US", "label": "Google US English"},
            {"name": "Google UK English Female", "lang": "en-GB", "label": "Google UK English (Female)"},
            {"name": "Google UK English Male", "lang": "en-GB", "label": "Google UK English (Male)"},
        ]

    async def transcribe_audio(self, audio_data: bytes, mime_type: str = "audio/webm") -> dict:
        """Transcribe audio to text. Falls back to browser STT if no API configured."""
        provider = self._settings.get("stt_provider", "browser")

        if provider == "dashscope":
            return await self._transcribe_dashscope(audio_data, mime_type)
        elif provider == "whisper":
            return await self._transcribe_whisper(audio_data)
        else:
            # Browser STT - return instructions for client-side processing
            return {
                "provider": "browser",
                "message": "Use browser Web Speech API for STT",
                "config": self.get_browser_config()["stt"],
            }

    async def _transcribe_dashscope(self, audio_data: bytes, mime_type: str) -> dict:
        """Transcribe using DashScope API (xiaodouding pattern)."""
        api_key = self._settings.get("dashscope_api_key", "")
        if not api_key:
            return {"error": "DashScope API key not configured", "provider": "dashscope"}

        try:
            import httpx
            b64_audio = base64.b64encode(audio_data).decode()
            endpoint = "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation"

            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    endpoint,
                    headers={
                        "content-type": "application/json",
                        "authorization": f"Bearer {api_key}",
                    },
                    json={
                        "model": "qwen3-asr-flash",
                        "input": {
                            "messages": [{
                                "role": "user",
                                "content": [{"audio": f"data:{mime_type};base64,{b64_audio}"}]
                            }]
                        },
                        "parameters": {
                            "asr_options": {"language": "en", "enable_itn": True}
                        },
                    },
                )
                if response.status_code == 200:
                    data = response.json()
                    text = data.get("output", {}).get("choices", [{}])[0].get("message", {}).get("content", [{}])[0].get("text", "")
                    return {"text": text.strip(), "provider": "dashscope", "confidence": 0.9}
                else:
                    return {"error": f"DashScope ASR failed: {response.status_code}", "provider": "dashscope"}
        except Exception as e:
            return {"error": str(e), "provider": "dashscope"}

    async def _transcribe_whisper(self, audio_data: bytes) -> dict:
        """Transcribe using OpenAI Whisper API."""
        api_key = self._settings.get("openai_api_key", "")
        if not api_key:
            return {"error": "OpenAI API key not configured", "provider": "whisper"}

        try:
            import httpx
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    "https://api.openai.com/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    files={"file": ("audio.webm", audio_data, "audio/webm")},
                    data={"model": "whisper-1", "language": "en"},
                )
                if response.status_code == 200:
                    data = response.json()
                    return {"text": data.get("text", "").strip(), "provider": "whisper", "confidence": 0.95}
                else:
                    return {"error": f"Whisper failed: {response.status_code}", "provider": "whisper"}
        except Exception as e:
            return {"error": str(e), "provider": "whisper"}

    async def synthesize_speech(self, text: str, voice: str = "") -> dict:
        """Synthesize text to speech. Falls back to browser TTS if no API configured."""
        provider = self._settings.get("tts_provider", "browser")

        if provider == "dashscope":
            return await self._synthesize_dashscope(text, voice)
        elif provider == "elevenlabs":
            return await self._synthesize_elevenlabs(text, voice)
        elif provider == "openai":
            return await self._synthesize_openai(text, voice)
        else:
            return {
                "provider": "browser",
                "text": text,
                "message": "Use browser Web Speech API for TTS",
                "config": self.get_browser_config()["tts"],
            }

    async def _synthesize_dashscope(self, text: str, voice: str = "") -> dict:
        """Synthesize using DashScope API."""
        api_key = self._settings.get("dashscope_api_key", "")
        if not api_key:
            return {"error": "DashScope API key not configured", "provider": "dashscope"}

        try:
            import httpx
            endpoint = "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation"
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    endpoint,
                    headers={
                        "content-type": "application/json",
                        "authorization": f"Bearer {api_key}",
                    },
                    json={
                        "model": "cosyvoice-v1",
                        "input": {
                            "messages": [{"role": "user", "content": text}]
                        },
                        "parameters": {
                            "voice": voice or self._settings.get("tts_voice", "longxiaochun"),
                        },
                    },
                )
                if response.status_code == 200:
                    data = response.json()
                    audio_b64 = data.get("output", {}).get("audio", "")
                    if audio_b64:
                        return {"audio": audio_b64, "format": "wav", "provider": "dashscope"}
                    return {"error": "No audio in response", "provider": "dashscope"}
                else:
                    return {"error": f"DashScope TTS failed: {response.status_code}", "provider": "dashscope"}
        except Exception as e:
            return {"error": str(e), "provider": "dashscope"}

    async def _synthesize_elevenlabs(self, text: str, voice: str = "") -> dict:
        """Synthesize using ElevenLabs API."""
        api_key = self._settings.get("elevenlabs_api_key", "")
        voice_id = voice or self._settings.get("elevenlabs_voice_id", "21m00Tcm4TlvDq8ikWAM")
        if not api_key:
            return {"error": "ElevenLabs API key not configured", "provider": "elevenlabs"}

        try:
            import httpx
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
                    headers={
                        "xi-api-key": api_key,
                        "Content-Type": "application/json",
                    },
                    json={
                        "text": text,
                        "model_id": "eleven_monolingual_v1",
                        "voice_settings": {
                            "stability": 0.5,
                            "similarity_boost": 0.75,
                        },
                    },
                )
                if response.status_code == 200:
                    audio_data = response.content
                    b64_audio = base64.b64encode(audio_data).decode()
                    return {"audio": b64_audio, "format": "mp3", "provider": "elevenlabs"}
                else:
                    return {"error": f"ElevenLabs failed: {response.status_code}", "provider": "elevenlabs"}
        except Exception as e:
            return {"error": str(e), "provider": "elevenlabs"}

    async def _synthesize_openai(self, text: str, voice: str = "") -> dict:
        """Synthesize using OpenAI TTS API."""
        api_key = self._settings.get("openai_api_key", "")
        if not api_key:
            return {"error": "OpenAI API key not configured", "provider": "openai"}

        try:
            import httpx
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    "https://api.openai.com/v1/audio/speech",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "tts-1",
                        "input": text,
                        "voice": voice or "alloy",
                        "response_format": "mp3",
                    },
                )
                if response.status_code == 200:
                    audio_data = response.content
                    b64_audio = base64.b64encode(audio_data).decode()
                    return {"audio": b64_audio, "format": "mp3", "provider": "openai"}
                else:
                    return {"error": f"OpenAI TTS failed: {response.status_code}", "provider": "openai"}
        except Exception as e:
            return {"error": str(e), "provider": "openai"}
