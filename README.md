# 🐾 BLANKPET

**A desktop pet that actually looks after you.**

BLANKPET is a floating, animated companion that lives on your screen. It walks around, reacts when you click it, gets visibly sad if you ignore it — and quietly runs a task manager, alarm clock, weather station and health-nudge system behind its cute face.

It runs entirely on your machine. No account, no cloud, no API key required.

```
        ╭─────────────────╮
        │   ( ˶ᵔ ᵕ ᵔ˶ )   │   "It's 2 PM — did you finish that report?"
        ╰────────┬────────╯
                 ▼
    ┌────────────────────────────┐
    │   ✅ Done      ⏳ Not yet   │
    └────────────────────────────┘
```

---

## Table of contents

- [What it does](#what-it-does)
- [Screens & surfaces](#screens--surfaces)
- [Requirements](#requirements)
- [Installation](#installation)
- [First run](#first-run)
- [User manual](#user-manual)
- [Admin panel](#admin-panel)
- [Optional: AI chat](#optional-ai-chat)
- [Optional: Google Calendar](#optional-google-calendar)
- [Configuration files](#configuration-files)
- [Adding your own content](#adding-your-own-content)
- [Troubleshooting](#troubleshooting)
- [Architecture](#architecture)

---

## What it does

| | Feature | Detail |
|---|---|---|
| 🎭 | **24 animated characters** | CoPet-style pixel sprites — cats, dragons, pandas, a mecha. Rotates every few minutes, or pin one and keep it. |
| 📝 | **Tasks that follow up** | Nudges you 15 minutes before a task is due, then asks **Done / Not yet**. "Not yet" goes quiet for an hour and asks again — and keeps returning on later days until it's genuinely finished. |
| 🗂 | **History, kept forever** | Finished items leave the pet and land in the admin history list. Nothing is auto-deleted; Delete there is a real purge. |
| ⏰ | **Reminders & events** | Two alerts each — 15 minutes before, then on time. Events archive themselves once they're over. |
| ⏱ | **Alarms** | Countdown timers in hours/minutes. "+10 min" snoozes, and the pet gets progressively cheekier every time you push it back. |
| 🌤 | **Live weather & time** | Ask "what's the weather" or "what time is it". Free Open-Meteo — no account, no key. Refreshes every 10 minutes; a reading older than 30 minutes is never presented as current. |
| 🕐 | **Hourly chime** | Announces the hour, and volunteers the weather now and then. |
| 💧 | **Health nudges** | Water, stretch, break and sleep reminders on your own intervals. "Later" is a snooze, never a dismissal — and the commentary escalates the more you skip. |
| 😢 | **Real feelings** | Ignore it 30 minutes and it gets sad. An hour, angry. Two hours, it cries. Any click resets it. |
| 😴 | **Do not disturb** | "Make Sleep" parks the pet and silences everything except alarms you set yourself. |
| 💬 | **1,200+ responses** | Cat facts, science, space, world records, AI history, sport, tech, jokes, moods — served through a no-repeat rotation, so lines don't come round again for days. |
| 🔊 | **Sound & voice** | Sound effects, optional text-to-speech, and voice input from your mic. |
| 🤖 | **Optional AI** | Keyword answers stay instant and free; only questions nothing matches are sent to an AI provider (local Ollama, OpenAI, Anthropic, Gemini, OpenRouter…). |

---

## Screens & surfaces

BLANKPET has three faces:

1. **The pet** — a borderless, transparent, always-on-top window. Left-click for the menu, drag to move.
2. **The admin panel** — `http://127.0.0.1:8010/admin`, opens automatically at startup.
3. **The API** — FastAPI on port `8010`, ~70 routes. Anything the panel does, you can do with `curl`.

---

## Requirements

- **Windows 10/11** (the floating window uses Windows transparency; everything else is cross-platform)
- **Python 3.11+**
- ~2 GB disk for dependencies (ChromaDB and sentence-transformers are the bulk)
- Optional: [Ollama](https://ollama.com) for local AI chat
- Optional: a microphone for voice input

---

## Installation

```bash
git clone https://github.com/YOUR_USERNAME/blankpet.git
cd blankpet

python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
```

That's it — no keys, no accounts, no configuration needed to start.

> **If `pyaudio` fails to build on Windows**, install a prebuilt wheel with
> `pip install pipwin && pipwin install pyaudio`, or just remove it from `requirements.txt`.
> Voice *input* stops working; nothing else is affected.

---

## First run

```bash
start.bat
```

or directly:

```bash
venv\Scripts\python.exe pet.py
```

Three things happen:

1. 20 sprite sheets load and a random character appears, bottom-right.
2. The API server starts on `127.0.0.1:8010`.
3. Your browser opens the admin panel.

**To stop:** left-click the pet → **Stop Pet**.

> Only one copy runs at a time — starting a second instance shuts the first down cleanly.

---

## User manual

### The pet menu

**Left-click** for the menu, **drag** to reposition. The pet wanders on its own and always stays clear of the taskbar.

| Menu | Contents |
|---|---|
| **Chat with me…** | A small input box; answers appear in the speech bubble. |
| **Greet!** | Say hello. |
| **Tasks & Reminders** | Add Task / Set Reminder / Add Event / Set Alarm, plus the Show lists. |
| **Care** | Make Sleep, Cuddle, Tickle, Treat, Nap, Party, Sing, Hug. |
| **Persona** | Switch character — only ones with artwork that are enabled appear. |
| **Mute / Unmute** | Silences sound effects and voice. |
| **Open Admin** | Opens the panel in your browser. |
| **Stop Pet** | Quits. |

### Tasks, reminders and events

Add via the pet menu, or the admin **Tasks** tab where you can also set a date and time. Every task carries a due date — leave it blank and it defaults to 23:59 today.

```
15 min before  →  "⏰ 'Report' is due in 15 minutes!"        (bubble)
at due time    →  "📝 'Report' is due — did you finish it?"  (Done / Not yet)
                       │
        ┌──────────────┴──────────────┐
     ✅ Done                      ⏳ Not yet
        │                             │
   archived to history        silent 1 hour, then asks again
                              (and again on following days)
```

Ignoring the prompt counts as "Not yet" after 30 seconds, so it never wedges your screen.

**Reminders and events** get two alerts — 15 minutes before, then on time. The second carries the buttons. Events archive themselves once their end time passes.

### Alarms

Pet menu → *Tasks & Reminders* → *Set Alarm*. Three boxes: **hours**, **minutes**, optional label.

When it fires you get **✅ Stop** or **⏳ +10 min**. Keep snoozing and the pet starts commenting:

> *Time's up AGAIN! That's 25m + 10.*
> *Third time! Your "10 more minutes" is a lie.*
> *😹 6 snoozes. At this point it's a lifestyle.*

Alarms are prioritised above everything else and ring even in do-not-disturb — you set them deliberately, so the pet respects that.

### Chatting

Click **Chat with me…** and type. Answers come from local pools instantly (typically under 30 ms):

- *"what time is it"* · *"what's the date"*
- *"what's the weather"* · *"how hot is it"* · *"is it raining"*
- *"tell me a joke"* · *"how are you"* · *"what can you do"*
- *"add task buy milk"* · *"remind me to call mum"*

With [AI configured](#optional-ai-chat), anything the pools don't cover goes to your provider instead of a generic reply. A `🤔 …` bubble appears while it thinks.

### Moods and the attention ladder

The pet has real state — mood, energy, hunger and affection all decay over time — and it shows: sprite pose, sounds and lines all follow how it feels.

If you don't interact at all:

| Ignored for | The pet |
|---|---|
| **30 minutes** | Gets quietly sad — *"Half an hour and not one click. I noticed."* |
| **1 hour** | Gets annoyed — *"An HOUR. A full hour! Not one click!"* |
| **2 hours** | Cries — *"TWO HOURS. I thought you'd forgotten me."* |

It keeps seeking attention every 10 minutes at its current stage rather than sulking once and going quiet. **Any** click, chat message or care action resets it instantly.

Thresholds live in `NEGLECT_STAGES` near the top of `pet.py` if you want it more or less needy.

### Do not disturb

Care → **😴 Make Sleep**. The pet parks, stops wandering, stops talking, and shows the occasional `💤 zzz…`. Health nudges and task prompts are held back — nothing is lost, they surface when you wake it. Alarms still ring.

Care → **☀️ Wake Up** to bring it back.

### Health nudges

Water every 5 minutes, stretch every 20, a break every 2 hours, sleep after 10 — all configurable in admin.

Each offers **✅ Yes, I did!** or **⏳ Later**. *Later is a snooze, not a dismissal* — it returns in 5 minutes, and the tone escalates:

> *😌 Fine, fine — I'll ask again in a bit!*
> *🤨 That's twice now. I'm watching you.*
> *😤 I'm a PET. Nagging is my whole job!*

---

## Admin panel

`http://127.0.0.1:8010/admin`

| Tab | What you can do |
|---|---|
| **Dashboard** | Live status, uptime, provider health, memory stats. |
| **AI Providers** | Add / edit / delete providers, enable-disable, and **Test** each with a real live call. |
| **Tasks & Reminders** | Full CRUD for tasks, reminders, events and alarms, plus the read-only **History** section. |
| **Characters** | Enable/disable, rename, delete, switch — and choose **auto-rotate** or **keep one character**. |
| **Memory** | What the pet has recorded about your habits. |
| **Integrations** | Time & weather, Google Calendar, pet voice, sound effects, health-nudge intervals. |

Renames and character changes reach the running pet within 3 seconds — no restart.

---

## Optional: AI chat

Without this, chat is keyword-driven and instant. With it, unmatched questions get real answers.

### Local and free — Ollama

```bash
# install from https://ollama.com, then:
ollama pull llama3.2:3b
```

Admin → **AI Providers** → the Ollama entry already exists. Set the model to exactly what `ollama list` shows, hit **Test**, done.

> ⚠️ **If `OLLAMA_HOST=0.0.0.0` is set in your environment**, that's a *server bind* address — clients cannot connect to it. BLANKPET works around this by using the provider's Base URL explicitly, but if other Ollama tools fail to connect, that variable is usually why.

### Hosted providers

Admin → **AI Providers** → fill the form:

| Field | Example |
|---|---|
| Name | `My OpenAI` |
| Type | `openai` — also correct for OpenRouter, Groq, LM Studio, vLLM, llama.cpp |
| Model | `gpt-4o-mini` |
| Base URL | `https://api.openai.com/v1` |
| API key | your key |
| Priority | `1` (lower = tried first) |

Providers are tried in priority order; if one fails 3 times running it's marked unhealthy and the next takes over. Keys are masked in the UI and never returned in full — leave the field blank when editing to keep the stored key.

---

## Optional: Google Calendar

Admin → **Integrations** → Google Calendar. Read-only OAuth: paste a Client ID and Secret from Google Cloud Console using redirect URI `http://127.0.0.1:8010/api/google/callback`. Events sync into the same list the pet reads. **No password is ever stored.**

---

## Configuration files

| File | Holds |
|---|---|
| `config/config.json` | Core settings, active persona |
| `config/providers.json` | AI providers, priorities, models |
| `config/pet_config.json` | Colours, size, sound and voice settings |
| `storage/tasks.json` | Tasks (active *and* completed) |
| `storage/reminders.json` | Reminders and alarms |
| `storage/calendar_events.json` | Events, local and synced |
| `storage/characters_config.json` | Enabled list, active character, renames, rotate mode |
| `storage/world_config.json` | Location, time zone, units |
| `storage/care_config.json` | Health-nudge intervals |

`storage/` is gitignored — it's your data, not the app.

---

## Adding your own content

Drop a JSON file into `content_packs/` and the pet picks it up **without a restart**:

```json
{
  "cat_facts": [
    "🐱 A cat's purr sits between 25 and 150 Hz.",
    "🐱 Cats have 32 muscles in each ear."
  ],
  "my_own_category": [
    "Anything you like."
  ]
}
```

Categories merge with the built-in pools and de-duplicate. Existing names extend that pool; new names become new pools.

**Why lines don't repeat:** `random.choice` on a big list repeats far sooner than people expect — with 100 lines, a repeat inside 20 picks is more likely than not. Instead each category is shuffled into a queue and walked end to end, so every line is used once before any is reused, and the cursor survives restarts. Measured: 400 consecutive messages produced 384 unique lines, nothing appearing more than twice.

---

## Troubleshooting

| Symptom | Cause & fix |
|---|---|
| **Pet invisible, or a solid box** | Windows dropped the transparency key. The pet re-asserts it every 2 s; if it persists, restart. |
| **Character won't switch** | It has no sprite sheet — those show a greyed-out Switch button and a "No artwork" badge. |
| **"Address already in use"** | Another copy is running. Left-click the pet → Stop Pet, or kill the `python pet.py` process. |
| **No sound** | Check Mute in the pet menu *and* the sound toggle in admin — they're separate. |
| **"I can't see outside yet"** | No location set. Admin → Integrations → Time & Weather → search your city. |
| **AI replies never arrive** | Admin → AI Providers → **Test**. It reports the real reason: no key, key rejected, unreachable, or model not installed. |
| **Pet freezes briefly** | Shouldn't happen — every network call runs off the UI thread. If it does, check `storage/blankpet.log`. |

Logs: `storage/blankpet.log` (rotated, 5 MB × 3) and `debug.log` for render faults.

---

## Architecture

```
pet.py                  Tkinter window, animation loop, menus, all local state
main.py                 FastAPI server (~70 routes), started as a thread by pet.py
brain/llm.py            Provider chain with health checks and auto-failover
quick_answers.py        Instant keyword answers (time, weather, jokes, commands)
response_pool.py        Merged content pools + no-repeat rotation
sprite_renderer.py      Sprite sheet loading and frame extraction
pet_sprite_renderer.py  Canvas drawing
content_packs/*.json    Droppable content
admin/index.html        The entire admin panel, single file
```

**Design rules that matter** — learned the hard way, please keep them:

- The animation loop is sacred. Never mutate `pet.state` from a click handler.
- Never make a network call on the Tkinter thread. Use a worker plus `root.after()`.
- Per-row animation frame counts are fixed. Changing them makes sprites vanish.
- Don't clear the sprite cache on character change — that causes flicker.

---

## Licence

Personal project. Sprite sheets are CoPet-format assets; check their own licensing before redistributing.

---

*Built for people who need a small creature to remind them to drink water.* 🐾
