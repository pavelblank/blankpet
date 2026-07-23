"""
BLANKPET — Demo Data Seeder
============================
Populates the system with sample data so you can immediately see
how BLANKPET works: calendar events, reminders, contacts, tasks, health data.

Run:  python seed_demo.py
"""

import json
import time
from pathlib import Path
from datetime import datetime, timedelta

BASE_DIR = Path(__file__).resolve().parent
STORAGE_DIR = BASE_DIR / "storage"
CONFIG_DIR = BASE_DIR / "config"

print("✦ BLANKPET Demo Data Seeder")
print("============================\n")


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"  ✓ Created: {path.name}")


def days_from_now(days, hour=9, minute=0):
    dt = datetime.now() + timedelta(days=days)
    return dt.replace(hour=hour, minute=minute, second=0).timestamp()


# ══════════════════════════════════════════════════════════════
# 1. CALENDAR EVENTS
# ══════════════════════════════════════════════════════════════
print("\n📅 Calendar Events:")

calendar_events = {
    "events": [
        {
            "id": "cal-001",
            "title": "Team Standup Meeting",
            "start_time": days_from_now(0, 10, 0),
            "end_time": days_from_now(0, 10, 30),
            "description": "Weekly team sync",
            "location": "Google Meet",
            "category": "meeting",
            "recurrence": "weekly",
            "reminders": [5, 15],
            "created_at": time.time(),
            "updated_at": time.time(),
            "completed": False,
        },
        {
            "id": "cal-002",
            "title": "🎂 Sarah's Birthday",
            "start_time": days_from_now(3, 9, 0),
            "end_time": days_from_now(4, 9, 0),
            "description": "Sarah's birthday — don't forget to call!",
            "location": "",
            "category": "birthday",
            "recurrence": "yearly",
            "reminders": [1440],
            "created_at": time.time(),
            "updated_at": time.time(),
            "completed": False,
        },
        {
            "id": "cal-003",
            "title": "💍 Mom and Dad's Anniversary",
            "start_time": days_from_now(14, 9, 0),
            "end_time": days_from_now(15, 9, 0),
            "description": "Send flowers and call",
            "location": "",
            "category": "anniversary",
            "recurrence": "yearly",
            "reminders": [10080],
            "created_at": time.time(),
            "updated_at": time.time(),
            "completed": False,
        },
        {
            "id": "cal-004",
            "title": "Dentist Appointment",
            "start_time": days_from_now(5, 14, 0),
            "end_time": days_from_now(5, 15, 0),
            "description": "Regular checkup",
            "location": "City Dental Clinic",
            "category": "appointment",
            "recurrence": "",
            "reminders": [60, 1440],
            "created_at": time.time(),
            "updated_at": time.time(),
            "completed": False,
        },
        {
            "id": "cal-005",
            "title": "Project Deadline — Q3 Report",
            "start_time": days_from_now(10, 17, 0),
            "end_time": days_from_now(10, 18, 0),
            "description": "Submit quarterly report",
            "location": "",
            "category": "work",
            "recurrence": "",
            "reminders": [1440, 10080],
            "created_at": time.time(),
            "updated_at": time.time(),
            "completed": False,
        },
        {
            "id": "cal-006",
            "title": "Gym Session — Upper Body",
            "start_time": days_from_now(1, 7, 0),
            "end_time": days_from_now(1, 8, 0),
            "description": "Monday upper body workout",
            "location": "FitLife Gym",
            "category": "health",
            "recurrence": "weekly",
            "reminders": [30],
            "created_at": time.time(),
            "updated_at": time.time(),
            "completed": False,
        },
        {
            "id": "cal-007",
            "title": "🎂 Mom's Birthday",
            "start_time": days_from_now(45, 9, 0),
            "end_time": days_from_now(46, 9, 0),
            "description": "Mom's birthday! Plan something special.",
            "location": "",
            "category": "birthday",
            "recurrence": "yearly",
            "reminders": [10080, 1440],
            "created_at": time.time(),
            "updated_at": time.time(),
            "completed": False,
        },
    ]
}
save_json(STORAGE_DIR / "calendar_events.json", calendar_events)


# ══════════════════════════════════════════════════════════════
# 2. REMINDERS
# ══════════════════════════════════════════════════════════════
print("\n⏰ Reminders:")

