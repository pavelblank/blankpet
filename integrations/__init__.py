"""
BLANKPET Integration Hub — Life companion modules
"""
import json
import time
import asyncio
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("blankpet.integrations")


class IntegrationHub:
    """Central hub for all life companion modules."""

    def __init__(self, brain=None, memory=None, persona=None):
        self.brain = brain
        self.memory = memory
        self.persona = persona
        self._modules = {}
        self._running = False
        self._tasks = []
        self.config = {}
        self.storage_path = Path("storage")

    def register_module(self, name: str, module):
        self._modules[name] = module
        logger.info(f"Registered integration module: {name}")

    def get_module(self, name: str):
        return self._modules.get(name)

    async def start(self):
        self._running = True
        for name, mod in self._modules.items():
            if hasattr(mod, "start"):
                try:
                    await mod.start()
                except Exception as e:
                    logger.error(f"Failed to start module {name}: {e}")
        logger.info(f"Integration Hub started with {len(self._modules)} modules")

    async def stop(self):
        self._running = False
        for task in self._tasks:
            task.cancel()

    def get_status(self) -> dict:
        modules = {}
        for name, mod in self._modules.items():
            if hasattr(mod, "get_status"):
                modules[name] = mod.get_status()
            else:
                modules[name] = {"enabled": True}
        return {"enabled": True, "modules": modules, "count": len(modules)}

    def get_all_upcoming(self, limit: int = 20) -> list:
        items = []
        for name, mod in self._modules.items():
            if hasattr(mod, "get_upcoming"):
                try:
                    items.extend(mod.get_upcoming(limit))
                except Exception:
                    pass
        return sorted(items, key=lambda x: x.get("time", 0))[:limit]


