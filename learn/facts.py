"""
BLANKPET Fact Extractor — Extracts structured facts from conversations
======================================================================
Analyzes user messages to identify preferences, habits, personal info,
projects, and other learnable patterns. Ported patterns from mem0.
"""

import re
import json
import logging
from typing import Optional

logger = logging.getLogger("blankpet.learn.facts")


class FactExtractor:
    """Extracts important facts and patterns from conversations."""

    def __init__(self):
        # Patterns to detect different types of information
        self._patterns = {
            "preference": [
                r"I (?:like|love|prefer|enjoy|hate|dislike|don't like) (.*?)(?:\.|,|$| and | but )",
                r"I'm (?:into|interested in|a fan of) (.*?)(?:\.|,|$)",
                r"My favorite (.*?) is (.*?)(?:\.|,|$)",
                r"I (?:usually|typically|always|never) (.*?)(?:\.|,|$)",
            ],
            "personal_info": [
                r"My name is (\w+)",
                r"I (?:work|study) (?:as|at|in) (.*?)(?:\.|,|$)",
                r"I'm (\d+) years old",
                r"I (?:live|reside) in (.*?)(?:\.|,|$)",
                r"I'm from (.*?)(?:\.|,|$)",
                r"My (?:email|phone) is (.*?)(?:\.|,|$)",
            ],
            "project": [
                r"I'm (?:working on|building|creating|developing) (.*?)(?:\.|,|$)",
                r"My (?:project|app|website|tool) (?:is|called) (.*?)(?:\.|,|$)",
                r"I (?:just|recently) (?:finished|completed|launched) (.*?)(?:\.|,|$)",
            ],
            "habit": [
                r"I (?:usually|always|never|often|sometimes) (.*?)(?:\.|,|$)",
                r"Every (?:day|morning|night|week) I (.*?)(?:\.|,|$)",
                r"I tend to (.*?)(?:\.|,|$)",
            ],
            "knowledge": [
                r"Did you know that (.*?)(?:\.|,|$)",
                r"Fun fact: (.*?)(?:\.|,|$)",
                r"(.*?) is (?:important|interesting|notable|crucial) because (.*?)(?:\.|,|$)",
            ],
        }

    def extract(self, text: str) -> list[dict]:
        """Extract facts from a text message.

        Args:
            text: The user's message text

        Returns:
            List of extracted fact dicts with 'fact', 'category', 'confidence'
        """
        facts = []

        for category, patterns in self._patterns.items():
            for pattern in patterns:
                matches = re.finditer(pattern, text, re.IGNORECASE)
                for match in matches:
                    groups = match.groups()
                    if groups:
                        fact_text = " ".join(g.strip() for g in groups if g)
                        if fact_text and len(fact_text) > 3:
                            facts.append({
                                "fact": f"{category.replace('_', ' ')}: {fact_text}",
                                "category": f"user_{category}",
                                "confidence": 0.5,  # Initial confidence
                                "source": "extraction",
                            })

        # Clean up redundant extractions
        facts = self._deduplicate(facts)
        return facts

    def _deduplicate(self, facts: list[dict]) -> list[dict]:
        """Remove duplicate facts."""
        seen = set()
        unique = []
        for f in facts:
            key = f["fact"].lower().strip()
            if key not in seen:
                seen.add(key)
                unique.append(f)
        return unique

    def extract_important(self, text: str, min_confidence: float = 0.4) -> list[dict]:
        """Extract only high-confidence facts.

        Args:
            text: User message
            min_confidence: Minimum confidence threshold

        Returns:
            Filtered list of facts
        """
        all_facts = self.extract(text)
        return [f for f in all_facts if f["confidence"] >= min_confidence]

    def analyze_tone(self, text: str) -> dict:
        """Analyze the tone and sentiment of a message.

        Args:
            text: Message text

        Returns:
            Dict with tone analysis
        """
        # Simple keyword-based tone analysis
        positive_words = {"love", "great", "amazing", "awesome", "wonderful", "fantastic",
                         "excellent", "good", "nice", "happy", "glad", "perfect"}
        negative_words = {"hate", "terrible", "awful", "horrible", "bad", "worst",
                         "sad", "angry", "frustrated", "annoying", "ugly", "stupid"}
        question_words = {"what", "why", "how", "when", "where", "who", "which", "could", "would"}

        words = set(text.lower().split())
        positive_count = len(words & positive_words)
        negative_count = len(words & negative_words)
        is_question = any(word in text.lower().split()[:2] for word in question_words) or text.strip().endswith("?")

        tone = "neutral"
        if positive_count > negative_count:
            tone = "positive"
        elif negative_count > positive_count:
            tone = "negative"

        return {
            "tone": tone,
            "positive_score": positive_count,
            "negative_score": negative_count,
            "is_question": is_question,
            "message_length": len(text),
        }

    def get_learning_suggestions(self, facts: list[dict]) -> list[str]:
        """Generate learning suggestions based on extracted facts.

        Args:
            facts: Extracted facts

        Returns:
            List of suggested questions to learn more
        """
        suggestions = []
        categories_seen = set()

        for f in facts:
            cat = f["category"]
            if cat not in categories_seen:
                categories_seen.add(cat)
                if "preference" in cat:
                    suggestions.append("Would you like to tell me more about what you enjoy?")
                elif "project" in cat:
                    suggestions.append("Would you like help with that project?")
                elif "habit" in cat:
                    suggestions.append("That's interesting! How long have you been doing that?")

        return suggestions
