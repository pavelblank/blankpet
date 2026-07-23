"""
BLANKPET Pet Simulation Engine (with persistence)
==================================================
Inspired by xiaodouding, tiny-roommate, CoPet, pet-mochi
"""
import json, time, logging, random
from pathlib import Path
from typing import Optional

logger = logging.getLogger("blankpet.simulation")

DECAY_PER_HOUR = {"mood": -3, "energy": -4, "hunger": +6, "affection": -1, "health": -1}
STAT_MIN, STAT_MAX = 0, 100

EMOTION_THRESHOLDS = {
    "happy": {"mood": 70, "energy": 60, "affection": 70},
    "excited": {"mood": 80, "energy": 80},
    "sleepy": {"energy": 20},
    "hungry": {"hunger": 70},
    "sad": {"mood": 30},
    "angry": {"mood": 20, "hunger": 80},
    "love": {"affection": 85, "mood": 70},
    "neutral": {},
}

PET_STATES = {
    "idle": {"row": 0, "frames": 6, "loop": True},
    "walk": {"row": 1, "frames": 8, "loop": True},
    "looking_around": {"row": 2, "frames": 8, "loop": True},
    "sleep": {"row": 3, "frames": 8, "loop": True},
    "work": {"row": 4, "frames": 8, "loop": True},
    "playful": {"row": 5, "frames": 8, "loop": False},
    "happy": {"row": 6, "frames": 8, "loop": False},
    "sad": {"row": 7, "frames": 8, "loop": True},
    "drag": {"row": 8, "frames": 8, "loop": True},
    "talk": {"row": 2, "frames": 8, "loop": True},
    "thinking": {"row": 4, "frames": 6, "loop": True},
    "celebrate": {"row": 6, "frames": 8, "loop": False},
    "waving": {"row": 6, "frames": 4, "loop": False},
    "jumping": {"row": 5, "frames": 5, "loop": False},
    "running": {"row": 1, "frames": 6, "loop": True},
    "review": {"row": 4, "frames": 6, "loop": True},
    "failed": {"row": 7, "frames": 8, "loop": True},
    "waiting": {"row": 3, "frames": 6, "loop": True},
}

CHARACTER_VOICES = {
    "cat": {"greet": "🐱", "pet": ["purrrr~", "more...", "mmm~ 😊", "don't stop~"], "tap": ["hm?", "!", "meow?", "~"], "fallback": "meow?"},
    "dog": {"greet": "🐶", "pet": ["more pets~", "best day ever~", "so happy~ 😊", "don't stop~"], "tap": ["hm?", "!", "woof?", "~"], "fallback": "woof?"},
    "bird": {"greet": "🐦", "pet": ["tweet~", "more~", "chirp! 😊", "don't stop~"], "tap": ["hm?", "!", "tweet?", "~"], "fallback": "tweet?"},
    "default": {"greet": "👋", "pet": ["hehe~", "more...", "nice~ 😊", "don't stop~"], "tap": ["hm?", "!", "hey?", "~"], "fallback": "hey?"},
}

def clamp(v): return max(STAT_MIN, min(STAT_MAX, round(v)))