reminders = {
    "reminders": [
        {
            "id": "rem-001",
            "title": "🚶 Stand up and stretch!",
            "time": days_from_now(0, 10, 30),
            "category": "health",
            "recurrence": "daily",
            "priority": 4,
            "note": "Take a 2-minute walk",
            "action_url": "",
            "created_at": time.time(),
            "fired": False,
            "snoozed_until": 0,
            "dismissed": False,
        },
        {
            "id": "rem-002",
            "title": "💧 Drink water!",
            "time": days_from_now(0, 11, 0),
            "category": "health",
            "recurrence": "daily",
            "priority": 3,
            "note": "Fill your water bottle",
            "action_url": "",
            "created_at": time.time(),
            "fired": False,
            "snoozed_until": 0,
            "dismissed": False,
        },
        {
            "id": "rem-003",
            "title": "📋 Prepare for tomorrow's meeting",
            "time": days_from_now(0, 17, 0),
            "category": "work",
            "recurrence": "daily",
            "priority": 2,
            "note": "Review agenda and prepare notes",
            "action_url": "",
            "created_at": time.time(),
            "fired": False,
            "snoozed_until": 0,
            "dismissed": False,
        },
        {
            "id": "rem-004",
            "title": "💊 Take vitamins",
            "time": days_from_now(0, 8, 0),
            "category": "health",
            "recurrence": "daily",
            "priority": 3,
            "note": "Vitamin D + Omega 3",
            "action_url": "",
            "created_at": time.time(),
            "fired": False,
            "snoozed_until": 0,
            "dismissed": False,
        },
        {
            "id": "rem-005",
            "title": "📞 Call John — catch up",
            "time": days_from_now(2, 12, 0),
            "category": "social",
            "recurrence": "",
            "priority": 3,
            "note": "It's been a while since we talked",
            "action_url": "",
            "created_at": time.time(),
            "fired": False,
            "snoozed_until": 0,
            "dismissed": False,
        },
        {
            "id": "rem-006",
            "title": "📊 Review monthly budget",
            "time": days_from_now(7, 18, 0),
            "category": "finance",
            "recurrence": "monthly",
            "priority": 2,
            "note": "Check spending against budget",
            "action_url": "",
            "created_at": time.time(),
            "fired": False,
            "snoozed_until": 0,
            "dismissed": False,
        },
        {
            "id": "rem-007",
            "title": "🤸 Eye break! Look away from screen",
            "time": days_from_now(0, 14, 0),
            "category": "health",
            "recurrence": "daily",
            "priority": 4,
            "note": "20-20-20 rule: every 20 min, look 20 feet away for 20 sec",
            "action_url": "",
            "created_at": time.time(),
            "fired": False,
            "snoozed_until": 0,
            "dismissed": False,
        },
        {
            "id": "rem-008",
            "title": "🌙 Wind down for bed",
            "time": days_from_now(0, 22, 0),
            "category": "health",
            "recurrence": "daily",
            "priority": 3,
            "note": "Put away screens, read a book",
            "action_url": "",
            "created_at": time.time(),
            "fired": False,
            "snoozed_until": 0,
            "dismissed": False,
        },
    ]
}
save_json(STORAGE_DIR / "reminders.json", reminders)


# ══════════════════════════════════════════════════════════════
# 3. TASKS (TO-DO)
# ══════════════════════════════════════════════════════════════
print("\n✅ Tasks:")

