# Changelog

All notable changes to BLANKPET are documented here.

---

## V3.0.0 — 2026-07-25

The release that turned a cute animation into something that actually manages your day. Twelve features and eleven root-cause bug fixes.

### ✨ Added

**Pet chat mode (explicit AI opt-in)**
- New **⚡ Instant replies only** (default) vs **🤖 Use AI for chat** switch in Admin → AI Providers.
- Previously the pet used AI whenever any provider happened to be healthy, so you could not tell which mode you were in and an unmatched question could suddenly take several seconds.
- Instant mode guarantees no provider is contacted for any message. `GET /api/chat-config` also reports healthy providers, so the panel warns when AI is on but nothing can serve it.
- New `GET`/`PUT /api/chat-config`; stored in `storage/chat_config.json`.

**Task follow-up lifecycle**
- 15-minute heads-up before a task is due, then a **Done / Not yet** prompt.
- "Not yet" snoozes for an hour, then asks again — and keeps returning on later days until the task is finished.
- Ignoring the prompt for 30 seconds counts as "Not yet", so it can never wedge the screen.
- Every task carries a due date; blank defaults to 23:59 today.

**History that is kept forever**
- Completing or dismissing an item no longer deletes it — the record keeps its place with a done flag and a timestamp.
- New `GET /api/history`; admin gains a read-only History section where Delete is the only real purge.
- `POST /api/tasks/{id}/reopen` pulls an item back out of history.

**Alarms**
- Countdown timers with separate hour/minute inputs on both the pet and the admin panel.
- `+10 min` snooze with escalating commentary driven by a snooze counter.
- Alarms sort ahead of every other due item and ring even in do-not-disturb.

**Time & weather**
- Open-Meteo integration — free, no account, no API key.
- City search (`/api/world/geocode`), IANA time zone, °C/°F, and an optional custom endpoint + key for other providers.
- Refreshes every 10 minutes; the worker wakes every 60 s so a failed fetch retries within a minute rather than leaving a stale reading for ten.
- A reading older than 30 minutes is flagged stale, never spoken as current, and never volunteered unprompted.
- Hourly chime in the configured zone, plus occasional weather asides (~8% of chatter).

**The attention ladder**
- Sad at 30 minutes without interaction, angry at 1 hour, crying at 2 hours — each with its own message pool, sprite pose and sound.
- Re-expresses every 10 minutes at the current stage instead of sulking once and going silent.
- Any click, chat message or care action resets it, hooked into `PetState.boost()` so every interaction path counts.

**Do-not-disturb sleep mode**
- Care → Make Sleep parks the pet, stops it wandering, silences chatter and prompts, and shows the occasional `zzz`.
- Only user-set alarms get through. Held items surface on wake.

**Care animations**
- Each care action now drives a real animation via a request the animation loop consumes — never mutating animation state inside a click handler.
- Previously-unused sprite rows (`eat`, `sad`, `work`, `play`) are now reachable.

**Content system**
- New `response_pool.py`: merges `responses.json` with everything in `content_packs/`, and serves lines through a **no-repeat rotation** whose cursor survives restarts.
- Two new packs — knowledge (cat, science, space, world records, AI, sport, tech, history) and personality (moods, playful, affection, wisdom, jokes, greetings, questions, neglect).
- **1,215 lines across 44 categories.** Measured: 400 consecutive messages → 384 unique.
- The pet's hardcoded four-line mood lists were replaced with 20–30 line pools.

**Hybrid AI chat**
- `GET /api/smart-answer` — keyword pools first (~20 ms, no network), AI only when nothing matches.
- 20-second timeout with a canned fallback, so the pet is never silent.
- Silent "🤔 …" bubble after 900 ms so a slow local model doesn't look like a freeze.

**Provider management**
- `POST/PUT/DELETE /admin/providers` with validation (name, type, model, base URL, key-required-per-type).
- `GET /admin/providers/{id}/probe` — a **live** call, distinct from the cached health flag. Reports the real reason on failure: no key, key rejected, unreachable, or model not installed.
- Editing with a blank key keeps the stored secret instead of overwriting it with the UI's mask.

