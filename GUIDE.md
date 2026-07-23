# ✦ BLANKPET — Complete User Guide

> Your portable AI companion that remembers everything, keeps you healthy,
> manages your calendar, reminds you of important dates, tracks your tasks,
> syncs with your finances, and connects you with the people who matter.

---

## 🚀 First-Time Setup

### 1. Install & Start
```bash
# Windows: Just double-click
start.bat

# The menu will:
#   1. Check Python is installed
#   2. Create a virtual environment (first time only)
#   3. Install all dependencies (first time only)
#   4. Open your browser to the Admin Panel
#   5. Start BLANKPET
```

### 2. Add Demo Data (Optional — See How It Looks)
```bash
python seed_demo.py
```
This adds sample calendar events, reminders, tasks, and contacts so you can immediately explore the admin dashboard.

### 3. Add Your API Keys
Edit `config/providers.json` — add your OpenAI, Anthropic, or other API keys.
Or use the **Admin Panel → AI Providers** tab.

> **No API key?** BLANKPET auto-falls back to local Ollama models if you have them installed.

---

## 📊 Admin Panel Overview

Open **http://127.0.0.1:8010/admin** after starting.

| Tab | What You Can Do |
|-----|----------------|
| **Dashboard** | See live status: providers, memory stats, active persona |
| **AI Providers** | Add/remove/toggle LLM providers, test connections |
| **Personas** | Switch between pet personalities, see traits |
| **Memory** | View what BLANKPET remembers, clear memory |
| **Settings** | Configure pet name, temperature, max tokens |
| **Integrations** | Configure all life companion modules (see below) |

---

## 🧠 What BLANKPET Does For You

### 📅 Calendar
- Track events, meetings, appointments
- Add birthdays and anniversaries (auto-recurring yearly)
- See today's events and upcoming birthdays
- **Set via:** Admin, MCP tools, or direct API

### ⏰ Reminders
- One-time and recurring reminders
- Auto-reminders: stand up, drink water, take breaks
- Snooze or dismiss from the desktop pet
- Priority levels 1-5 (1 = most urgent)
- **Set via:** Admin, Chat, or API

### ✅ Tasks / To-Do
- Add tasks with due dates and priorities
- Categories: work, personal, health, finance, social
- See overdue and due-today tasks
- Track completion rate over time
- **Set via:** Admin, MCP tools, or API

### 🏃 Health Coach
- **Stand reminders** — every 45 minutes (configurable)
- **Water tracking** — goal of 8 glasses/day
- **Sleep schedule** — wind-down reminder at bedtime
- **Exercise days** — nudges on your workout days
- **Quiet hours** — no non-urgent notifications 10PM-8AM
- **Set via:** `config/integrations.json`

### 💰 Financial Sync
- Connects to your **FinancialPET** system
- Daily spending summary
- Large transaction alerts
- Monthly budget overview
- **Set via:** Set the URL in `config/integrations.json`

### 👥 Social Connector
- Track friends, family, colleagues
- Never forget a birthday or anniversary
- Get reminded to reach out to people
- See who you haven't contacted in a while
- **Set via:** Admin or API

### 📰 News & Sports
- Get headlines on topics you care about
- Track your favorite sports teams
- Morning briefing includes top stories
- **Set via:** `config/integrations.json` — add favorite teams

### 📋 Daily Briefing
- **🌅 Morning (7:30 AM):** Today's events, tasks, birthdays, health, finance
- **🌇 Evening (9:00 PM):** What you accomplished, what's pending, tomorrow's prep
- **Set via:** `config/integrations.json` — change times or disable sections

---

## 🎭 Personas (Multi-Character)

BLANKPET can be different characters! Each has unique traits and voice.

### Built-in: Default (Blanky)
- Friendly, curious, supportive
- Warm conversational style
- Loves learning about you