# ─── Calendar Module ───
class CalendarModule:
    def __init__(self, hub):
        self.hub = hub
        self.events_file = hub.storage_path / "calendar_events.json"
        self._events = self._load()

    def _load(self):
        if self.events_file.exists():
            try:
                return json.loads(self.events_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return []

    def _save(self):
        self.events_file.parent.mkdir(parents=True, exist_ok=True)
        self.events_file.write_text(json.dumps(self._events, indent=2, ensure_ascii=False), encoding="utf-8")

    async def start(self):
        pass

    def get_status(self):
        return {"enabled": True, "events": len(self._events)}

    def get_upcoming(self, limit=20):
        now = time.time()
        return [e for e in self._events if e.get("start_time", 0) > now][:limit]

    async def add_event(self, title, start_time, end_time=0, description="", category="event"):
        event = {
            "id": f"evt-{int(time.time()*1000)}",
            "title": title, "start_time": start_time,
            "end_time": end_time or start_time + 3600,
            "description": description, "category": category,
            "created": time.time(),
        }
        self._events.append(event)
        self._save()
        return event["id"]

    async def delete_event(self, event_id):
        before = len(self._events)
        self._events = [e for e in self._events if e.get("id") != event_id]
        if len(self._events) < before:
            self._save()
            return True
        return False


# ─── Reminder Module ───
class ReminderEngine:
    def __init__(self, hub):
        self.hub = hub
        self.reminders_file = hub.storage_path / "reminders.json"
        self._reminders = self._load()

    def _load(self):
        if self.reminders_file.exists():
            try:
                return json.loads(self.reminders_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return []

    def _save(self):
        self.reminders_file.parent.mkdir(parents=True, exist_ok=True)
        self.reminders_file.write_text(json.dumps(self._reminders, indent=2, ensure_ascii=False), encoding="utf-8")

    async def start(self):
        pass

    def get_status(self):
        return {"enabled": True, "reminders": len(self._reminders)}

    def get_upcoming(self, limit=20):
        now = time.time()
        return [r for r in self._reminders if r.get("time", 0) > now and not r.get("dismissed")][:limit]

    async def add_reminder(self, title, reminder_time, category="general", priority=3, note=""):
        rid = f"rem-{int(time.time()*1000)}"
        self._reminders.append({
            "id": rid, "title": title, "time": reminder_time,
            "category": category, "priority": priority, "note": note,
            "created": time.time(), "dismissed": False,
        })
        self._save()
        return rid

    async def dismiss_reminder(self, rid):
        for r in self._reminders:
            if r.get("id") == rid:
                r["dismissed"] = True
                self._save()
                return True
        return False


# ─── Todo Module ───
class TodoModule:
    def __init__(self, hub):
        self.hub = hub
        self.tasks_file = hub.storage_path / "tasks.json"
        self._tasks = self._load()

    def _load(self):
        if self.tasks_file.exists():
            try:
                return json.loads(self.tasks_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return []

    def _save(self):
        self.tasks_file.parent.mkdir(parents=True, exist_ok=True)
        self.tasks_file.write_text(json.dumps(self._tasks, indent=2, ensure_ascii=False), encoding="utf-8")

    async def start(self):
        pass

    def get_status(self):
        return {"enabled": True, "tasks": len(self._tasks), "pending": sum(1 for t in self._tasks if not t.get("completed"))}

    def get_upcoming(self, limit=20):
        return [t for t in self._tasks if not t.get("completed")][:limit]

    async def add_task(self, title, due_date=0, priority=3, category="general", notes=""):
        # Re-read from disk first: the desktop pet writes this same file, so the
        # in-memory copy loaded at startup is almost always stale. Saving it blindly
        # would wipe anything the pet added since.
        self._tasks = self._load()

        # Duplicate guard. This endpoint used to be called in a loop with the pet's
        # whole task list on every save, which appended the same titles over and over
        # until storage/tasks.json held 2929 copies of one task. Even though that
        # caller is gone, never let an identical open task be added twice.
        title_key = (title or "").strip().lower()
        if not title_key:
            return None
        for t in self._tasks:
            if not t.get("completed") and (t.get("title") or "").strip().lower() == title_key:
                return t.get("id")

        tid = f"task-{int(time.time()*1000)}"
        self._tasks.append({
            "id": tid, "title": title, "due_date": due_date,
            "priority": priority, "category": category, "notes": notes,
            "completed": False, "created": time.time(),
        })
        self._save()
        return tid

    async def complete_task(self, task_id):
        self._tasks = self._load()  # pet may have changed the file since startup
        for t in self._tasks:
            if t.get("id") == task_id:
                t["completed"] = True
                t["completed_at"] = time.time()
                self._save()
                return True
        return False


# ─── Finance Module ───
class FinanceModule:
    def __init__(self, hub):
        self.hub = hub
        self.config = hub.config.get("modules", {}).get("finance", {})

    async def start(self):
        pass

    def get_status(self):
        return {"enabled": True, "available": False, "note": "Connect FinancialPET for live data"}

    def get_upcoming(self, limit=20):
        return []


# ─── Health Module ───
class HealthCoach:
    def __init__(self, hub):
        self.hub = hub
        self.health_file = hub.storage_path / "health.json"
        self._data = self._load()
        self.config = hub.config.get("modules", {}).get("health", {})

    def _load(self):
        if self.health_file.exists():
            try:
                data = json.loads(self.health_file.read_text(encoding="utf-8"))
                today = time.strftime("%Y-%m-%d")
                if data.get("date") != today:
                    data["water_glasses"] = 0
                    data["stand_count"] = 0
                    data["exercise_minutes"] = 0
                    data["date"] = today
                return data
            except Exception:
                pass
        return {"water_glasses": 0, "stand_count": 0, "exercise_minutes": 0, "sleep_hours": 0, "date": time.strftime("%Y-%m-%d")}

    def _save(self):
        self.health_file.parent.mkdir(parents=True, exist_ok=True)
        self.health_file.write_text(json.dumps(self._data, indent=2), encoding="utf-8")

    async def start(self):
        pass

    def get_status(self):
        return self._data

    def get_upcoming(self, limit=20):
        return []

    async def log_water(self, glasses=1):
        self._data["water_glasses"] = self._data.get("water_glasses", 0) + glasses
        self._save()

    async def log_exercise(self, minutes=15):
        self._data["exercise_minutes"] = self._data.get("exercise_minutes", 0) + minutes
        self._save()

    async def log_stand(self):
        self._data["stand_count"] = self._data.get("stand_count", 0) + 1
        self._save()

    async def log_sleep(self, hours=8):
        self._data["sleep_hours"] = hours
        self._save()


# ─── Social Module ───
class SocialConnector:
    def __init__(self, hub):
        self.hub = hub
        self.social_file = hub.storage_path / "social.json"
        self._data = self._load()

    def _load(self):
        if self.social_file.exists():
            try:
                return json.loads(self.social_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"contacts": [], "upcoming_birthdays": []}

    def _save(self):
        self.social_file.parent.mkdir(parents=True, exist_ok=True)
        self._update_birthdays()
        self.social_file.write_text(json.dumps(self._data, indent=2, ensure_ascii=False), encoding="utf-8")

    def _update_birthdays(self):
        upcoming = []
        now = time.time()
        for c in self._data.get("contacts", []):
            bd = c.get("birthday", "")
            if not bd:
                continue
            try:
                bd_time = time.mktime(time.strptime(bd, "%Y-%m-%d"))
                this_year = time.strftime(f"{time.localtime().year}-{bd[5:]}")
                bd_this_year = time.mktime(time.strptime(this_year, "%Y-%m-%d"))
                if bd_this_year < now:
                    bd_this_year += 365.25 * 86400
                days_until = int((bd_this_year - now) / 86400)
                upcoming.append({"contact": c["name"], "date": bd, "days_until": days_until})
            except Exception:
                pass
        self._data["upcoming_birthdays"] = sorted(upcoming, key=lambda x: x["days_until"])

    async def start(self):
        pass

    def get_status(self):
        return {"enabled": True, "contacts": len(self._data.get("contacts", []))}

    def get_upcoming(self, limit=20):
        return []

    async def add_contact(self, name, relationship="friend", birthday="", notes=""):
        cid = f"con-{int(time.time()*1000)}"
        self._data.setdefault("contacts", []).append({
            "id": cid, "name": name, "relationship": relationship,
            "birthday": birthday, "notes": notes,
            "created": time.time(), "last_contacted": 0,
        })
        self._save()
        return cid

    async def remove_contact(self, contact_id):
        before = len(self._data.get("contacts", []))
        self._data["contacts"] = [c for c in self._data.get("contacts", []) if c.get("id") != contact_id]
        if len(self._data.get("contacts", [])) < before:
            self._save()
            return True
        return False

    async def log_contact(self, contact_id):
        for c in self._data.get("contacts", []):
            if c.get("id") == contact_id:
                c["last_contacted"] = time.time()
                self._save()
                return True
        return False


# ─── Notification System ───
class NotificationSystem:
    def __init__(self, hub):
        self.hub = hub
        self.notif_file = hub.storage_path / "notifications.json"
        self._notifications = self._load()

    def _load(self):
        if self.notif_file.exists():
            try:
                return json.loads(self.notif_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return []

    def _save(self):
        self.notif_file.parent.mkdir(parents=True, exist_ok=True)
        self.notif_file.write_text(json.dumps(self._notifications[-100:], indent=2, ensure_ascii=False), encoding="utf-8")

    async def start(self):
        pass

    def get_status(self):
        unread = sum(1 for n in self._notifications if not n.get("read"))
        return {"enabled": True, "total": len(self._notifications), "unread": unread}

    def get_upcoming(self, limit=20):
        return [n for n in self._notifications if not n.get("read")][:limit]

    async def add_notification(self, title, body="", category="general", priority=3):
        nid = f"notif-{int(time.time()*1000)}"
        self._notifications.append({
            "id": nid, "title": title, "body": body,
            "category": category, "priority": priority,
            "created": time.time(), "read": False,
        })
        self._save()
        return nid

    async def mark_read(self, notif_id):
        for n in self._notifications:
            if n.get("id") == notif_id:
                n["read"] = True
                self._save()
                return True
        return False


# ─── Daily Briefing ───
class DailyBriefing:
    def __init__(self, hub):
        self.hub = hub

    async def start(self):
        pass

    def get_status(self):
        return {"enabled": True}

    def get_upcoming(self, limit=20):
        return []

    async def generate(self, moment="morning"):
        parts = []
        parts.append(f"🌅 **Good {moment.title()}!**\n")

        # Weather placeholder
        parts.append("☀️ Today looks like a great day!\n")

        # Calendar
        cal = self.hub.get_module("calendar")
        if cal:
            upcoming = cal.get_upcoming(limit=3)
            if upcoming:
                parts.append("📅 **Upcoming Events:**")
                for e in upcoming:
                    d = time.strftime("%b %d %I:%M%p", time.localtime(e.get("start_time", 0)))
                    parts.append(f"  • {e['title']} — {d}")
                parts.append("")

        # Reminders
        rem = self.hub.get_module("reminders")
        if rem:
            upcoming = rem.get_upcoming(limit=3)
            if upcoming:
                parts.append("⏰ **Reminders:**")
                for r in upcoming:
                    parts.append(f"  • {r['title']}")
                parts.append("")

        # Tasks
        todo = self.hub.get_module("todo")
        if todo:
            pending = todo.get_upcoming(limit=3)
            if pending:
                parts.append("✅ **Tasks:**")
                for t in pending:
                    parts.append(f"  • {t['title']}")
                parts.append("")

        # Health
        health = self.hub.get_module("health")
        if health:
            h = health.get_status()
            parts.append(f"💧 Water: {h.get('water_glasses', 0)} glasses | 🏃 Exercise: {h.get('exercise_minutes', 0)} min")

        # Social
        social = self.hub.get_module("social")
        if social:
            sd = social._data
            bdays = sd.get("upcoming_birthdays", [])[:2]
            if bdays:
                parts.append("🎂 **Birthdays:**")
                for b in bdays:
                    parts.append(f"  • {b['contact']} — in {b['days_until']} days")

        return "\n".join(parts)


# ─── News Module ───
class NewsModule:
    def __init__(self, hub):
        self.hub = hub
        self._headlines = []
        self._scores = []

    async def start(self):
        pass

    def get_status(self):
        return {"enabled": True, "headlines": len(self._headlines), "scores": len(self._scores)}

    def get_upcoming(self, limit=20):
        return []

    async def refresh(self):
        # Placeholder — can be connected to a news API
        self._headlines = []
        self._scores = []