**Character mode**
- Choose **auto-rotate** (every 3–6 minutes) or **keep one character**.
- Stored on `/api/characters/enabled`, which the pet already polls every 3 seconds — so the setting applies with no restart.
- Custom names from admin now reach the pet's menus and messages.

### 🐛 Fixed

1. **The "invisible box"** — the sprite and its window were both moved by the *full* velocity, so the sprite rode the window's inner edge while the box travelled, and at the bottom of the screen its feet went behind the taskbar. The sprite now takes a 25% share and is pulled back to centre every frame, with a 40 px taskbar margin.
2. **Freeze after switching character a few times** — the switch made a blocking network call with a 10-second timeout directly on the Tkinter thread, inside the code path commented "instant actions, no threading needed". Every switch stalled the animation loop; several in a row left an empty transparent window on screen. Now off-thread.
3. **Two voices talking over each other** — `speak_message()` claimed its guard *inside* the worker thread (a race), and released it when playback *started* rather than finished, because `Sound.play()` returns immediately. The slot is now claimed synchronously and held until the channel goes idle.
4. **Sound effects stacking** — effects grabbed any free mixer channel, so three could sound at once. They now share one reserved channel; a new effect replaces the previous.
5. **Switch reported success but the sprite never changed** — the renderer recorded `last_character` even when `set_character()` failed, so it never retried. Nine characters have no sprite sheet; they are now filtered from the menu, the auto-cycle and the switch handler, with an honest message instead of a false success.
6. **Need messages were silently swallowed** — `pet.needs_message` was assigned but never displayed, because the display lived only in an inner `else`. Every "I'm hungry" / "pet me" message had been discarded since the feature was written.
7. **Local AI could never work** — the Ollama client honours `OLLAMA_HOST`, which is commonly set to `0.0.0.0` so the *server* listens on all interfaces; the *client* then tried to connect to `0.0.0.0`, which is not routable. The configured `base_url` is now passed explicitly. Separately, the configured model name matched nothing installed, and the hardcoded fallback list had drifted too.
8. **Admin buttons that did nothing** — every list re-rendered on a 4-second timer, destroying the button under the cursor mid-click. Lists now only touch the DOM when the content actually changed.
9. **Active character drift** — the auto-cycle changed the character locally without telling the server, so the two disagreed and a poll could yank the pet back. It now syncs.
10. **Skip meant "never ask again"** — health nudges treated Skip as a dismissal for a full interval. It is now a 5-minute snooze with escalating commentary, and ignoring the prompt counts as a snooze too.
11. **A `@dataclass` decorator landed on a helper function** inserted above its class, breaking the entire `brain` import. Caught in the startup log.

### 🩺 Hardening for 24/7 operation

- `RotatingFileHandler` at 5 MB × 3 — the log had no ceiling and grew ~1.5 MB/day.
- The per-frame `[FRAME]` trace moved from INFO to DEBUG; it was ~90% of all log volume.
- `debug.log` writes from inside the 4 fps animation loop are rate-limited to one per minute with a 512 KB cap — a persistent sprite fault could previously have written gigabytes overnight.
- Screen dimensions are now read live in the movement clamp rather than captured once at startup, so a resolution or DPI change can't fence the pet into a stale region.

### 📦 Dependencies

- Added `tzdata` — Windows ships no system time-zone database, so `ZoneInfo("Australia/Melbourne")` raised without it.

---

## V2.1.0 — 2026-07-24

- Sound system (pygame mixer, 11 effects) and a mute toggle.
- Voice output (TTS) and free voice input (Google Web Speech, no key).
- Task / reminder / event CRUD API with local JSON storage.
- Two-way admin sync moved to a background thread — fixed a periodic 3-second UI freeze.
- Character enable / disable / rename / delete.
- Google Calendar read-only OAuth integration.
- Admin panel rewrite; voice, care and memory config APIs.

## V2.0.0

- Multi-provider LLM routing with automatic failover.
- Triple memory: short-term buffer, SQLite long-term, ChromaDB semantic.
- Sprite-based rendering from CoPet sheets; multi-character support.
- FastAPI admin dashboard.
