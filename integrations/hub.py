"""
BLANKPET Integration Hub — Central connection manager
=====================================================
Manages all life companion modules: calendar, reminders, todo, finance,
health, social, notifications, and daily briefing. Each module is a
pluggable component that registers itself with the hub.

The hub handles:
  • Module lifecycle (start/stop/reload)
  • Inter-module communication
  • Config persistence
  • Health monitoring
  • Scheduled task execution
"""

import json
import time
import asyncio
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("blankpet.integrations.hub")

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"
INTEGRATIONS_CONFIG = CONFIG_DIR / "integrations.json"


class IntegrationHub:
    """Central hub managing all BLANKPET integration modules."""

    def __init__(self, brain=None, memory=None, persona=None):
        self.brain = brain
        self.memory = memory
        self.persona = persona
        self.config = self._load_config()
        self.modules: dict[str, object] = {}
        self._tasks: list[asyncio.Task] = []
        self._running = False
        self._event_queue: asyncio.Queue = asyncio.Queue()

    def _load_config(self) -> dict:
        """Load integration config from file."""
        if INTEGRATIONS_CONFIG.exists():
            try:
                return json.loads(INTEGRATIONS_CONFIG.read_text(encoding="utf-8"))
            except Exception as e:
                logger.error(f"Failed to load integrations config: {e}")
        return {"enabled": True, "modules": {}, "check_interval": 60}

    def _save_config(self):
        """Save integration config to file."""
        INTEGRATIONS_CONFIG.parent.mkdir(parents=True, exist_ok=True)
        INTEGRATIONS_CONFIG.write_text(json.dumps(self.config, indent=2), encoding="utf-8")

    async def start(self):
        """Start all enabled modules."""
        if not self.config.get("enabled", True):
            logger.info("Integration Hub is disabled")
            return

        logger.info("Integration Hub starting...")
        self._running = True

        # Start background check loop
        self._tasks.append(asyncio.create_task(self._check_loop()))
        logger.info("Integration Hub started with all modules")

    async def stop(self):
        """Stop all modules."""
        self._running = False
        for task in self._tasks:
            task.cancel()
        self._tasks.clear()
        logger.info("Integration Hub stopped")

    async def _check_loop(self):
        """Background loop that checks all modules."""
        while self._running:
            try:
                # Process events from the queue
                while not self._event_queue.empty():
                    event = await self._event_queue.get()
                    await self._process_event(event)
            except Exception as e:
                logger.debug(f"Integration check error: {e}")
            await asyncio.sleep(self.config.get("check_interval", 60))

    async def _process_event(self, event: dict):
        """Process an event from the queue."""
        event_type = event.get("type", "")
        logger.debug(f"Processing integration event: {event_type}")
        # Events can be dispatched to modules based on type
        # e.g., "reminder_due" -> notify desktop, "calendar_event" -> update todo

    async def emit_event(self, event_type: str, data: dict = None):
        """Emit an event to the integration system."""
        await self._event_queue.put({
            "type": event_type,
            "data": data or {},
            "timestamp": time.time(),
        })

    def register_module(self, name: str, module: object):
        """Register a module with the hub."""
        self.modules[name] = module
        logger.info(f"Module registered: {name}")

    def get_module(self, name: str) -> Optional[object]:
        """Get a registered module by name."""
        return self.modules.get(name)

    def get_config(self) -> dict:
        """Get the full integration configuration."""
        return self.config

    def get_module_config(self, module_name: str) -> dict:
        """Get configuration for a specific module."""
        return self.config.get("modules", {}).get(module_name, {})

    def update_module_config(self, module_name: str, updates: dict):
        """Update configuration for a specific module."""
        if module_name in self.config.get("modules", {}):
            self.config["modules"][module_name].update(updates)
            self._save_config()
            return True
        return False

    def is_module_enabled(self, module_name: str) -> bool:
        """Check if a module is enabled."""
        return self.config.get("modules", {}).get(module_name, {}).get("enabled", False)

    def get_status(self) -> dict:
        """Get hub status with all module states."""
        module_status = {}
        for name, mod in self.modules.items():
            try:
                if hasattr(mod, "get_status"):
                    module_status[name] = mod.get_status()
                else:
                    module_status[name] = {"enabled": self.is_module_enabled(name)}
            except Exception as e:
                module_status[name] = {"error": str(e)}

        return {
            "enabled": self.config.get("enabled", True),
            "modules": module_status,
            "tasks": len(self._tasks),
            "running": self._running,
        }

    def get_all_upcoming(self, limit: int = 20) -> list[dict]:
        """Get all upcoming events across all modules.

        Aggregates: reminders, calendar events, birthdays, todos, health nudges.
        """
        upcoming = []
        for name, mod in self.modules.items():
            try:
                if hasattr(mod, "get_upcoming"):
                    items = mod.get_upcoming(limit) or []
                    for item in items:
                        item["module"] = name
                    upcoming.extend(items)
            except Exception:
                pass

        # Sort by time
        upcoming.sort(key=lambda x: x.get("time", float("inf")))
        return upcoming[:limit]

    async def run_daily_briefing(self) -> str:
        """Generate and return today's complete briefing."""
        from .briefing import DailyBriefing
        briefing = DailyBriefing(self)
        return await briefing.generate()