tasks = {
    "tasks": [
        {
            "id": "task-001",
            "title": "Complete Q3 project report",
            "due_date": days_from_now(5, 17, 0),
            "priority": 1,
            "category": "work",
            "notes": "Include metrics, achievements, and next quarter goals",
            "project": "Work",
            "estimated_minutes": 120,
            "completed": False,
            "completed_at": 0,
            "created_at": time.time(),
            "tags": ["report", "quarterly"],
        },
        {
            "id": "task-002",
            "title": "Buy groceries — weekly shopping",
            "due_date": days_from_now(1, 12, 0),
            "priority": 3,
            "category": "personal",
            "notes": "Milk, eggs, bread, vegetables, fruits, chicken",
            "project": "Personal",
            "estimated_minutes": 45,
            "completed": False,
            "completed_at": 0,
            "created_at": time.time(),
            "tags": ["shopping"],
        },
        {
            "id": "task-003",
            "title": "Review pull requests on GitHub",
            "due_date": days_from_now(0, 16, 0),
            "priority": 2,
            "category": "work",
            "notes": "3 PRs waiting for review",
            "project": "Open Source",
            "estimated_minutes": 60,
            "completed": False,
            "completed_at": 0,
            "created_at": time.time(),
            "tags": ["github", "code-review"],
        },
        {
            "id": "task-004",
            "title": "Schedule dentist appointment",
            "due_date": days_from_now(3, 12, 0),
            "priority": 3,
            "category": "personal",
            "notes": "Call Dr. Smith's office — (555) 123-4567",
            "project": "Health",
            "estimated_minutes": 10,
            "completed": False,
            "completed_at": 0,
            "created_at": time.time(),
            "tags": ["health"],
        },
        {
            "id": "task-005",
            "title": "Update personal website portfolio",
            "due_date": days_from_now(14, 12, 0),
            "priority": 3,
            "category": "work",
            "notes": "Add new projects and update bio",
            "project": "Personal Brand",
            "estimated_minutes": 90,
            "completed": False,
            "completed_at": 0,
            "created_at": time.time(),
            "tags": ["website", "portfolio"],
        },
        {
            "id": "task-006",
            "title": "📝 Write blog post on AI agents",
            "due_date": days_from_now(7, 12, 0),
            "priority": 2,
            "category": "work",
            "notes": "Topic: Building personal AI companions with MCP + RAG",
            "project": "Writing",
            "estimated_minutes": 180,
            "completed": False,
            "completed_at": 0,
            "created_at": time.time(),
            "tags": ["writing", "ai", "blog"],
        },
        {
            "id": "task-007",
            "title": "Pay electricity bill",
            "due_date": days_from_now(2, 12, 0),
            "priority": 1,
            "category": "finance",
            "notes": "Due in 3 days — late fee applies after",
            "project": "Finance",
            "estimated_minutes": 5,
            "completed": False,
            "completed_at": 0,
            "created_at": time.time(),
            "tags": ["bills", "urgent"],
        },
    ]
}
save_json(STORAGE_DIR / "tasks.json", tasks)


# ══════════════════════════════════════════════════════════════
# 4. CONTACTS (SOCIAL)
# ══════════════════════════════════════════════════════════════
print("\n👥 Contacts:")

contacts = {
    "contacts": [
        {
            "id": "con-001",
            "name": "Sarah Johnson",
            "relationship": "friend",
            "birthday": "08-15",
            "anniversary": "",
            "phone": "+1 (555) 234-5678",
            "email": "sarah.j@email.com",
            "notes": "Met at coding bootcamp. Loves hiking and photography.",
            "tags": ["close-friend", "tech"],
            "created_at": time.time(),
            "last_contacted": days_from_now(-14),
            "interaction_count": 12,
        },
        {
            "id": "con-002",
            "name": "Mom",
            "relationship": "family",
            "birthday": "09-05",
            "anniversary": "06-12",
            "phone": "+1 (555) 345-6789",
            "email": "mom@email.com",
            "notes": "Loves gardening and cooking. Call every Sunday.",
            "tags": ["family", "important"],
            "created_at": time.time(),
            "last_contacted": days_from_now(-3),
            "interaction_count": 85,
        },
        {
            "id": "con-003",
            "name": "Dad",
            "relationship": "family",
            "birthday": "03-22",
            "anniversary": "06-12",
            "phone": "+1 (555) 456-7890",
            "email": "dad@email.com",
            "notes": "Retired. Loves fishing and woodworking.",
            "tags": ["family", "important"],
            "created_at": time.time(),
            "last_contacted": days_from_now(-7),
            "interaction_count": 78,
        },
        {
            "id": "con-004",
            "name": "Alex Chen",
            "relationship": "colleague",
            "birthday": "11-08",
            "anniversary": "",
            "phone": "+1 (555) 567-8901",
            "email": "alex.chen@company.com",
            "notes": "Work together on AI projects. Very knowledgeable about ML.",
            "tags": ["work", "ai"],
            "created_at": time.time(),
            "last_contacted": days_from_now(-5),
            "interaction_count": 23,
        },
        {
            "id": "con-005",
            "name": "Emily Rodriguez",
            "relationship": "friend",
            "birthday": "04-30",
            "anniversary": "",
            "phone": "+1 (555) 678-9012",
            "email": "emily.r@email.com",
            "notes": "College roommate. Now lives in Chicago. Loves art museums.",
            "tags": ["close-friend", "creative"],
            "created_at": time.time(),
            "last_contacted": days_from_now(-30),
            "interaction_count": 45,
        },
        {
            "id": "con-006",
            "name": "Dr. James Wilson",
            "relationship": "colleague",
            "birthday": "",
            "anniversary": "",
            "phone": "+1 (555) 789-0123",
            "email": "jwilson@university.edu",
            "notes": "Research collaborator. Working on NLP paper together.",
            "tags": ["work", "research", "academic"],
            "created_at": time.time(),
            "last_contacted": days_from_now(-2),
            "interaction_count": 18,
        },
        {
            "id": "con-007",
            "name": "Lisa Park",
            "relationship": "friend",
            "birthday": "07-14",
            "anniversary": "",
            "phone": "+1 (555) 890-1234",
            "email": "lisa.p@email.com",
            "notes": "Gym buddy. We do CrossFit together on Tuesdays and Thursdays.",
            "tags": ["friend", "fitness"],
            "created_at": time.time(),
            "last_contacted": days_from_now(-1),
            "interaction_count": 32,
        },
    ]
}
save_json(STORAGE_DIR / "contacts.json", contacts)


