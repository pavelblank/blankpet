"""
Response Selector for BLANKPET
==============================
Select appropriate cached responses based on user input.
No LLM - only returns what's in responses.json.
"""
import json
import random
import logging
from pathlib import Path
from typing import Optional, Tuple

logger = logging.getLogger("blankpet.responses")

RESPONSES_FILE = Path(__file__).parent / "responses.json"

class ResponseSelector:
    """Selects responses from cached database."""

    def __init__(self):
        self.responses = self._load_responses()
        self.quick_map = self.responses.get("quick_responses", {})

    def _load_responses(self) -> dict:
        """Load responses.json."""
        try:
            if RESPONSES_FILE.exists():
                with open(RESPONSES_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load responses: {e}")
        return {}

    def _get_random_from_category(self, category: str) -> Optional[str]:
        """Next response from a category.

        Goes through response_pool so the category includes anything added by a
        content pack and so lines rotate instead of repeating at random. The
        direct read stays as a fallback."""
        try:
            import response_pool
            line = response_pool.pick(category)
            if line:
                return line
        except Exception:
            pass
        if category in self.responses and isinstance(self.responses[category], list):
            return random.choice(self.responses[category])
        return None

    def classify_input(self, user_input: str) -> Tuple[str, Optional[str]]:
        """Classify user input and return category + response.

        Returns:
            Tuple of (category, response_text)
        """
        user_lower = user_input.lower().strip()

        # 1. Check quick responses map
        for key, category in self.quick_map.items():
            if key in user_lower:
                response = self._get_random_from_category(category)
                if response:
                    return (category, response)

        # 2. Keyword-based classification
        keywords = {
            "task": "task_responses",
            "remind": "reminders",
            "reminder": "reminders",
            "water": "care_responses",
            "feed": "care_responses",
            "eat": "care_responses",
            "play": "playful",
            "game": "gaming",
            "sport": "sports",
            "news": "news",
            "tech": "news",
            "joke": "jokes",
            "laugh": "jokes",
            "funny": "jokes",
            "motivat": "motivational",
            "encourag": "motivational",
            "fact": "idle_facts",
            "meeting": "calendar_alerts",
            "event": "calendar_alerts",
            "calendar": "calendar_alerts",
            "appointment": "calendar_alerts",
            "sleep": "care_responses",
            "rest": "care_responses",
            "pet": "affection",
            "love": "affection",
            "thanks": "affection",
            "thank": "affection",
            "help": "responses_to_commands",
            "sorry": "error_recovery",
            "oops": "error_recovery",
            "mistake": "error_recovery",
        }

        for keyword, category in keywords.items():
            if keyword in user_lower:
                response = self._get_random_from_category(category)
                if response:
                    return (category, response)

        # 3. Default: pick random greeting
        response = self._get_random_from_category("questions")
        return ("questions", response or "What's on your mind?")

    def get_response(self, user_input: str) -> str:
        """Get a response for user input (returns text only)."""
        category, response = self.classify_input(user_input)
        return response or "Interesting! Tell me more?"

    def get_autonomous_response(self) -> str:
        """Get a random autonomous response (for periodic pet messages)."""
        categories = ["greetings", "questions", "tips", "jokes", "motivational", "idle_facts", "affection"]
        category = random.choice(categories)
        return self._get_random_from_category(category) or "Having fun?"

    def get_reminder_message(self) -> str:
        """Get a reminder message."""
        return self._get_random_from_category("reminders") or "Take a break!"

    def get_task_complete_message(self) -> str:
        """Get message for task completion."""
        msgs = self.responses.get("task_responses", [])
        task_msgs = [m for m in msgs if any(x in m for x in ["complete", "done", "accomplished", "victory", "won"])]
        return random.choice(task_msgs) if task_msgs else "Great job!"

    def get_greeting_message(self) -> str:
        """Get a greeting message."""
        return self._get_random_from_category("greetings") or "Hello!"


# Global instance
_selector = None

def get_response_selector() -> ResponseSelector:
    """Get global response selector."""
    global _selector
    if _selector is None:
        _selector = ResponseSelector()
    return _selector


def get_response(user_input: str) -> str:
    """Quick function to get response."""
    selector = get_response_selector()
    return selector.get_response(user_input)


def get_auto_response() -> str:
    """Quick function to get autonomous response."""
    selector = get_response_selector()
    return selector.get_autonomous_response()