class PetSimulation:
    def __init__(self, storage_path="storage"):
        self.storage_path = Path(storage_path) / "pet_state.json"
        self.stats = {"mood": 70, "energy": 80, "hunger": 30, "affection": 50, "health": 90}
        self.last_interaction = time.time()
        self.birthday = time.time()
        self.current_state = "idle"
        self.emotion = "neutral"
        self.name = "Blanky"
        self.species = "AI Companion"
        self.character_type = "default"
        self._interaction_count = 0
        self._session_start = time.time()
        self._load()

    def _load(self):
        if self.storage_path.exists():
            try:
                data = json.loads(self.storage_path.read_text(encoding="utf-8"))
                self.stats = data.get("stats", self.stats)
                self.last_interaction = data.get("last_interaction", time.time())
                self.birthday = data.get("birthday", time.time())
                self.name = data.get("name", self.name)
                self.character_type = data.get("character_type", self.character_type)
                self._interaction_count = data.get("interaction_count", 0)
                logger.info(f"Loaded pet state: {self.describe()}")
            except Exception as e:
                logger.error(f"Failed to load pet state: {e}")

    def _save(self):
        try:
            self.storage_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "stats": self.stats, "last_interaction": self.last_interaction,
                "birthday": self.birthday, "name": self.name,
                "character_type": self.character_type, "interaction_count": self._interaction_count,
            }
            self.storage_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception as e:
            logger.error(f"Failed to save pet state: {e}")

    def tick(self):
        now = time.time()
        hours = (now - self.last_interaction) / 3600
        if hours > 0.01:
            for stat, rate in DECAY_PER_HOUR.items():
                if stat in self.stats:
                    self.stats[stat] = clamp(self.stats[stat] + rate * hours)
            self.last_interaction = now
            self._save()
        self.emotion = self._compute_emotion()
        self.current_state = self._compute_sprite_state()
        return self.get_full_state()

    def _compute_emotion(self):
        best, best_score = "neutral", -1
        for emotion, thresholds in EMOTION_THRESHOLDS.items():
            if emotion == "neutral": continue
            score, met = 0, True
            for stat, threshold in thresholds.items():
                if stat in self.stats:
                    if self.stats[stat] >= threshold:
                        score += 1
                    else: met = False
            if met and score > best_score:
                best_score, best = score, emotion
        return best

    def _compute_sprite_state(self):
        if self.stats["energy"] < 15: return "sleep"
        if self.stats["hunger"] > 85 or self.stats["mood"] < 25: return "sad"
        if self.emotion in ("happy", "excited"): return "happy"
        if self.emotion == "love": return "waving"
        if self.stats["energy"] < 30: return "sleep"
        return "idle"

    def interact(self, action="click"):
        self._interaction_count += 1
        self.last_interaction = time.time()
        effects = {
            "pet": {"mood": 10, "affection": 8, "energy": -2},
            "click": {"mood": 5, "affection": 3},
            "double_click": {"mood": 15, "affection": 10, "energy": -5},
            "feed": {"hunger": -30, "mood": 5, "health": 2},
            "chat": {"mood": 8, "affection": 5, "energy": -3},
            "play": {"mood": 12, "energy": -10, "affection": 5},
            "rest": {"energy": 20, "mood": 3},
            "celebrate": {"mood": 20, "affection": 8, "energy": -8},
            "scare": {"mood": -15, "affection": -5, "energy": -5},
            "exercise": {"energy": -15, "health": 5, "mood": 8},
        }.get(action, {"mood": 3})
        for stat, delta in effects.items():
            if stat in self.stats: self.stats[stat] = clamp(self.stats[stat] + delta)
        self.emotion = self._compute_emotion()
        self.current_state = self._compute_sprite_state()
        self._save()
        voice = CHARACTER_VOICES.get(self.character_type, CHARACTER_VOICES["default"])
        reaction = random.choice(voice["pet"]) if action in ("pet", "play") else random.choice(voice["tap"]) if action in ("click", "double_click") else voice["fallback"]
        return {"stats": dict(self.stats), "emotion": self.emotion, "state": self.current_state, "reaction": reaction}

    def get_full_state(self):
        return {
            "stats": dict(self.stats), "emotion": self.emotion, "state": self.current_state,
            "name": self.name, "species": self.species, "character_type": self.character_type,
            "age_days": int((time.time() - self.birthday) / 86400),
            "interaction_count": self._interaction_count,
            "uptime_minutes": int((time.time() - self._session_start) / 60),
            "sprite_states": list(PET_STATES.keys()),
        }

    def get_sprite_info(self): return PET_STATES.get(self.current_state, PET_STATES["idle"])
    def set_character(self, t): self.character_type = t; self._save(); return True
    def set_name(self, n): self.name = n; self._save()
    def describe(self):
        s = self.stats
        return f"Mood {s['mood']}/100, Energy {s['energy']}/100, Hunger {s['hunger']}/100, Affection {s['affection']}/100, Emotion: {self.emotion}, State: {self.current_state}"

    def to_dict(self):
        return self.get_full_state()

# === Factory function ===
_pet_sim_instance = None
def get_pet_simulation(storage_path="storage"):
    global _pet_sim_instance
    if _pet_sim_instance is None:
        _pet_sim_instance = PetSimulation(storage_path)
    return _pet_sim_instance