# ══════════════════════════════════════════════════════════════
# 5. INTERACTIONS LOG
# ══════════════════════════════════════════════════════════════
print("\n💬 Interaction Log:")

interactions = {
    "interactions": [
        {"id": "int-001", "contact_id": "con-002", "type": "call", "notes": "Sunday call with Mom", "timestamp": days_from_now(-3)},
        {"id": "int-002", "contact_id": "con-003", "type": "call", "notes": "Weekend chat with Dad", "timestamp": days_from_now(-7)},
        {"id": "int-003", "contact_id": "con-001", "type": "message", "notes": "Chat about upcoming hiking trip", "timestamp": days_from_now(-14)},
        {"id": "int-004", "contact_id": "con-004", "type": "meeting", "notes": "Standup meeting + PR discussion", "timestamp": days_from_now(-5)},
        {"id": "int-005", "contact_id": "con-006", "type": "email", "notes": "Sent paper draft for review", "timestamp": days_from_now(-2)},
        {"id": "int-006", "contact_id": "con-007", "type": "in-person", "notes": "CrossFit session", "timestamp": days_from_now(-1)},
        {"id": "int-007", "contact_id": "con-005", "type": "message", "notes": "Happy birthday message", "timestamp": days_from_now(-60)},
    ]
}
save_json(STORAGE_DIR / "interactions.json", interactions)

# ══════════════════════════════════════════════════════════════
# 6. API KEY REMINDER
# ══════════════════════════════════════════════════════════════
print("\n🔑 Provider Config Reminder:")
print("  📝 Add your API keys in config/providers.json")
print("     - OpenAI:    sk-... (or set OPENAI_API_KEY env var)")
print("     - Anthropic: sk-ant-... (or set ANTHROPIC_API_KEY)")
print("     - Google:    AIza... (or set GOOGLE_API_KEY env var)")
print("  💡 Or just install Ollama for local AI:")
print("     ollama pull qwen2.5:7b")


# ══════════════════════════════════════════════════════════════
# SUMMARY
# ══════════════════════════════════════════════════════════════
print("\n" + "=" * 50)
print("✦ DEMO DATA LOADED SUCCESSFULLY!")
print("=" * 50)
print(f"\n  📅 {len(calendar_events['events'])} calendar events")
print(f"  ⏰ {len(reminders['reminders'])} reminders")
print(f"  ✅ {len(tasks['tasks'])} tasks")
print(f"  👥 {len(contacts['contacts'])} contacts")
print(f"  💬 {len(interactions['interactions'])} interactions")
print()
print("  Next steps:")
print("  1. python main.py  — Start BLANKPET")
print("  2. Open http://127.0.0.1:8010/admin  — See your dashboard")
print("  3. Add your API keys in config/providers.json")
print()
