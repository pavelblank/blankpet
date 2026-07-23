"""
BLANKPET User Profiler — Builds a dynamic user model over time
==============================================================
Tracks user growth, evolving preferences, and behavioral patterns.
"""

import json
import time
import logging
from typing import Optional
from datetime import datetime

logger = logging.getLogger("blankpet.learn.profile")


class UserProfiler:
    """Tracks and analyzes user behavior patterns over time."""

    def __init__(self, profile_memory):
        self.profile = profile_memory
        self._session_start = time.time()
        self._interaction_count = 0
        self._topics_touched = set()

    async def record_interaction(self, user_message: str, response: str, topic: str = ""):
        """Record a user interaction for pattern analysis.

        Args:
            user_message: User's message
            response: BLANKPET's response
            topic: Optional topic classification
        """
        self._interaction_count += 1
        if topic:
            self._topics_touched.add(topic)

        # Analyze message patterns
        msg_lower = user_message.lower()

        # Detect questions
        if "?" in user_message:
            await self.profile.learn_habit("asks questions frequently", 0.3)

        # Detect code-related activity
        code_indicators = ["def ", "function", "class ", "import ", "const ", "var ", "let "]
        if any(ind in user_message for ind in code_indicators):
            await self.profile.learn_habit("works with code", 0.4)

        # Detect help requests
        help_indicators = ["help", "how do", "how to", "can you", "could you", "what is"]
        if any(ind in msg_lower for ind in help_indicators):
            await self.profile.learn_trait("seeks knowledge proactively", 0.4)

    async def get_session_stats(self) -> dict:
        """Get current session statistics."""
        duration = time.time() - self._session_start
        hours = duration / 3600
        return {
            "duration_hours": round(hours, 2),
            "interactions": self._interaction_count,
            "interactions_per_hour": round(self._interaction_count / hours, 1) if hours > 0 else 0,
            "unique_topics": len(self._topics_touched),
            "topics": sorted(self._topics_touched)[:10],
        }

    async def get_user_summary(self) -> str:
        """Generate a human-readable summary of what we know about the user."""
        summary = await self.profile.get_summary()
        parts = ["📊 User Profile Summary\n"]

        if summary.get("traits"):
            parts.append("**Traits:**")
            for t in summary["traits"]:
                parts.append(f"  • {t}")

        if summary.get("preferences"):
            parts.append("\n**Preferences:**")
            for p in summary["preferences"]:
                parts.append(f"  • {p}")

        if summary.get("habits"):
            parts.append("\n**Habits:**")
            for h in summary["habits"]:
                parts.append(f"  • {h}")

        if summary.get("projects"):
            parts.append("\n**Projects:**")
            for p in summary["projects"]:
                parts.append(f"  • {p}")

        session = await self.get_session_stats()
        parts.append(f"\n**Session:** {session['duration_hours']}h | {session['interactions']} interactions | {session['unique_topics']} topics")

        return "\n".join(parts) if len(parts) > 1 else "Still learning about you!"

    def get_stats(self) -> dict:
        """Get profiler statistics."""
        return {
            "type": "profiler",
            "session_interactions": self._interaction_count,
            "session_topics": len(self._topics_touched),
            "session_duration_s": round(time.time() - self._session_start),
        }