### Create Your Own
1. Copy `config/personas/default.yaml` → `config/personas/my-character.yaml`
2. Edit the YAML file:
   ```yaml
   name: "My Character"
   description: "A bold, adventurous companion"
   personality:
     traits:
       - bold
       - adventurous
       - witty
     mood_range:
       - energetic
       - dramatic
   voice:
     style: "bold and exciting"
     formality: 0.2
     humor: 0.8
     catchphrases:
       - "Adventure awaits!"
       - "Let's do something amazing!"
   ```
3. Switch in Admin Panel → Personas tab

---

## 🖥️ Desktop Pet Features

The pet at **http://127.0.0.1:8010/desktop** is your visual companion:

| Action | Result |
|--------|--------|
| **Hover** | Pet looks at your cursor |
| **Drag** | Move the pet anywhere on screen |
| **Double-click** | Pet celebrates! 🎉 |
| **Right-click** | Opens chat input — type to talk |
| **Idle** | Pet blinks, stretches, looks around |
| **Low energy** | Pet falls asleep |
| **Cursor near** | Pet wakes up and greets you |

---

## 🔌 MCP Tools (For AI Agent Integration)

BLANKPET exposes its capabilities as MCP tools. Connect from any MCP-compatible client:

```json
// Add to your AI agent's MCP config:
{
  "mcpServers": {
    "blankpet": {
      "command": "python",
      "args": ["path/to/BLANKPET/brain/mcp_server.py"]
    }
  }
}
```

Available tools:
- `blankpet_chat` — Chat with your pet
- `memory_search` — Search memories
- `memory_remember` — Store a fact
- `persona_switch` — Change character
- `integration_briefing` — Get daily briefing
- `integration_todo_add` — Add a task
- `integration_reminder_add` — Set a reminder
- `integration_calendar_add` — Add an event
- `integration_calendar_today` — See today's events
- `integration_social_contacts` — See contacts
- `integration_finance_summary` — Get financial summary
- `integration_health_status` — See health tracking

---

## ⚙️ Configuration Files

| File | What It Controls |
|------|-----------------|
| `config/config.json` | Core settings: pet name, temperature, ports |
| `config/providers.json` | AI API keys and provider priority |
| `config/integrations.json` | All life companion module settings |
| `config/personas/*.yaml` | Character definitions |
| `storage/calendar_events.json` | Calendar events (seeded by seed_demo.py) |
| `storage/reminders.json` | Reminders (seeded by seed_demo.py) |
| `storage/tasks.json` | Tasks (seeded by seed_demo.py) |
| `storage/contacts.json` | Social contacts (seeded by seed_demo.py) |
| `storage/memory.db` | SQLite long-term memory |
| `storage/chroma/` | ChromaDB vector memory |
| `storage/blankpet.log` | Activity log |

---

## 🔧 Troubleshooting

**Q: BLANKPET won't start**
→ Check Python 3.10+ is installed
→ Delete `venv/` folder and restart
→ Check `storage/blankpet.log` for errors

**Q: No AI responses**
→ Add API keys in `config/providers.json`
→ Or install Ollama: `ollama pull qwen2.5:7b`
→ Check provider health in Admin Dashboard

**Q: Desktop pet not showing**
→ Open http://127.0.0.1:8010/desktop in browser
→ The pet works in any modern browser

**Q: Can't save settings**
→ Check `storage/` folder exists
→ Run as normal user (not admin)

---

## 📝 Quick Reference

```bash
# Start BLANKPET
start.bat

# Seed demo data
python seed_demo.py

# Start without desktop
python main.py --no-desktop

# Start on custom port
python main.py --port 8080

# Start with debug logging
python main.py --debug

# API endpoints
GET  /api/status                    # System status
POST /api/chat                      # Chat with pet
GET  /admin                         # Admin panel
GET  /desktop                       # Desktop pet
GET  /api/integrations/briefing/morning  # Daily briefing
```

---

> **✦ BLANKPET — One pet to rule them all. Your companion, your memory, your life. ✦**
