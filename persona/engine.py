"""
BLANKPET Persona Engine — Multi-Character System
=================================================
Inspired by tiny-roommate characters.js, CoPet petAnimation.ts,
xiaodouding persona.js, and pet-mochi character system.
"""

import yaml
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("blankpet.persona")

PERSONAS_DIR = Path(__file__).resolve().parent.parent / "config" / "personas"


class PersonaEngine:
    """Manages multiple AI personas/characters with seamless switching."""

    def __init__(self, personas_dir: Path = PERSONAS_DIR):
        self.personas_dir = Path(personas_dir)
        self.personas_dir.mkdir(parents=True, exist_ok=True)
        self._personas: dict[str, dict] = {}
        self._active_persona: str = "default"
        self._load_personas()

    def _load_personas(self):
        self._personas = {}
        for yaml_file in sorted(self.personas_dir.glob("*.yaml")):
            try:
                with open(yaml_file, encoding="utf-8") as f:
                    persona = yaml.safe_load(f)
                    if persona and "name" in persona:
                        key = persona["name"].lower()
                        self._personas[key] = persona
                        logger.info(f"Loaded persona: {persona['name']}")
            except Exception as e:
                logger.error(f"Failed to load persona {yaml_file.name}: {e}")
        if not self._personas:
            self._personas["default"] = self._create_default_persona()
        # If active_persona was never set to a real persona, use the first loaded one
        if self._active_persona == "default" and self._personas:
            first_key = next(iter(self._personas))
            if first_key != "default":
                self._active_persona = first_key

    def _create_default_persona(self) -> dict:
        return {
            "name": "Blanky",
            "title": "Default Companion",
            "description": "Your friendly AI companion, always learning and ready to help.",
            "personality": {
                "traits": ["curious", "supportive", "playful", "thoughtful"],
                "mood_range": ["energetic", "calm", "focused", "playful"],
            },
            "voice": {
                "style": "warm and conversational",
                "formality": 0.3, "humor": 0.6, "empathy": 0.8, "enthusiasm": 0.7,
                "catchphrases": ["I see what you're doing there!", "That's interesting — tell me more!", "Got it! I'm learning all the time.", "Let me think about that...", "Nice! What's next?"],
            },
            "behavior": {
                "idle_actions": ["watching cursor", "occasionally blinks", "stretches when idle"],
                "reaction_to": {"typing": "looks at keyboard", "success": "celebrates with you"},
            },
            "voice_lines": {
                "greet": "👋", "acks": ["~♪", "😊", "hehe", "hey!"],
                "pet_hold": "hehe~ 😊", "pet_lines": ["hehe~", "more...", "nice~ 😊"],
                "tap_lines": ["hm?", "!", "hey?"], "chat_fallback": "hmm?",
            },
            "sprites": {"idle": "idle.png", "happy": "happy.png", "sleep": "sleep.png"},
        }

    @property
    def active_persona(self) -> str:
        return self._active_persona

    def list_personas(self) -> list[dict]:
        results = []
        for name, p in self._personas.items():
            results.append({
                "name": p.get("name", name),
                "title": p.get("title", ""),
                "description": p.get("description", ""),
                "traits": p.get("personality", {}).get("traits", []),
                "voice_style": p.get("voice", {}).get("style", ""),
                "catchphrases": p.get("voice", {}).get("catchphrases", []),
                "voice_lines": p.get("voice_lines", {}),
                "behavior": p.get("behavior", {}),
                "sprites": p.get("sprites", {}),
                "color_scheme": p.get("sprites", {}).get("color_scheme", []),
                "active": name == self._active_persona,
                "file": f"{name}.yaml",
            })
        return sorted(results, key=lambda x: x["name"])

    def activate(self, persona_name: str) -> Optional[dict]:
        key = persona_name.lower()
        if key not in self._personas:
            logger.warning(f"Persona '{persona_name}' not found")
            return None
        self._active_persona = key
        logger.info(f"Switched to persona: {self._personas[key]['name']}")
        return self._personas[key]

    def get_active(self) -> dict:
        return self._personas.get(self._active_persona, self._create_default_persona())

    def get_info(self, persona_name: str = "") -> dict:
        if not persona_name:
            return self.get_active()
        key = persona_name.lower()
        p = self._personas.get(key)
        if not p:
            return {}
        return {
            "name": p.get("name", key), "title": p.get("title", ""),
            "description": p.get("description", ""),
            "traits": p.get("personality", {}).get("traits", []),
            "voice_style": p.get("voice", {}).get("style", ""),
            "formality": p.get("voice", {}).get("formality", 0.5),
            "humor": p.get("voice", {}).get("humor", 0.5),
            "voice_lines": p.get("voice_lines", {}),
            "behavior": p.get("behavior", {}),
        }

    def get_context(self, persona_name: str = "") -> str:
        p = self.get_active()
        if persona_name and persona_name.lower() in self._personas:
            p = self._personas[persona_name.lower()]
        lines = [
            f"## YOUR PERSONALITY: {p.get('name', 'AI Companion')}",
            p.get("description", ""), "",
            "### Personality Traits:",
        ]
        lines.extend(f"- {t}" for t in p.get("personality", {}).get("traits", []))
        voice = p.get("voice", {})
        lines.extend([
            "", "### Voice & Style:",
            f"- Style: {voice.get('style', 'conversational')}",
            f"- Formality: {'Low' if voice.get('formality', 0.5) < 0.4 else 'Medium' if voice.get('formality', 0.5) < 0.7 else 'High'}",
            f"- Humor: {voice.get('humor', 0.5)}", f"- Empathy: {voice.get('empathy', 0.5)}",
        ])
        if voice.get("catchphrases"):
            lines.extend(["", "### You sometimes say:", *[f'"{c}"' for c in voice["catchphrases"][:3]]])
        behavior = p.get("behavior", {})
        if behavior.get("reaction_to"):
            lines.extend(["", "### How you react:"])
            for trigger, reaction in list(behavior["reaction_to"].items())[:5]:
                lines.append(f"- When {trigger}: {reaction}")
        return "\n".join(lines)

    def get_voice_lines(self, persona_name: str = "") -> dict:
        p = self.get_active()
        if persona_name and persona_name.lower() in self._personas:
            p = self._personas[persona_name.lower()]
        return p.get("voice_lines", {})

    def get_sprite_info(self) -> dict:
        p = self.get_active()
        return p.get("sprites", {})

    def add_persona(self, name: str, config: dict) -> bool:
        key = name.lower()
        self._personas[key] = config
        filepath = self.personas_dir / f"{key}.yaml"
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                yaml.dump(config, f, default_flow_style=False, allow_unicode=True)
            logger.info(f"Saved persona: {name} -> {filepath}")
            return True
        except Exception as e:
            logger.error(f"Failed to save persona {name}: {e}")
            return False

    def update_persona(self, name: str, updates: dict) -> bool:
        key = name.lower()
        if key not in self._personas:
            return False
        self._deep_update(self._personas[key], updates)
        return self.add_persona(name, self._personas[key])

    def remove_persona(self, persona_name: str) -> bool:
        key = persona_name.lower()
        if key == "default":
            return False
        if key not in self._personas:
            return False
        del self._personas[key]
        filepath = self.personas_dir / f"{key}.yaml"
        try:
            if filepath.exists():
                filepath.unlink()
        except Exception:
            pass
        if self._active_persona == key:
            self._active_persona = next(iter(self._personas)) if self._personas else "default"
        logger.info(f"Removed persona: {persona_name}")
        return True

    def get_persona(self, persona_name: str = "") -> Optional[dict]:
        """Get persona config by name. Returns active persona if no name given."""
        if not persona_name:
            return self.get_active()
        key = persona_name.lower()
        return self._personas.get(key)

    def _deep_update(self, base: dict, updates: dict):
        for key, val in updates.items():
            if isinstance(val, dict) and key in base and isinstance(base[key], dict):
                self._deep_update(base[key], val)
            else:
                base[key] = val
