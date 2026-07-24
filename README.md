<div align="center">

# BLANKPET <sub>V3.0.0</sub>

**A desktop pet that actually looks after you.**

Walks your screen · Chases your tasks · Rings your alarms · Reads the weather · Sulks when ignored · Runs fully offline

[![Version](https://img.shields.io/badge/version-V3.0.0-6c63ff?style=for-the-badge)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![License](https://img.shields.io/badge/license-MIT%20OR%20Apache--2.0-green?style=for-the-badge)](LICENSE)
[![Stars](https://img.shields.io/github/stars/pavelblank/blankpet?style=for-the-badge&logo=github)](https://github.com/pavelblank/blankpet/stargazers)
[![Self-hosted](https://img.shields.io/badge/self--hosted-local--first-orange?style=for-the-badge)](#-quick-start)
[![No API Key](https://img.shields.io/badge/API%20key-not%20required-success?style=for-the-badge)](#-configure-ai-optional)
[![AI-Native](https://img.shields.io/badge/built--with-Claude%20Code-ff4d6d?style=for-the-badge)](#-built-with-ai)

[Features](#-why-blankpet) · [Do I need an API key?](#-do-i-need-an-api-key--no) · [Setup Guide](SETUP.md) · [Quick Start](#-quick-start) · [User Manual](#-user-manual) · [Changelog](CHANGELOG.md) · [Security](#-security)

</div>

---

> **All local. All offline-capable. Your tasks, your machine, no account.**

BLANKPET is a floating, animated companion that lives on your desktop. It walks around, reacts when you click it, and gets visibly upset if you ignore it — while quietly running a task manager, alarm clock, weather station and health-nudge system behind its cute face.

---

## 🔑 Do I need an API key? — No.

Short answer: **install it, run it, everything works.** You will never be asked for a key.

There is an **AI Providers** page in the admin panel, and that confuses people, so here is exactly what it is and is not for:

| | Works with **no key, no account, offline** | Needs a provider configured |
|---|---|---|
| **Tasks · reminders · events · alarms** | ✅ | — |
| **Follow-up prompts & history** | ✅ | — |
| **Health nudges** | ✅ | — |
| **Moods, animations, sounds, voice** | ✅ | — |
| **1,215 built-in responses** | ✅ | — |
| **Chat: time, date, weather, jokes, "how are you", adding tasks by voice or text** | ✅ | — |
| **Chat: open-ended questions** — *"why is the sky blue"*, *"what should I name my bike"* | replies with a friendly generic line | replies with a real answer |

So the **only** thing a provider adds is better answers to questions the built-in pools don't cover. Everything else — every feature this pet exists for — runs without one.

**You choose explicitly.** Admin → **AI Providers** → *Pet chat mode*:

| Mode | Behaviour |
|---|---|
| **⚡ Instant replies only** *(default)* | Everything answered from the pet's own 1,200+ lines. **Nothing ever leaves this machine.** Unmatched questions get a friendly generic reply. No provider is contacted for any message. |
| **🤖 Use AI for chat** | Unmatched questions go to a provider and get a real answer — seconds instead of milliseconds. |

BLANKPET ships in **Instant** mode, so a fresh install is fully offline until you deliberately turn AI on. If you switch it on without a healthy provider, the panel warns you rather than silently doing nothing.

**Three ways to handle it, all valid:**

1. **Leave it on Instant.** Chat still answers the useful stuff immediately. No setup at all.
2. **Install [Ollama](https://ollama.com)** and switch to AI mode — free, local, still no account and no key, and nothing leaves your machine. Recommended if you want real conversation.
3. **Add a hosted key** (OpenAI, Gemini, Claude, OpenRouter) for stronger answers, accepting that those messages go to that provider.

> ⚠️ **Privacy:** only option 3 sends anything off your machine, and only for questions the local pools didn't answer. The weather lookup is the sole other outbound call — coordinates only, no personal data, no key.

The keyword layer always runs **first** regardless of mode. Even with AI on, *"what time is it"* is answered locally in a few milliseconds and never costs a request.

Measured on this machine: `"what time is it"` → **3 ms** local in both modes; `"why is the sky blue"` → **31 ms** generic reply in Instant mode, **8.6 s** real answer via local Ollama in AI mode.

---

Nothing is uploaded anywhere. There is no account and no telemetry.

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

## ✨ Why BLANKPET?

- 📝 **Tasks that chase you back** — the pet nudges 15 minutes before a deadline, then asks **Done / Not yet**. "Not yet" goes quiet for an hour and asks again, and keeps returning on later days until the task is genuinely finished. Ignoring the prompt counts as "Not yet" after 30 seconds, so it never wedges your screen.
- 🗂 **History kept forever** — finishing something never deletes it. Completed tasks, dismissed reminders and past events archive into an admin-only history list; a Delete there is the only real purge.
- ⏱ **Alarms with attitude** — countdown timers in hours/minutes. Hit "+10 min" repeatedly and the pet escalates: *"Third time! Your '10 more minutes' is a lie."* Alarms are prioritised above everything else and ring even in do-not-disturb.
- 🌤 **Live weather & clock** — free Open-Meteo, **no account, no key**. City search, time zone and °C/°F in the admin panel. Refreshes every 10 minutes; a reading older than 30 minutes is never presented as current, and never volunteered unprompted.
- 😢 **A pet with real feelings** — ignore it for 30 minutes and it gets sad; an hour, angry; two hours, it cries — with matching sprite pose and sound, re-expressing every 10 minutes until you notice. Any click, chat or care action resets it instantly.
- 💧 **Health nudges that don't give up** — water, stretch, break and sleep reminders on your own intervals. **"Later" is a snooze, never a dismissal**, and the commentary escalates the more you skip: *"I'm a PET. Nagging is my whole job!"*
- 😴 **Do not disturb** — "Make Sleep" parks the pet, silences all chatter and prompts, and shows the occasional `💤 zzz…`. Only alarms you set yourself get through. Nothing is lost; held items surface when you wake it.
- 🎭 **24 animated characters** — CoPet-format pixel sprites with 9 animation rows each (idle · walk · jump · dance · play · sleep · eat · sad · work). Auto-rotate every few minutes, or pin one and keep it. Rename any of them from the admin panel and the pet picks it up within 3 seconds.
- 💬 **1,215 responses across 44 categories** — cat facts, science, space, world records, AI history, sport, tech, jokes, wisdom and seven mood pools, served through a **no-repeat rotation** that survives restarts. Measured: 400 consecutive messages produced 384 unique lines.
- 🧩 **Droppable content packs** — add a JSON file to `content_packs/` and the pet's vocabulary grows with no restart and no code change.
- 🤖 **Hybrid AI chat** — keyword answers stay instant (~20 ms) and free; only questions nothing matches are sent to an AI provider. Falls back to a canned reply on timeout, so the pet always says something.
- 🔀 **Multi-provider failover** — OpenAI · Anthropic · Google Gemini · OpenRouter · Ollama, tried in priority order with health checks. Add, edit, delete and **live-test** providers from the admin panel.
- 🔊 **Sound & voice** — 11 sound effects on a dedicated mixer channel, optional text-to-speech, and free voice input from your mic (Google Web Speech, no key).
- 🗓 **Google Calendar (optional)** — read-only OAuth sync into the same event list the pet reads. No password is ever stored.
- 🩺 **Built for 24/7** — rotating logs capped at 5 MB × 3, rate-limited render diagnostics, every network call off the UI thread, and a single-instance lock.
- 🤖 **100% AI-built** — designed and developed entirely with [Claude Code](https://claude.com/claude-code); no manual coding.

---

## 📋 Prerequisites

| Requirement | Minimum |
|---|---|
| **Python** | 3.11+ (tested on 3.11.9) |
| **OS** | Windows 10/11 (transparency + always-on-top); core API runs anywhere |
| **Disk space** | ~2 GB for dependencies (ChromaDB + sentence-transformers dominate) |
| **RAM** | ~400 MB resident |
| **Ollama** (optional) | [ollama.com](https://ollama.com) — `ollama pull llama3.2:3b` |
| **Microphone** (optional) | Only for voice input |

---

## 🚀 Quick Start

**For detailed walkthroughs, auto-start setup and troubleshooting, see the full [Setup Guide](SETUP.md).**

### Install (one time)

| Step | What to do |
|---|---|
| **1. Get Python 3.11+** | Download from [python.org](https://www.python.org/downloads/). ⚠️ **Windows:** tick "Add Python to PATH" in the installer. |
| **2. Get BLANKPET** | Download ZIP from the green `<> Code` button above, OR run `git clone https://github.com/pavelblank/blankpet.git` |
| **3. Create the environment** | `python -m venv venv` then `venv\Scripts\activate` |
| **4. Install dependencies** | `pip install -r requirements.txt` |

### Run (every time)

| Platform | How to start |
|---|---|
| **🪟 Windows** | Double-click `start.bat` — the pet appears and the admin panel opens automatically |
| **⌨️ Any platform** | `venv\Scripts\python.exe pet.py` |

The admin panel is at **<http://127.0.0.1:8010/admin>**.

> 💡 On first run the pet creates `storage/` for your tasks, settings and history. **Nothing leaves your machine.** Only one copy runs at a time — starting a second instance shuts the first down cleanly.

**To stop:** left-click the pet → **Stop Pet**.

### Configure AI (optional — skip this and everything still works)

Chat already answers time, date, weather, jokes, greetings and task commands with **no key and no network**. A provider is only for open-ended questions the built-in pools don't cover — see [Do I need an API key?](#-do-i-need-an-api-key--no).

| Engine | Free? | Get it from |
|---|---|---|
| **Ollama** (local) | ✅ fully | [ollama.com](https://ollama.com) |
| **Google Gemini** | ✅ tier | [aistudio.google.com](https://aistudio.google.com/app/apikey) |
| **OpenRouter** (free models) | ✅ tier | [openrouter.ai](https://openrouter.ai) |
| **OpenAI** | 💳 | [platform.openai.com](https://platform.openai.com) |
| **Anthropic Claude** | 💳 | [console.anthropic.com](https://console.anthropic.com) |

Admin → **AI Providers** → fill the form → hit **Test**. Keys are masked in the UI and never returned in full by the API.

---

## 🔥 Features in Detail

<details>
<summary><b>📝 Task Follow-Up Lifecycle</b></summary>

Every task carries a due date — leave it blank and it defaults to 23:59 today, because a task with no deadline can never be followed up on.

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

**Reminders and events** get two alerts each — 15 minutes before, then on time. The second carries the buttons. Events archive themselves once their end time passes; there is nothing to tick off.

Nothing is ever deleted implicitly. Records stay in the same file with a done flag plus a timestamp, and the pet simply stops showing them.

</details>

<details>
<summary><b>⏱ Alarms</b></summary>

Three inputs — **hours**, **minutes**, optional label — on both the pet and the admin panel, so there is nothing to mistype.

When it fires: **✅ Stop** or **⏳ +10 min**. The snooze counter drives the wording:

| Snoozes | The pet says |
|---|---|
| 0 | ⏰ TIME'S UP! 25m gone. |
| 1 | ⏰ Time's up AGAIN! That's 25m + 10. |
| 2 | 😤 Third time! Your "10 more minutes" is a lie. |
| 3–4 | 🙄 Round 5. I'm keeping count, you know. |
| 5+ | 😹 6 snoozes. At this point it's a lifestyle. |

Alarms sort ahead of every other due item, so a permanently-overdue task can never starve them, and they ring even in do-not-disturb mode.

</details>

<details>
<summary><b>😢 The Attention Ladder</b></summary>

The pet tracks mood, energy, hunger and affection, all decaying over time. On top of that sits the attention ladder:

| Ignored for | Stage | Sound | Example |
|---|---|---|---|
| **30 min** | Sad | `sigh` | *"Half an hour and not one click. I noticed."* |
| **1 hour** | Angry | `oof` | *"An HOUR. A full hour! Not one click!"* |
| **2 hours** | Crying | `sigh` | *"TWO HOURS. I thought you'd forgotten me."* |

It re-expresses every 10 minutes at its current stage rather than sulking once and going quiet — the point is seeking attention. **Any** click, chat message or care action resets it to contented.

Thresholds live in `NEGLECT_STAGES` at the top of `pet.py` as `(seconds, pool, sound)` tuples — retune freely.

</details>

<details>
<summary><b>💬 No-Repeat Response Engine</b></summary>

`random.choice` on a big list repeats far sooner than people expect — with 100 lines, a repeat within 20 picks is more likely than not. Pool size alone does not fix repetition.

Instead every category is shuffled into a queue and walked end to end, so each line is used exactly once before any is reused. The cursor is persisted to `storage/response_rotation.json`, so a restart doesn't send the pet back to the same handful of favourites.

**Measured:** 400 consecutive autonomous messages → 384 unique, nothing appearing more than twice.

| Pool group | Categories |
|---|---|
| **Knowledge** | cat_facts · science_facts · space_facts · world_records · ai_facts · sports_facts · tech · history_facts |
| **Personality** | mood_happy · mood_sad · mood_excited · mood_sleepy · mood_love · mood_lonely · mood_hungry · playful · affection · wisdom · jokes · greetings · questions |
| **Neglect** | neglect_sad · neglect_angry · neglect_cry |
| **Care & system** | cuddle · tickle · treat · nap · party · sing · hug · tips · reminders · task_responses · error_recovery · … |

</details>

<details>
<summary><b>🧩 Content Packs</b></summary>

Drop a JSON file into `content_packs/` — picked up **without a restart**:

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

Existing category names extend that pool; new names create new pools. Duplicates are removed on merge, and a malformed pack is skipped rather than silencing the pet.

</details>

<details>
<summary><b>🤖 Hybrid AI Chat</b></summary>

`/api/smart-answer` answers from the keyword pools when they cover the question — time, weather, jokes, task commands, greetings — typically in under 30 ms with no network call at all.

Only when nothing matches (the pools report their generic fallback) does it call the AI chain. On timeout (20 s) or failure it returns the canned line instead, so the pet is never silent. A silent `🤔 …` bubble appears after 900 ms so a slow local model doesn't look like a freeze.

**Provider chain:** tried in priority order, health-checked every 60 s, marked unhealthy after 3 consecutive failures, with a direct-Ollama last resort.

</details>

<details>
<summary><b>🎭 Characters & Sprites</b></summary>

20 sprite sheets in CoPet format — 192×208 cells on an 8×9 grid, 9 animation rows: `idle · walk · jump · dance · play · sleep · eat · sad · work`.

**Two modes**, chosen in Admin → Characters:
- **Change automatically** (default) — a different enabled character every 3–6 minutes
- **Keep one character** — stays on whichever is active; change it from a card's Switch button or the pet's own Persona menu

Characters without a sprite sheet are shown with a "No artwork" badge and a disabled Switch button — the pet cannot wear what it has no art for, and says so rather than silently ignoring you.

</details>

<details>
<summary><b>💧 Health Nudges</b></summary>

| Nudge | Default interval |
|---|---|
| 💧 Water | 5 minutes |
| 🪑 Stretch | 20 minutes |
| ☕ Break | 2 hours |
| 😴 Sleep | 10 hours |

All configurable in Admin → Integrations. Each offers **✅ Yes, I did!** or **⏳ Later** — and Later is a 5-minute snooze, never a dismissal. Ignoring the prompt counts as Later too. Consecutive skips escalate the tone from *"Fine, fine — I'll ask again in a bit!"* to *"😹 7 skips. Should I just move in permanently?"*

</details>

---

## 📖 User Manual

**Left-click** the pet for the menu. **Drag** to reposition. It wanders on its own and always stays clear of the taskbar.

| Menu | Contents |
|---|---|
| **Chat with me…** | Small input box; the answer appears in the speech bubble |
| **Greet!** | Say hello |
| **Tasks & Reminders** | Add Task · Set Reminder · Add Event · Set Alarm · Show lists |
| **Care** | Make Sleep · Cuddle · Tickle · Treat · Nap · Party · Sing · Hug |
| **Persona** | Switch character (only enabled ones that have artwork) |
| **Mute / Unmute** | Silences sound effects and voice |
| **Open Admin** | Opens the panel in your browser |
| **Stop Pet** | Quits |

**Things you can say in chat:** *"what time is it"* · *"what's the weather"* · *"is it raining"* · *"tell me a joke"* · *"how are you"* · *"what can you do"* · *"add task buy milk"* · *"remind me to call mum"*

---

## 🖥 Admin Panel

**<http://127.0.0.1:8010/admin>**

| Tab | What you can do |
|---|---|
| **Dashboard** | Live status, uptime, provider health, memory stats |
| **AI Providers** | **Pet chat mode** (instant-only vs use AI), plus add / edit / delete providers, enable-disable, and **Test** each with a real live call |
| **Tasks & Reminders** | Full CRUD for tasks, reminders, events and alarms, plus the read-only **History** section |
| **Characters** | Enable/disable, rename, delete, switch — and choose auto-rotate or keep-one |
| **Memory** | What the pet has recorded about your habits |
| **Integrations** | Time & weather, Google Calendar, pet voice, sound effects, health-nudge intervals |

Renames, character switches and mode changes reach the running pet within 3 seconds — no restart.

---

## 🔒 Security

BLANKPET is designed for **single-user, local-first** operation.

- 🌐 **Localhost-only binding** — the API listens on `127.0.0.1:8010` and is never exposed to the network
- 🚫 **Zero telemetry** — no analytics, no phone-home. The only outbound calls are the weather API, optional Google Calendar, and any AI provider you configure yourself
- 🔑 **API keys masked** — never returned in full by the API; saving the provider form with a blank key keeps the stored one rather than overwriting it with a mask
- 🗝 **No passwords stored** — Google Calendar uses read-only OAuth; only a refresh token is kept
- 📁 **Your data stays yours** — `storage/` (tasks, history, memory, settings, OAuth tokens) is gitignored and never published
- 🧹 **Credential hygiene** — `.env`, `*.pem`, `*.key`, `credentials.json`, `token.json` and local deployment scripts are gitignored by default
- 📜 **Rotating logs** — `storage/blankpet.log` capped at 5 MB × 3; render diagnostics rate-limited to one line per minute with a 512 KB ceiling, so a persistent fault cannot fill your disk overnight
- 🧊 **Single-instance lock** — a second launch shuts the first down cleanly instead of orphaning a server on the port

See [SECURITY.md](SECURITY.md) for the threat model and how to report an issue.

---

## 🧪 Testing

A 31-check functional audit covers every admin section and API surface:

```bash
venv\Scripts\python.exe audit.py
```

**31/31 pass** — task lifecycle (create → complete → history → purge → reopen), reminder and event lifecycles, alarm creation and validation, character list / switch / mode toggle, weather freshness and city search, chat latency and AI fall-through, provider CRUD and validation, live provider probes, and every config endpoint.

---

## 📍 Where to Update

| You're changing… | Edit this | Notes |
|---|---|---|
| **Pet behaviour, menus, animation** | `pet.py` | Single file — window, animation loop, menus, all local state |
| **API routes, weather, providers** | `main.py` | ~70 FastAPI routes |
| **AI provider chain** | `brain/llm.py` | Priority, health checks, failover, per-type dispatch |
| **Instant chat answers** | `quick_answers.py` | `SMART_ANSWERS` list, checked before any pool lookup |
| **What the pet says** | `content_packs/*.json` | No code change; hot-reloaded |
| **Rotation / merge logic** | `response_pool.py` | The no-repeat engine |
| **Attention thresholds** | `pet.py` → `NEGLECT_STAGES` | `(seconds, pool, sound)` tuples |
| **Health-nudge intervals** | Admin → Integrations | Or `storage/care_config.json` |
| **Sprite drawing** | `pet_sprite_renderer.py` · `sprite_renderer.py` | Sheet loading and frame extraction |
| **Admin UI** | `admin/index.html` | Entire panel, single file |
| **Version bump** | `README.md` badge + `CHANGELOG.md` | Both must move together |

### ⚠️ Design rules that must not be broken

These were each learned by shipping the bug first:

1. **Never mutate `pet.state` from a click handler.** Any state change during animation causes visible frame drops. Queue a request the animation loop consumes instead.
2. **Never make a network call on the Tkinter thread.** Use a worker thread plus `root.after()`. A blocking call here freezes the pet mid-animation and leaves an empty transparent window on screen.
3. **Per-row animation frame counts are fixed** (`ANIMATION_FRAME_COUNTS`). Changing them makes sprites vanish on blank frames.
4. **Do not clear the sprite cache on character change.** That causes flicker.

---

## 📡 API Reference

| Endpoint | Method | Purpose |
|---|---|---|
| `/health` | GET | Liveness probe |
| `/api/status` | GET | Personas, provider health, memory stats, uptime |
| `/api/tasks` | GET · POST | Active tasks, reminders and events / create a task |
| `/api/tasks/{id}/complete` · `/reopen` | POST | Archive to history / pull back out |
| `/api/history` | GET | Everything finished or past, newest first |
| `/api/reminders` · `/api/events` | POST · DELETE | Create / purge |
| `/api/reminders/{id}/dismiss` · `/api/events/{id}/dismiss` | POST | Mark handled |
| `/api/alarms` | POST | Create a countdown timer |
| `/api/smart-answer?q=` | GET | Hybrid reply — canned first, AI when unmatched |
| `/api/weather` | GET | Cached reading, auto-refreshed |
| `/api/world-config` | GET · PUT | Location, time zone, units, provider |
| `/api/world/geocode?q=` | GET | Free city search |
| `/api/characters/enabled` · `/list` | GET | Enabled set, active, rotate mode, custom names |
| `/api/characters/{key}/switch` · `/toggle` · `/rename` | POST · PUT | Character management |
| `/api/characters/auto-cycle` | POST | Rotate vs pin one character |
| `/admin/providers` | GET · POST | List / add an AI provider |
| `/admin/providers/{id}` | PUT · DELETE | Edit / remove |
| `/admin/providers/{id}/probe` | GET | **Live** reachability + model check |

---

## 🏗 Architecture

```
pet.py                  Tkinter window, animation loop, menus, all local state
main.py                 FastAPI server (~70 routes), started as a thread by pet.py
brain/llm.py            Provider chain with health checks and auto-failover
quick_answers.py        Instant keyword answers (time, weather, jokes, commands)
response_pool.py        Merged content pools + no-repeat rotation
sprite_renderer.py      Sprite sheet loading and frame extraction
pet_sprite_renderer.py  Canvas drawing
voice_presets.py        Sound-name → file mapping, TTS voice presets
content_packs/*.json    Droppable content
admin/index.html        The entire admin panel, single file
storage/                Your data — gitignored
```

---

## 🤖 Built With AI

BLANKPET was developed **entirely** using **[Claude Code](https://claude.com/claude-code)** — no manual coding. Every component, from the Tkinter animation loop to the FastAPI backend and the single-file admin panel, was built through AI-assisted development.

The bug fixes in [CHANGELOG.md](CHANGELOG.md) are worth reading as a record of what that process actually looks like: each one is a root cause found by instrumenting a running program, not a guess.

---

## 📜 License

Dual-licensed under your choice of:

- [MIT License](LICENSE) — permissive, simple
- [Apache License 2.0](LICENSE-APACHE) — explicit patent grant

**Note:** sprite sheets in `assets/pets/` are third-party CoPet-format assets and are **not** covered by these licenses. Check their original licensing before redistributing.

---

## 🌟 Star History

If BLANKPET keeps you hydrated and on schedule, consider giving it a ⭐ on GitHub — it helps others discover the project.

<div align="center">

**[⬆ Back to Top](#blankpet-subv300sub)**

</div>
