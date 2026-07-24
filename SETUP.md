# Setup Guide

Everything needed to get BLANKPET running, plus auto-start, optional AI, and troubleshooting.

For the feature tour, see the [README](README.md).

---

## 1. Install Python

Download **Python 3.11 or newer** from [python.org/downloads](https://www.python.org/downloads/).

> ⚠️ **Windows:** tick **"Add Python to PATH"** on the first installer screen. Almost every "python is not recognised" problem comes from missing this.

Verify:

```bash
python --version
```

---

## 2. Get BLANKPET

Either download the ZIP from the green `<> Code` button on GitHub, or:

```bash
git clone https://github.com/pavelblank/blankpet.git
cd blankpet
```

---

## 3. Create the environment

```bash
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux
```

Your prompt should now start with `(venv)`.

---

## 4. Install dependencies

```bash
pip install -r requirements.txt
```

This pulls roughly 2 GB — ChromaDB and sentence-transformers are the bulk of it. Give it a few minutes.

### If `pyaudio` fails to build

Common on Windows, where it needs a compiler. Either:

```bash
pip install pipwin && pipwin install pyaudio
```

…or simply delete the `pyaudio` line from `requirements.txt` and reinstall. **Voice input** stops working; every other feature is unaffected.

### If `pywebview` / `proxy_tools` fails to build

Not used by the pet itself. Remove the `pywebview` line and continue.

---

## 5. First run

```bash
start.bat
```

or:

```bash
venv\Scripts\python.exe pet.py
```

Three things happen:

1. 20 sprite sheets load, and a character appears bottom-right.
2. The API server starts on `127.0.0.1:8010`.
3. Your browser opens the admin panel.

**To stop:** left-click the pet → **Stop Pet**.

> Only one copy runs at a time. Starting a second instance shuts the first down cleanly.

---

## 6. Set your location (recommended)

Without this the pet can tell the time but not the weather.

**Admin → Integrations → Time & Weather** → type your city → **Search** → **Use**.

That fills in latitude, longitude and time zone in one click. Pick °C or °F and save. The pet refreshes the reading every 10 minutes.

---

## 7. Configure AI (optional — skip this and everything still works)

Chat works out of the box from local keyword pools — time, weather, jokes, task commands, greetings. Adding a provider only affects questions those pools don't cover.

### Pick a chat mode first

**Admin → AI Providers → Pet chat mode:**

| Mode | Behaviour |
|---|---|
| **⚡ Instant replies only** *(default)* | Everything answered locally. No provider is contacted for any message — fully offline. |
| **🤖 Use AI for chat** | Unmatched questions go to your provider chain and get a real answer. |

BLANKPET ships in **Instant** mode. The rest of this step only matters if you want to switch to AI mode. If you turn AI on without a working provider the panel warns you, and chat quietly keeps using the local replies — it never breaks.

### Local and free — Ollama

```bash
# install from https://ollama.com, then:
ollama pull llama3.2:3b
```

**Admin → AI Providers** → the Ollama entry already exists. Set **Model** to exactly what `ollama list` prints, then hit **Test**.

> ⚠️ **If `OLLAMA_HOST=0.0.0.0` is set in your environment**, note that this is a *server bind* address — clients cannot connect to it. BLANKPET works around this by using the provider's Base URL explicitly, but other Ollama tools on the same machine will fail with "Failed to connect to Ollama" until you unset it.

### Hosted providers

**Admin → AI Providers** → fill the form:

| Field | Example | Notes |
|---|---|---|
| **Name** | `My OpenAI` | Display only |
| **Type** | `openai` | Also correct for OpenRouter, Groq, LM Studio, vLLM, llama.cpp |
| **Model** | `gpt-4o-mini` | Exact model id |
| **Base URL** | `https://api.openai.com/v1` | Prefilled per type |
| **API key** | your key | Masked after saving |
| **Priority** | `1` | Lower = tried first |

Hit **Test** — it makes a real call and tells you exactly what's wrong if it fails (no key, key rejected, unreachable, model not installed).

Providers are tried in priority order. One that fails 3 times in a row is marked unhealthy and the next takes over automatically.

---

## 8. Google Calendar (optional)

Read-only sync of your events into the list the pet reads.

1. In [Google Cloud Console](https://console.cloud.google.com), create OAuth credentials (Desktop or Web).
2. Add redirect URI: `http://127.0.0.1:8010/api/google/callback`
3. **Admin → Integrations → Google Calendar** → paste Client ID and Secret → **Save Credentials** → **Connect**.

No password is stored — only a refresh token.

---

## 9. Auto-start with Windows

Press `Win + R`, type `shell:startup`, press Enter. Create a shortcut in that folder pointing at:

```
C:\path\to\blankpet\start.bat
```

The pet then appears at every login.

To start it silently (no console window), point the shortcut at:

```
C:\path\to\blankpet\venv\Scripts\pythonw.exe  pet.py
```

…with **Start in** set to the project folder.

---

## 10. Tune it

| What | Where |
|---|---|
| Health-nudge intervals (water, stretch, break, sleep) | Admin → Integrations |
| Character rotation vs pinning one | Admin → Characters |
| Rename or disable characters | Admin → Characters |
| Voice on/off and voice preset | Admin → Integrations → Pet Voice |
| Attention-ladder thresholds (30 min / 1 h / 2 h) | `NEGLECT_STAGES` at the top of `pet.py` |
| What the pet says | Drop a JSON file into `content_packs/` |

---

## Troubleshooting

| Symptom | Cause & fix |
|---|---|
| **`python` is not recognised** | Python isn't on PATH. Reinstall and tick "Add Python to PATH". |
| **Pet is invisible, or a solid dark box** | Windows dropped the transparency key. The pet re-asserts it every 2 s; if it persists, restart. |
| **Nothing appears at all** | Check `storage/blankpet.log`. If sprite loading failed, confirm `assets/pets/` came through the download intact. |
| **"Address already in use"** | A copy is already running. Left-click the pet → Stop Pet, or end the `python pet.py` process. |
| **A character won't switch** | It has no sprite sheet — those show a "No artwork" badge and a disabled Switch button. |
| **No sound** | Two separate switches: Mute in the pet menu, and the sound toggle in admin. Check both. |
| **"I can't see outside yet"** | No location set — see [step 6](#6-set-your-location-recommended). |
| **Weather says "last reading I have"** | The refresh is failing. It retries every minute; check your connection, then Admin → Integrations → Save & Test. |
| **AI replies never arrive** | Admin → AI Providers → **Test**. It reports the real reason rather than failing silently. |
| **Pet freezes briefly** | Shouldn't happen — every network call runs off the UI thread. If it does, check `storage/blankpet.log` and open an issue. |

**Logs:** `storage/blankpet.log` (rotating, 5 MB × 3) and `debug.log` for render faults.

---

## Verifying an install

```bash
venv\Scripts\python.exe audit.py
```

Runs 31 functional checks across tasks, reminders, events, alarms, characters, weather, chat, providers and config. Expect **31/31**.
