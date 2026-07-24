"""
BLANKPET — Advanced Floating Desktop Pet
==========================================
Click pet: opens menu. Right-click: full menu.
Change persona, chat, add tasks/reminders/events, open admin, stop pet.
14 unique character looks — each a completely different animal!
"""
import sys, os, re, threading, time, json, math, random, urllib.request, webbrowser
from pathlib import Path
from urllib.parse import quote
from PIL import Image, ImageDraw, ImageTk

# Local copy of the same keyword matcher the server exposes at
# /api/quick-answer — used as the fallback when the server isn't reachable, so
# chat still answers instantly if the backend died.
try:
    import quick_answers
except Exception as e:
    quick_answers = None
    print(f"[INFO] Quick answers not available: {e}")

# Shared audio config (voice presets + the sound-effect file map). Imported on
# its own rather than alongside gTTS below: sound effects are plain mp3 files
# and must keep working even when the TTS stack is missing.
try:
    import voice_presets
except Exception as e:
    voice_presets = None
    print(f"[INFO] Voice presets not available: {e}")

# ─── Sprite Rendering (CoPet pixel-art spritesheets) ───
try:
    from pet_sprite_renderer import render_pet_sprite, get_pet_sprite_handler
    HAS_SPRITES = True
except Exception as e:
    HAS_SPRITES = False
    print(f"[INFO] Sprite rendering not available: {e}")

# Character name → sprite folder mapping for assets/pets/{folder}/
CHAR_TO_SPRITE = {
    "buddy": "dog", "coco": "dog", "cooper": "dog", "pepper": "dog",
    "panda": "panda", "teddy": "panda",
    "tiger": "tiger", "phoebe": "tiger",
    "monkey": "monkey",
    "ducky": "duck", "pony": "horse",
    "goaty": "goat",
    "oxi": "ox", "ratty": "rat",
    "rooster": "rooster", "mecha": "copet-mecha",
    "neo": "copet-neo", "nia": "copet-nia",
    "djfuzz": "dj-fuzz", "goku": "goku",
    "nova": "rabbit", "ember": "dragon",
    "blanky": "orange-cat", "luna": "orange-cat",
}

# Maps pet.activity's physics-driven "-ing" vocabulary to the 9 sprite-sheet rows
# (idle/walk/jump/dance/play/sleep/eat/sad/work). Previously this translation didn't
# exist, so every activity except idle silently rendered as the idle row.
ACTIVITY_TO_SPRITE_ROW = {
    "idle": "idle",
    "sleeping": "sleep",
    "yawn": "idle",
    "dancing": "dance",
    "jumping": "jump",
    "walking": "walk",
    "spinning": "dance",
    "waving": "play",
    "stretching": "idle",
    "looking": "idle",
    # Care reactions and sulking. These use sprite rows the pet never touched
    # before — the sheets have had eat/sad/work sitting unused all along.
    "eating": "eat",
    "sulking": "sad",
    "working": "work",
    "playing": "play",
}

# ─── Response System ───
try:
    from response_selector import get_response_selector
    HAS_RESPONSES = True
except Exception as e:
    HAS_RESPONSES = False
    print(f"[WARNING] Response selector not available: {e}")

PORT = 8010
URL = f"http://127.0.0.1:{PORT}"

# ─── Sound Effects ───
try:
    import winsound
    _HAS_SOUND = True
except ImportError:
    _HAS_SOUND = False

def _load_sound_config():
    try:
        cfg_path = Path(__file__).parent / "config" / "pet_config.json"
        if cfg_path.exists():
            return json.loads(cfg_path.read_text(encoding="utf-8"))
    except: pass
    return {}

# Pet settings cache (loaded from pet_config.json)
_PET_SETTINGS = {}
def reload_pet_settings():
    global _PET_SETTINGS
    try:
        cfg_path = Path(__file__).parent / "config" / "pet_config.json"
        if cfg_path.exists():
            _PET_SETTINGS = json.loads(cfg_path.read_text(encoding="utf-8"))
    except:
        _PET_SETTINGS = {}
    return _PET_SETTINGS

reload_pet_settings()

_pygame_mixer_ready = [False]

# Sound effects all play on this one channel so they replace each other instead
# of stacking. It's reserved below, which also keeps the pet's TTS voice (which
# calls Sound.play() and takes any free channel) off it — voice and effects can
# still overlap, but neither can pile up against itself.
EFFECT_CHANNEL = 0

def _init_pygame_mixer():
    """Initialize pygame mixer once, in background."""
    try:
        import pygame
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        # Reserve channel 0: pygame hands it out to Sound.play() otherwise, which
        # is how a TTS clip could land on the same channel an effect was using.
        try:
            pygame.mixer.set_reserved(1)
        except Exception:
            pass
        _pygame_mixer_ready[0] = True
    except:
        pass

# Initialize pygame mixer on startup (non-blocking)
threading.Thread(target=_init_pygame_mixer, daemon=True).start()

# Quick session-level mute — a fast "focus mode" toggle from the pet's own menu,
# layered on top of (not a replacement for) the admin page's sound/voice settings.
_pet_muted = [False]

def play_sound(sound_type):
    """Play a sound effect. Non-blocking, runs in background thread.

    The name→file mapping lives in voice_presets.SOUND_EFFECTS so the admin
    page's test button serves this exact same file. It used to be a private
    dict here while admin synthesized beeps, so the two never matched."""
    def _play():
        try:
            if _pet_muted[0]: return
            cfg = _load_sound_config()
            if not cfg.get("sounds", {}).get("enabled", True): return

            sound_path = voice_presets.sound_path(sound_type, fallback=True) if voice_presets else None

            if sound_path and _pygame_mixer_ready[0]:
                # Play with pygame mixer (already initialized)
                try:
                    import pygame
                    sound = pygame.mixer.Sound(str(sound_path))
                    # Effects all share ONE reserved channel, so a new effect
                    # replaces the one still playing instead of layering on top
                    # of it. Sound.play() picks any free channel by default,
                    # which is how two or three clips ended up sounding at once
                    # when a reminder landed on top of a click.
                    try:
                        channel = pygame.mixer.Channel(EFFECT_CHANNEL)
                        channel.play(sound)
                    except Exception:
                        sound.play()  # mixer with no spare channel — better than silence
                    return
                except:
                    pass

            # Fallback: simple beep (non-blocking)
            if _HAS_SOUND:
                winsound.Beep(500, 100)
        except: pass
    threading.Thread(target=_play, daemon=True).start()

# ─── Voice Input (mic → text, free, no API key) ───
try:
    import speech_recognition as sr
    HAS_VOICE = True
except Exception as e:
    HAS_VOICE = False
    print(f"[INFO] Voice input not available: {e}")

# ─── Voice Output (pet speaks its messages, free, no API key) ───
try:
    from gtts import gTTS
    from pydub import AudioSegment
    HAS_VOICE_OUT = voice_presets is not None
except Exception as e:
    HAS_VOICE_OUT = False
    print(f"[INFO] Voice output not available: {e}")

_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"  # symbols & pictographs, emoticons, transport, supplemental
    "\U00002600-\U000027BF"  # misc symbols & dingbats
    "\U0001F1E6-\U0001F1FF"  # flags
    "]+", flags=re.UNICODE
)

_speaking_now = [False]  # guards against overlapping speech pipelines (see below)

def speak_message(text, priority=False):
    """Generate and play a short TTS clip for the pet's message.

    `priority=True` is for lines the user directly asked for — a chat reply.
    Those cut in front of whatever the pet was rambling about: without it the
    _speaking_now guard below silently dropped the reply whenever autonomous
    chatter happened to be mid-sentence, so answers you asked for were the ones
    most likely to go unheard.

    Which voice is used comes from `config/pet_config.json` → voice.preset, set
    on the admin page; the presets themselves (and both synthesis engines) live
    in voice_presets.py. The config is re-read on every call so changing the
    voice in admin takes effect on the pet's next line — no restart.

    Always runs on a background thread: gTTS is a network call, SAPI touches COM
    and disk, and ffmpeg/pydub processing takes real wall-clock time. Only one
    clip is generated at a time (guarded by _speaking_now) — running several of
    these heavy pipelines concurrently (e.g. a reminder firing right as
    autonomous chatter does) competed for CPU with the main thread's animation
    loop, which looked exactly like the pet freezing/hiding for a moment."""
    if not HAS_VOICE_OUT:
        return
    if _speaking_now[0] and not priority:
        return
    # Claim the slot HERE, on the calling thread. Setting it inside _speak()
    # left a window between this check and the thread actually starting, so two
    # messages landing close together (a reminder firing as autonomous chatter
    # does) both passed the guard and spoke over each other.
    _speaking_now[0] = True

    def _speak():
        try:
            if _pet_muted[0]:
                return
            if priority and _pygame_mixer_ready[0]:
                try:
                    import pygame
                    pygame.mixer.stop()  # cut off whatever is still playing
                except Exception:
                    pass
            cfg = _load_sound_config()
            voice_cfg = cfg.get("voice", {})
            if not voice_cfg.get("enabled", True):
                return

            clean_text = _EMOJI_RE.sub("", text).strip()[:200]
            if not clean_text:
                return

            wav_bytes = voice_presets.synthesize(
                clean_text, voice_cfg.get("preset", voice_presets.DEFAULT_PRESET)
            )
            if not wav_bytes:
                return

            if _pygame_mixer_ready[0]:
                import io, pygame
                channel = pygame.mixer.Sound(io.BytesIO(wav_bytes)).play()
                # Sound.play() returns immediately, so clearing the flag in the
                # finally below used to release the slot the instant playback
                # STARTED — the next message could begin speaking over this one
                # mid-sentence. Hold the slot until the clip has actually
                # finished. Capped so a stuck channel can't mute the pet forever.
                if channel is not None:
                    deadline = time.time() + 30
                    while channel.get_busy() and time.time() < deadline:
                        time.sleep(0.05)
        except Exception as e:
            print(f"Voice output error: {e}")
        finally:
            _speaking_now[0] = False

    threading.Thread(target=_speak, daemon=True).start()

def transcribe_from_mic(timeout=5, phrase_time_limit=8):
    """Record from the default microphone and transcribe via Google's free Web
    Speech API (no key required). Blocking (recording + network round-trip) —
    ALWAYS call this from a background thread, never the main/Tkinter thread."""
    if not HAS_VOICE:
        return None
    try:
        r = sr.Recognizer()
        with sr.Microphone() as source:
            r.adjust_for_ambient_noise(source, duration=0.4)
            audio = r.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
        return r.recognize_google(audio)
    except sr.WaitTimeoutError:
        return None
    except sr.UnknownValueError:
        return None
    except Exception as e:
        print(f"Voice transcription error: {e}")
        return None

# ─── Server ───
def is_server_running():
    try:
        s = __import__('socket').socket(); s.settimeout(1)
        r = s.connect_ex(('127.0.0.1', PORT)); s.close(); return r == 0
    except: return False

def wait_for_server(timeout=30):
    for _ in range(timeout):
        try: urllib.request.urlopen(f"{URL}/api/status", timeout=2); return True
        except: time.sleep(1)
    return False

def start_server():
    import uvicorn
    sys.path.insert(0, str(Path(__file__).parent))
    from main import app
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="error")

def api_call(ep, method="GET", data=None):
    try:
        url = f"{URL}{ep}"
        if data:
            req = urllib.request.Request(url, data=json.dumps(data).encode(),
                headers={"Content-Type": "application/json"}, method=method)
        else:
            req = urllib.request.Request(url, method=method)
        return json.loads(urllib.request.urlopen(req, timeout=10).read().decode())
    except Exception as e:
        return {"error": str(e)}

# ─── Commands ───
def _load_json_array(filename):
    try:
        file = Path(__file__).parent / "storage" / filename
        if file.exists():
            with open(file, 'r') as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception as e:
        print(f"Error loading {filename}: {e}")
    return []

# ─── Task / reminder / event lifecycle ───
# Nothing is ever deleted when it is finished: the record keeps its place in the
# same file and gains a done flag plus a timestamp. The pet shows only the active
# side; the admin history list is the only place finished records show up, and a
# DELETE there is the only thing that actually removes them.

HEADS_UP_SECONDS = 900   # 15-minute early warning, then a second alert on time
SNOOZE_SECONDS = 3600    # "Not yet" goes quiet for an hour, then asks again
FOLLOWUP_SCAN_SECONDS = 20
CARE_SNOOZE_SECONDS = 300  # "Later" on a health nudge = back in 5 minutes

# ─── Attention ladder ───
# How long the pet goes without ANY interaction before it starts acting up.
# Any click, care action or chat message resets the clock (see register_care).
# (seconds without attention, message pool suffix, sound name)
NEGLECT_STAGES = [
    (1800, "sad",   "sigh"),    # 30 min — quiet, a bit down
    (3600, "angry", "angry"),   # 1 hour — properly annoyed
    (7200, "cry",   "cry"),     # 2 hours — full waterworks
]
# At the top stage the pet keeps seeking attention rather than sulking once and
# going silent — it re-expresses on this interval until someone clicks it.
NEGLECT_REPEAT_SECONDS = 600

# kind -> (filename, done flag, timestamp field, time field)
ITEM_KINDS = {
    "task":     ("tasks.json",           "completed", "completed_at", "due_date"),
    "reminder": ("reminders.json",       "dismissed", "dismissed_at", "time"),
    "event":    ("calendar_events.json", "dismissed", "dismissed_at", "start_time"),
}

def _save_json_array(filename, items):
    file = Path(__file__).parent / "storage" / filename
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file, 'w') as f:
        json.dump(items, f, indent=2)

def end_of_today(ts=None):
    """23:59 local time on the day containing ts (default: today)."""
    lt = time.localtime(ts if ts else time.time())
    return int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 23, 59, 0, 0, 0, -1)))

def item_archived(kind, item, now=None):
    """Finished, dismissed — or, for events, simply over."""
    _, done_flag, _, _ = ITEM_KINDS[kind]
    if item.get(done_flag):
        return True
    if kind == "event":
        end = item.get("end_time") or item.get("start_time") or 0
        return bool(end) and end < (now or time.time())
    return False

def update_item(kind, item_id, changes):
    """Read-modify-write a single record in place. Safe to call off the main thread."""
    try:
        filename, _, _, _ = ITEM_KINDS[kind]
        items = _load_json_array(filename)
        for it in items:
            if it.get("id") == item_id:
                it.update(changes)
        _save_json_array(filename, items)
        return True
    except Exception as e:
        print(f"Error updating {kind} {item_id}: {e}")
        return False

def mark_item_done(kind, item_id):
    _, done_flag, done_at, _ = ITEM_KINDS[kind]
    return update_item(kind, item_id, {done_flag: True, done_at: time.time()})

def snooze_item(kind, item_id, seconds=SNOOZE_SECONDS, snooze_count=0):
    """'Not yet' — stay active, go quiet for a while, then ask again. Because the
    record keeps its due time, an item left unfinished keeps resurfacing on the
    following days too until it is actually ticked off. snooze_count drives how
    cheeky the pet gets about repeat offenders."""
    return update_item(kind, item_id, {
        "next_ask": time.time() + seconds,
        "snooze_count": snooze_count + 1,
        "last_snoozed_at": time.time(),
    })

def load_local_tasks():
    """Load tasks, reminders, and events — each lives in its own file on disk."""
    try:
        file = Path(__file__).parent / "storage" / "tasks.json"
        tasks = []
        if file.exists():
            with open(file, 'r') as f:
                data = json.load(f)
            tasks = data if isinstance(data, list) else data.get("tasks", [])
        return {
            "tasks": tasks,
            "reminders": _load_json_array("reminders.json"),
            "events": _load_json_array("calendar_events.json"),
        }
    except Exception as e:
        print(f"Error loading tasks: {e}")
    return {"tasks": [], "reminders": [], "events": []}

# NOTE: there is deliberately NO _sync_tasks_to_backend() here any more.
# The pet and the server read/write the SAME file (storage/tasks.json), so writing
# the file IS the sync — the admin page fetches /api/tasks, which reads that file
# straight off disk. The old version POSTed every task to /api/integrations/todo on
# every save; TodoModule.add_task() blindly appended them back into the same file,
# so each 30s sync tick DOUBLED the task list (1 -> 2 -> 4 -> ... -> 2929 in one run).
# Never re-add a "push all tasks to the backend" loop.

def save_local_tasks(data):
    """Save tasks to local storage in flat array format."""
    try:
        file = Path(__file__).parent / "storage" / "tasks.json"
        file.parent.mkdir(parents=True, exist_ok=True)

        # Save in flat array format (just tasks, reminders/events handled separately)
        with open(file, 'w') as f:
            json.dump(data.get("tasks", []), f, indent=2)
        print(f"✅ Saved {len(data.get('tasks', []))} tasks to {file}")

        # Save reminders separately if needed
        if data.get("reminders"):
            try:
                reminders_file = Path(__file__).parent / "storage" / "reminders.json"
                with open(reminders_file, 'w') as f:
                    json.dump(data.get("reminders", []), f, indent=2)
            except Exception as e:
                print(f"Error saving reminders: {e}")

        # Save events separately if needed
        if data.get("events"):
            try:
                events_file = Path(__file__).parent / "storage" / "calendar_events.json"
                with open(events_file, 'w') as f:
                    json.dump(data.get("events", []), f, indent=2)
            except Exception as e:
                print(f"Error saving events: {e}")
    except Exception as e:
        print(f"Error in save_local_tasks: {e}")

# "25" / "25m" / "1h" / "1h30" / "1h 30m" / "2 hours" — a leading duration, then
# whatever is left is the label. A bare number means minutes.
# Longest unit spellings first — alternation is first-match, so "h|hours" would
# match the "h" of "2 hours" and leave "ours" behind as the label.
_DURATION_RE = re.compile(
    r"^\s*(?:(\d+)\s*(?:hours|hour|hrs|hr|h))?\s*(?:(\d+)\s*(?:minutes|minute|mins|min|m)?)?\s*",
    re.IGNORECASE)

def parse_duration(text):
    """Return (total_minutes, label). total_minutes is 0 when no duration is given."""
    m = _DURATION_RE.match(text or "")
    if not m:
        return 0, (text or "").strip()
    hours = int(m.group(1) or 0)
    mins = int(m.group(2) or 0)
    label = (text or "")[m.end():].strip(" -:,")
    return hours * 60 + mins, label

def format_duration(total_minutes):
    hours, mins = divmod(int(total_minutes), 60)
    if hours and mins: return f"{hours}h {mins}m"
    if hours: return f"{hours}h"
    return f"{mins}m"

# Sprite problems are logged from inside the 4-fps animation loop. Unthrottled
# that meant opening, appending to and closing debug.log four times a second for
# as long as the fault lasted — on a 24/7 pet a single failing character could
# write a multi-gigabyte file overnight. One line per minute is plenty to
# diagnose, and the file is truncated once it gets large.
_sprite_log_last = [0.0]
_SPRITE_LOG_INTERVAL = 60
_SPRITE_LOG_MAX_BYTES = 512 * 1024

def _log_sprite_problem(message):
    now = time.time()
    if now - _sprite_log_last[0] < _SPRITE_LOG_INTERVAL:
        return
    _sprite_log_last[0] = now
    try:
        path = Path(__file__).parent / "debug.log"
        if path.exists() and path.stat().st_size > _SPRITE_LOG_MAX_BYTES:
            path.unlink()
        with open(path, "a") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
    except Exception:
        pass  # logging must never break the animation loop

def _target_time(kind, item):
    """When this record is actually due/scheduled."""
    _, _, _, time_field = ITEM_KINDS[kind]
    return item.get(time_field) or 0

def scan_due_items(now=None):
    """Find the single most urgent thing the pet should say something about.

    Returns (action, kind, item) where action is "heads_up" (15-minute warning,
    a bubble) or "ask" (the Done / Not yet prompt), or None when nothing is due.
    Only one is returned per scan so the pet never stacks prompts."""
    now = now or time.time()
    data = load_local_tasks()
    buckets = (("task", data.get("tasks", [])),
               ("reminder", data.get("reminders", [])),
               ("event", data.get("events", [])))

    heads_up = None
    due = []
    for kind, items in buckets:
        for item in items:
            if item_archived(kind, item, now):
                continue
            target = _target_time(kind, item)
            if not target:
                continue
            # next_ask moves forward each time the user answers "Not yet"; on
            # older records that predate this field it is just the due time.
            next_ask = item.get("next_ask") or target
            if now >= next_ask:
                due.append((kind, item, next_ask))
                continue
            # Only warn early if the record actually existed before the warning
            # window opened — a 5-minute alarm must not announce "15 minutes to go".
            lead = target - (item.get("created") or 0)
            if (not item.get("heads_up_sent") and lead > HEADS_UP_SECONDS
                    and target - HEADS_UP_SECONDS <= now < target):
                heads_up = heads_up or ("heads_up", kind, item)
    if due:
        # Alarms first, then whatever has been waiting longest. Returning the
        # first match in file order meant a task sitting permanently overdue
        # could keep an alarm from ever being announced.
        due.sort(key=lambda d: (not d[1].get("alarm"), d[2]))
        kind, item, _ = due[0]
        return ("ask", kind, item)
    return heads_up

DEFAULT_CARE_CONFIG = {"water_seconds": 300, "stretch_seconds": 1200, "break_seconds": 7200, "sleep_seconds": 36000}

def load_care_config():
    """Load admin-configurable health reminder intervals (seconds)."""
    try:
        file = Path(__file__).parent / "storage" / "care_config.json"
        if file.exists():
            with open(file, 'r') as f:
                cfg = json.load(f)
                return {**DEFAULT_CARE_CONFIG, **cfg}
    except: pass
    return dict(DEFAULT_CARE_CONFIG)

def load_memory():
    """Load user memory/learning profile."""
    try:
        file = Path(__file__).parent / "storage" / "memory.json"
        if file.exists():
            with open(file, 'r') as f:
                return json.load(f)
    except: pass
    return {
        "user_profile": {"hydration_focus": 0, "exercise_times": [], "favorite_care": [], "favorite_character": None, "active_hours": [], "total_interactions": 0, "learned_mood": "neutral"},
        "events": []
    }

def save_memory(data):
    """Save user memory/learning profile."""
    try:
        file = Path(__file__).parent / "storage" / "memory.json"
        file.parent.mkdir(parents=True, exist_ok=True)
        with open(file, 'w') as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"Error saving memory: {e}")

def _log_memory_event_blocking(action, details=None):
    """Actual file I/O for memory logging — always run this off the main thread.
    A previous version ran this synchronously inside button click handlers, which
    blocks the Tkinter main thread on disk I/O and reproduces the exact animation
    flicking/hiding bug that was fixed earlier (any blocking call in the instant-
    action path stalls the render loop for that tick)."""
    try:
        memory = load_memory()
        event = {
            "timestamp": int(time.time()),
            "action": action,
            "hour": time.localtime().tm_hour,
            "details": details
        }
        memory["events"].append(event)
        memory["events"] = memory["events"][-200:]  # cap growth so I/O stays fast

        # Update profile based on action
        profile = memory["user_profile"]
        profile["total_interactions"] += 1

        if action == "care_click" and details:
            if details not in profile["favorite_care"]:
                profile["favorite_care"].append(details)
        elif action == "task_add" and details:
            if "water" in details.lower():
                profile["hydration_focus"] = profile.get("hydration_focus", 0) + 1
            if "exercise" in details.lower() or "stretch" in details.lower():
                if time.localtime().tm_hour not in profile["exercise_times"]:
                    profile["exercise_times"].append(time.localtime().tm_hour)
        elif action == "character_switch" and details:
            profile["favorite_character"] = details
        elif action == "pet_interact":
            hour = time.localtime().tm_hour
            if hour not in profile["active_hours"]:
                profile["active_hours"].append(hour)

        save_memory(memory)
    except Exception as e:
        print(f"Error logging memory event: {e}")

def log_memory_event(action, details=None):
    """Fire-and-forget: log an interaction without blocking the caller (see note above)."""
    threading.Thread(target=_log_memory_event_blocking, args=(action, details), daemon=True).start()

def execute_command(action, value):
    now = time.time()
    # tasks_data is only loaded for the branches that actually need it (below) —
    # it used to load unconditionally here for every action, meaning even "greet"
    # and "help" clicks did 3 synchronous file reads on the main thread every time.

    if action == "task":
        tasks_data = load_local_tasks()
        task_id = f"task-{int(now * 1000)}"
        # Tasks added from the pet get today's end-of-day deadline — the follow-up
        # prompt hangs off due_date, so an undated task would never be asked about.
        due = end_of_today(now)
        new_task = {
            "id": task_id,
            "title": value,
            "due_date": due,
            "priority": 3,
            "category": "general",
            "notes": "",
            "completed": False,
            "completed_at": None,
            "heads_up_sent": False,
            "next_ask": due,
            "created": now
        }
        tasks_data["tasks"].append(new_task)
        save_local_tasks(tasks_data)
        log_memory_event("task_add", value)
        return "Task added! ✅ I'll check in when it's due."
    elif action == "reminder":
        tasks_data = load_local_tasks()
        reminder_id = f"reminder-{int(now * 1000)}"
        when = int(now) + 900
        new_reminder = {
            "id": reminder_id,
            "title": value,
            "time": when,
            "created": now,
            "dismissed": False,
            "dismissed_at": None,
            "heads_up_sent": False,
            "next_ask": when,
        }
        tasks_data["reminders"].append(new_reminder)
        save_local_tasks(tasks_data)
        log_memory_event("reminder_add", value)
        return "Reminder set! ⏰"
    elif action == "alarm":
        # A countdown timer: "25m", "1h 30m tea", "45 stretch". Stored as a
        # reminder with an alarm flag so the existing due-watcher drives it.
        minutes, label = parse_duration(value)
        if minutes <= 0:
            return "Tell me how long — like '25m', '1h 30m', or '45 tea break' ⏱"
        when = int(now) + minutes * 60
        tasks_data = load_local_tasks()
        new_alarm = {
            "id": f"alarm-{int(now * 1000)}",
            "title": label or f"{format_duration(minutes)} timer",
            "time": when,
            "alarm": True,
            "duration_minutes": minutes,
            "created": now,
            "dismissed": False,
            "dismissed_at": None,
            "heads_up_sent": False,
            "next_ask": when,
        }
        tasks_data["reminders"].append(new_alarm)
        save_local_tasks(tasks_data)
        log_memory_event("alarm_set", f"{minutes}m {label}".strip())
        ends = time.strftime("%H:%M", time.localtime(when))
        return f"⏱ Alarm set for {format_duration(minutes)} — I'll shout at {ends}!"
    elif action == "event":
        tasks_data = load_local_tasks()
        event_id = f"event-{int(now * 1000)}"
        start = int(now) + 3600
        new_event = {
            "id": event_id,
            "title": value,
            "start_time": start,
            "end_time": start + 3600,
            "created": now,
            "dismissed": False,
            "dismissed_at": None,
            "heads_up_sent": False,
            "next_ask": start,
        }
        tasks_data["events"].append(new_event)
        save_local_tasks(tasks_data)
        log_memory_event("event_add", value)
        return "Event added! 📅"
    elif action == "show_tasks":
        # Active tasks due today or already overdue. Finished ones are gone from
        # here for good — they live in the admin history list now.
        tasks_data = load_local_tasks()
        now = int(time.time())
        today_end = end_of_today(now)

        tasks = [t for t in tasks_data["tasks"]
                 if not item_archived("task", t, now) and t.get("due_date", 0) <= today_end]
        tasks.sort(key=lambda t: t.get("due_date", 0))
        if tasks:
            lines = []
            for t in tasks:
                overdue = " (overdue)" if t.get("due_date", 0) < now else ""
                lines.append(f"• {t['title']}{overdue}")
            return f"📝 Today's Tasks ({len(tasks)}):\n" + "\n".join(lines)
        return "No tasks today!"
    elif action == "show_reminders":
        # Today's reminders that haven't been handled yet
        tasks_data = load_local_tasks()
        now = int(time.time())
        today_start = int(time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, 0)))
        today_end = today_start + 86400

        reminders = [r for r in tasks_data.get("reminders", [])
                     if not item_archived("reminder", r, now)
                     and today_start <= r.get("time", 0) < today_end]
        reminders.sort(key=lambda r: r.get("time", 0))
        if reminders:
            reminder_list = "\n".join(
                f"• {time.strftime('%H:%M', time.localtime(r['time']))} {r['title']}" for r in reminders)
            return f"⏰ Today's Reminders ({len(reminders)}):\n{reminder_list}"
        return "No reminders today!"
    elif action == "show_events":
        # Today's events that haven't finished yet
        tasks_data = load_local_tasks()
        now = int(time.time())
        today_start = int(time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, 0)))
        today_end = today_start + 86400

        events = [e for e in tasks_data.get("events", [])
                  if not item_archived("event", e, now)
                  and today_start <= e.get("start_time", 0) < today_end]
        events.sort(key=lambda e: e.get("start_time", 0))
        if events:
            event_list = "\n".join(
                f"• {time.strftime('%H:%M', time.localtime(e['start_time']))} {e['title']}" for e in events)
            return f"📅 Today's Events ({len(events)}):\n{event_list}"
        return "No events today!"
    if action == "briefing":
        r = api_call(f"/api/integrations/briefing/{value}")
        return r[:120] if isinstance(r, str) else "Not available"
    if action == "help":
        return "Click me for menu! Right-click for full options!"
    if action == "chat":
        # DIRECT RESPONSE - Load responses.json and return immediately
        try:
            responses_file = Path(__file__).parent / "responses.json"
            if responses_file.exists():
                with open(responses_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                # Pick a response category based on keywords
                lower_msg = value.lower()
                if "task" in lower_msg: category = "task_responses"
                elif "remind" in lower_msg: category = "reminders"
                elif "play" in lower_msg or "game" in lower_msg: category = "gaming"
                elif "joke" in lower_msg or "laugh" in lower_msg or "funny" in lower_msg: category = "jokes"
                elif "fact" in lower_msg: category = "idle_facts"
                elif "motiva" in lower_msg or "encoura" in lower_msg: category = "motivational"
                elif "news" in lower_msg or "tech" in lower_msg: category = "news"
                elif "sport" in lower_msg: category = "sports"
                else: category = "questions"

                if category in data and isinstance(data[category], list) and len(data[category]) > 0:
                    return random.choice(data[category])
        except:
            pass
        # Fallback responses
        return random.choice([
            "That's interesting! Tell me more!",
            "I hear you! What else?",
            "Sounds good! Anything else?",
            "Got it! What's next?",
            "Cool! Keep going!",
            "I'm listening! What else?",
            "Nice one! Tell me more!",
            "Interesting! Go on!",
        ])
    if action == "cuddle":
        pet.affection = min(100, pet.affection + 20)
        pet.mood = min(100, pet.mood + 10)
        return random.choice(["🎀 Awww so cozy! 💕", "🎀 I love you! 💖", "🎀 Best cuddles ever!", "🎀 So warm and safe! 🥰", "🎀 Pure love! 💝"])
    if action == "tickle":
        pet.mood = min(100, pet.mood + 25)
        pet.affection = min(100, pet.affection + 5)
        return random.choice(["🎮 Hehehehe! Stop! 😄", "🎮 That tickles! 😆", "🎮 I'm laughing so hard!", "🎮 More tickles please! 😝", "🎮 I can't stop laughing!"])
    if action == "treat":
        pet.hunger = max(0, pet.hunger - 25)
        pet.mood = min(100, pet.mood + 15)
        return random.choice(["🍪 Nom nom nom! 😋", "🍪 Yummy treats! 🤤", "🍪 My favorite! 🤩", "🍪 So delicious! 😍", "🍪 This is heaven! 🌟"])
    if action == "nap":
        pet.energy = min(100, pet.energy + 30)
        pet.mood = min(100, pet.mood + 8)
        return random.choice(["💤 Zzzzz peaceful dreams... 😴", "💤 So refreshed! ✨", "💤 Best nap ever! 🛌", "💤 Sweet dreams! 💭", "💤 Thanks for the rest!"])
    if action == "party":
        pet.mood = min(100, pet.mood + 30)
        pet.affection = min(100, pet.affection + 15)
        return random.choice(["🎉 WOOHOO! Best day ever! 🎊", "🎉 Let's celebrate! 🥳", "🎉 This is amazing! 🎈", "🎉 Party time! 🎆", "🎉 Pure happiness! 💕"])
    if action == "sing":
        pet.affection = min(100, pet.affection + 15)
        pet.mood = min(100, pet.mood + 12)
        return random.choice(["🎵 La la la! Beautiful! 🎶", "🎵 I love singing with you! 🎤", "🎵 What a lovely song! 🎼", "🎵 Let's sing together! 🎹", "🎵 Perfect harmony! 🎶"])
    if action == "hug":
        pet.affection = min(100, pet.affection + 18)
        pet.mood = min(100, pet.mood + 10)
        return random.choice(["🤗 I needed this! 💕", "🤗 Best hug! 🥰", "🤗 You're the best! 💖", "🤗 Warm and cozy! 😊", "🤗 I love you! 💗"])
    if action == "cuddle": return random.choice(["🎀 Awww so cozy! 💕", "🎀 I love you! 💖", "🎀 Best cuddles!", "🎀 So warm and safe! 🥰", "🎀 You're so warm!", "🎀 This is perfect! 💗", "🎀 I'm never letting go!", "🎀 You make me happy!", "🎀 Cuddle time best!", "🎀 I could stay forever!", "🎀 Warmth is everything!", "🎀 Pure comfort! 🌸", "🎀 Best friend!", "🎀 Feels amazing!", "🎀 You're sweetest!", "🎀 I'm so content!", "🎀 Thank you!", "🎀 You know how to make me happy!", "🎀 Pure love! 💝", "🎀 What I needed!"])
    if action == "tickle": return random.choice(["🎮 Hehehehe! 😄", "🎮 That tickles! 😆", "🎮 Laughing so hard!", "🎮 More tickles! 😝", "🎮 So funny! 😂", "🎮 You got me! 😹", "🎮 Can't stop laughing!", "🎮 Best! 🤣", "🎮 Keep going! 😄", "🎮 Sides hurt! 😂", "🎮 Hilarious!", "🎮 Again! 🎉", "🎮 So silly! 😆", "🎮 Made my day!", "🎮 Overload! 💕", "🎮 Never stop fun!", "🎮 Amazing! 😊", "🎮 Best laugh!", "🎮 Smiling hard!", "🎮 Pure joy!"])
    if action == "treat": return random.choice(["🍪 Nom nom! 😋", "🍪 Yummy! 🤤", "🍪 Favorite! 🤩", "🍪 Delicious! 😍", "🍪 Heaven! 🌟", "🍪 You spoil me! 💕", "🍪 Best snack!", "🍪 Love you!", "🍪 Satisfied! 😌", "🍪 Perfect!", "🍪 Taste of perfection!", "🍪 More! 🥺", "🍪 Amazing!", "🍪 Best baker!", "🍪 Treat heaven!", "🍪 So happy! 🎉", "🍪 Makes me smile!", "🍪 Perfect taste! 😌", "🍪 Know favorites!", "🍪 Best moment!"])
    if action == "nap": return random.choice(["💤 Zzzzz... 😴", "💤 Refreshed! ✨", "💤 Best nap! 🛌", "💤 Sweet dreams! 💭", "💤 Lovely... 😴", "💤 Energized!", "💤 Thanks rest!", "💤 Needed that!", "💤 Dreamed of you! 💕", "💤 Happy! 😊", "💤 Ready for anything!", "💤 Just right! 👌", "💤 Goodnight! Zzzzz", "💤 Sleep best!", "💤 Nap time life!", "💤 Cozy! 🌙", "💤 Recharged ready!", "💤 Rest golden!", "💤 Vibes! 🌙", "💤 Snooze perfect!"])
    if action == "party": return random.choice(["🎉 WOOHOO! 🎊", "🎉 Celebrate! 🥳", "🎉 Amazing! 🎈", "🎉 Party! 🎆", "🎉 YES! 🎉", "🎉 Pumped! 🔥", "🎉 Fun never stops!", "🎉 Best party!", "🎉 Celebration mode!", "🎉 Incredible! ✨", "🎉 Living dream! 🌟", "🎉 Smiling! 😄", "🎉 Pure happiness! 💕", "🎉 Go wild! 🚀", "🎉 Feeling vibe!", "🎉 What life's about!", "🎉 Never want end!", "🎉 Jumping joy! 🤸", "🎉 Fantastic!", "🎉 Best moment!"])
    if action == "sing": return random.choice(["🎵 La la la! 🎶", "🎵 Love singing! 🎤", "🎵 Lovely song! 🎼", "🎵 Sing together! 🎹", "🎵 Amazing voice!", "🎵 Favorite! 🎵", "🎵 Melodious! 🎵", "🎵 Harmony! 🎶", "🎵 Listen all day!", "🎵 Great singer!", "🎵 Lifts spirits!", "🎵 Music to ears! 🎧", "🎵 Beautiful! 🌟", "🎵 Heart singing!", "🎵 Makes happy!", "🎵 Never stop!", "🎵 Talented!", "🎵 Magical! ✨", "🎵 Love duet!", "🎵 Music best!"])
    if action == "hug": return random.choice(["🤗 Needed! 💕", "🤗 Best! 🥰", "🤗 Best! 💖", "🤗 Cozy! 😊", "🤗 Thanks!", "🤗 Loved! 💝", "🤗 Never let go! 🫂", "🤗 Everything!", "🤗 Happy!", "🤗 Comfort! 🌸", "🤗 Safe!", "🤗 Home! 🏡", "🤗 Love you! 💗", "🤗 Best feeling!", "🤗 Understand!", "🤗 Perfect! 🌈", "🤗 Favorite!", "🤗 Everything!", "🤗 Friend! 👫", "🤗 Forever!"])
    if action == "status":
        r = api_call("/api/status")
        return f"Server OK! {r.get('personas', 0)} personas loaded"
    if action == "greet":
        return random.choice(["Hey there!", "Nice to see you!", "What's up?", "Ready to help!"])
    return "I don't understand"

# ─── Autonomous Speech Messages ───
# Random things the pet says to stay alive and interactive!
AUTO_MESSAGES = {
    "greetings": [
        "Hey there! How's your day going?",
        "Nice to see you! Need anything?",
        "I'm here if you need me!",
        "Welcome back! I missed you!",
        "Ready to help with whatever you need!",
        "Good to see you! Let's get stuff done!",
        "Hey! I've been waiting for you!",
        "You look great today!",
    ],
    "news": [
        "Did you know? AI is expected to add $15.7T to the global economy by 2030!",
        "Fun fact: The first computer bug was an actual bug — a moth found in a relay!",
        "SpaceX just landed another booster — we're getting closer to Mars!",
        "Scientists discovered a new species of deep-sea fish with transparent head!",
        "Japan just opened the world's longest bullet train line — 500km in 2 hours!",
        "The James Webb telescope found galaxies that shouldn't exist — mind blown!",
        "New breakthrough: Lab-grown meat approved in more countries!",
        "Apple just released their new AI features across all devices!",
        "Quantum computing just hit 1000 qubits — the future is here!",
        "Electric cars now outsell gas cars in Norway — 90% of new sales!",
    ],
    "sports": [
        "Did you catch the game last night? What a comeback!",
        "The transfer window is wild this year — so many big moves!",
        "Did you know Usain Bolt's top speed was 44.72 km/h? Fastest human ever!",
        "Tennis tip: Keep your eye on the ball — works for life too!",
        "The Olympics are coming up! Which sport do you love watching?",
        "Esports just hit $1.8B in revenue — gaming is legit!",
        "Messi's Inter Miami is breaking attendance records!",
        "F1 just had the closest finish in 10 years — what a race!",
    ],
    "tech": [
        "ChatGPT, Claude, Gemini — which AI assistant is your favorite?",
        "Did you know Python was named after Monty Python, not the snake?",
        "The first website ever is still online: info.cern.ch!",
        "GitHub Copilot can write up to 40% of code now — crazy!",
        "Rust just overtook C++ in developer satisfaction surveys!",
        "The average smartphone has more computing power than NASA had in 1969!",
        "Web3 and blockchain are quietly transforming finance!",
        "Did you know Linux runs on 96% of the world's top supercomputers?",
        "5G speeds can reach 10 Gbps — that's 100x faster than 4G!",
        "AI-generated art just sold for $432,000 at auction!",
    ],
    "reminders": [
        "Don't forget to drink water! Hydration is key! 💧",
        "Have you taken a break today? Your eyes need rest! 👀",
        "Time to stretch! Sitting too long is bad for you! 🧘",
        "Did you eat today? Don't skip meals! 🍽️",
        "How about adding a reminder for that task you've been putting off?",
        "Want me to set a timer for 25 minutes? Pomodoro style! ⏱️",
        "Don't forget to check your emails today! 📧",
        "Have you walked today? Even 10 minutes helps! 🚶",
    ],
    "tips": [
        "Pro tip: Right-click me for the full menu!",
        "You can chat with me — just type anything!",
        "Try changing my persona in the menu — I have 14 different looks!",
        'Click "Show Tasks" to see what is on your plate!',
        "I can set reminders, add tasks, and create events!",
        "Open the admin panel to customize everything!",
        "Feed me and play with me to keep my mood up! 😊",
        "You can drag me anywhere on your screen!",
    ],
    "jokes": [
        "Why do programmers prefer dark mode? Because light attracts bugs! 🐛",
        "What's a computer's favorite snack? Microchips! 🍟",
        "Why was the computer cold? It left its Windows open! 🪟",
        "What do you call a computer that sings? A-Dell! 🎵",
        "Why did the developer go broke? Because he used up all his cache! 💰",
        "How does a computer get drunk? It takes screenshots! 📸",
        "Why do Java developers wear glasses? Because they can't C#! 👓",
        "What's an astronaut's favorite computer part? The space bar! 🚀",
    ],
    "questions": [
        "What are you working on today? I'd love to know!",
        "Need help with anything? I'm here!",
        "Want me to add a task for that?",
        "Should I set a reminder for later?",
        "How about a quick break? You've been at it for a while!",
        "Is there something I can help you plan?",
        "Want to chat about anything?",
        "Any events coming up that I should know about?",
    ],
    "motivational": [
        "You're doing great! Keep it up! 💪",
        "Every small step counts! 🌟",
        "Believe in yourself — you've got this! ✨",
        "Today is full of possibilities! 🌈",
        "You're smarter than you think! 🧠",
        "One task at a time — you'll get there! 🎯",
        "Your hard work will pay off! ⭐",
        "Progress, not perfection! 🏆",
    ],
    "idle_facts": [
        "Honey never spoils — archaeologists found 3000-year-old honey still good! 🍯",
        "Octopuses have three hearts and blue blood! 🐙",
        "A day on Venus is longer than a year on Venus! 🪐",
        "Bananas are berries, but strawberries aren't! 🍌",
        "The shortest war in history was 38 minutes — between Britain and Zanzibar!",
        "Wombat poop is cube-shaped — nature is weird! 🧊",
        "A group of flamingos is called a flamboyance! 🦩",
        "Cows have best friends and get stressed when separated! 🐄",
        "The Eiffel Tower can grow 6 inches in summer due to heat expansion! 🗼",
        "Dolphins sleep with one eye open! 🐬",
    ],
    "gaming": [
        "What game are you playing lately? I want to hear about it! 🎮",
        "Minecraft just turned 15 — still one of the best games ever! ⛏️",
        "Speedrunners are wild — some finish games in under 5 minutes!",
        "Did you know the first video game was made in 1958? Tennis for Two! 🕹️",
        "Retro games are having a huge comeback — nostalgia hits different!",
        "Esports prize pools are bigger than some sports championships now! 🏆",
        "Ever tried a roguelike? They're brutal but so addictive!",
        "Boss fights hit different when you finally beat them after 10 tries! 💪",
    ],
    "wisdom": [
        "The best time to plant a tree was 20 years ago. The second best time is now. 🌱",
        "You don't have to see the whole staircase, just take the first step. ✨",
        "Small steps every day add up to big things. 🐾",
        "Rest is productive too — you can't pour from an empty cup. 🍵",
        "Comparison steals joy. Your only competition is who you were yesterday. 🌤️",
        "It's okay to not be okay sometimes. Feelings pass like weather. 🌦️",
        "Progress isn't always loud — sometimes it's just showing up again. 💫",
        "Be as kind to yourself as you'd be to a good friend. 💛",
    ],
}

def sprite_available(char_key):
    """Whether this character can actually be drawn.

    Several entries in CHARACTERS (pip, mochi, rusty, xiaodouding, waddles,
    pixel, slinky, lulu, xiaodou) have no sprite sheet on disk. Selecting one
    used to report "Switched!" while the pet carried on showing the previous
    character, because the renderer had no sheet to swap to."""
    if not HAS_SPRITES:
        return True  # canvas fallback can draw anything
    try:
        from sprite_renderer import get_sprite_manager
        return CHAR_TO_SPRITE.get(char_key, char_key) in get_sprite_manager().sprites
    except Exception:
        return True

def pool_line(category):
    """One line from a content-pack category, rotated so it doesn't repeat.
    Returns None if the category is missing, so callers can fall back."""
    try:
        import response_pool
        return response_pool.pick(category)
    except Exception:
        return None

def get_random_message(mood):
    """Pick a random message category weighted by pet mood.

    The fact categories (cat_facts, science_facts, world_records, ai_facts,
    space_facts, history_facts, sports_facts) come from content_packs/ and are
    what keep the pet from cycling through the same twenty lines. mood_* pools
    carry the pet's own feelings — those used to be four hardcoded strings each."""
    if mood == "sleepy":
        categories = ["mood_sleepy", "greetings", "jokes", "idle_facts", "tips", "motivational", "cat_facts", "space_facts"]
        weights = [4, 2, 3, 3, 1, 2, 3, 2]
    elif mood == "excited":
        categories = ["mood_excited", "news", "sports_facts", "tech", "jokes", "gaming", "motivational", "questions", "world_records", "ai_facts"]
        weights = [4, 2, 3, 3, 2, 2, 2, 2, 3, 2]
    elif mood == "happy":
        categories = ["mood_happy", "jokes", "news", "tech", "gaming", "tips", "motivational", "idle_facts", "cat_facts", "science_facts", "playful"]
        weights = [4, 3, 2, 2, 2, 2, 3, 2, 3, 3, 3]
    elif mood == "love":
        categories = ["mood_love", "affection", "greetings", "questions", "motivational", "tips", "reminders", "wisdom"]
        weights = [4, 4, 2, 3, 3, 1, 2, 2]
    elif mood == "sad":
        categories = ["mood_sad", "motivational", "jokes", "idle_facts", "greetings", "wisdom", "cat_facts"]
        weights = [4, 4, 3, 2, 2, 3, 2]
    else:  # neutral
        categories = ["greetings", "news", "tech", "sports_facts", "reminders", "tips", "jokes", "questions",
                      "idle_facts", "motivational", "wisdom", "cat_facts", "science_facts", "space_facts",
                      "world_records", "ai_facts", "history_facts", "playful"]
        weights = [2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 2, 2, 2, 2, 3]
    # response_pool handles the weighted category choice AND the no-repeat
    # rotation, and it silently skips categories that don't exist — which
    # matters because the pack categories have no AUTO_MESSAGES fallback.
    try:
        import response_pool
        line = response_pool.pick_from(categories, weights)
        if line:
            return line
    except Exception:
        pass
    # Fallbacks: the cached selector, then the built-in lines. Only categories
    # that exist in AUTO_MESSAGES can be used here, hence the filter.
    cat = random.choices(categories, weights=weights, k=1)[0]
    if HAS_RESPONSES:
        try:
            line = get_response_selector()._get_random_from_category(cat)
            if line:
                return line
        except Exception:
            pass
    builtin = [c for c in categories if c in AUTO_MESSAGES]
    if builtin:
        return random.choice(AUTO_MESSAGES[random.choice(builtin)])
    return "🐾"

def describe_mood(pet):
    """First-person mood explanation drawn from the pet's real stats — pure
    flavor text. Deliberately does NOT touch compute_emotion()/compute_state(),
    so animations and behavior are unaffected; this only changes what it says."""
    if pet.hunger > 70:
        return random.choice(["I'm feeling hungry right now... 😋", "My tummy's rumbling, I'm a bit hangry! 😅"])
    if pet.energy < 25:
        return random.choice(["I'm feeling sleepy and low-energy... 😴", "Running low on energy here! 🔋"])
    if pet.affection < 25:
        return random.choice(["Honestly? I'm feeling a little bored and lonely. Wanna hang out? 🥺", "I could use some love right now! 💛"])
    if pet.mood < 30:
        return random.choice(["Not gonna lie, I'm a bit cranky today. 😤", "I'm feeling grumpy... give me a minute? 😑"])
    if pet.mood > 80 and pet.affection > 70:
        return random.choice(["I'm feeling SO loved right now! 🥰", "My heart is full today! 💕"])
    if pet.mood > 70:
        return random.choice(["I'm in a great mood today! 😄", "Feeling pretty happy right now! ✨"])
    return random.choice(["I'm feeling pretty chill right now. 😊", "Just vibing, nothing much going on! 🌤️"])

# ─── Character Definitions ───
# 14 unique characters — each a completely different animal/creature!
CHARACTERS = {
    # === CATS ===
    "blanky":   {"body": "#6366f1", "outline": "#4f46e5", "ear": "#a78bfa", "shape": "cat", "cheek": "#e0d4ff"},
    "luna":     {"body": "#1a1a2e", "outline": "#0f0f23", "ear": "#e0d4ff", "shape": "cat", "cheek": "#f8f8ff", "eye": "#22c55e"},
    "phoebe":   {"body": "#f59e0b", "outline": "#d97706", "ear": "#fcd34d", "shape": "cat", "cheek": "#fef3c7", "stripes": True},
    # === DOGS ===
    "cooper":   {"body": "#d97706", "outline": "#b45309", "ear": "#fbbf24", "shape": "dog", "cheek": "#fde68a", "tongue": True},
    "pepper":   {"body": "#6b7280", "outline": "#4b5563", "ear": "#9ca3af", "shape": "dog", "cheek": "#d1d5db", "beard": True},
    # === BUNNY ===
    "nova":     {"body": "#f9a8d4", "outline": "#ec4899", "ear": "#fbcfe8", "shape": "bunny", "cheek": "#fce7f3", "belly": "#fdf2f8"},
    # === BIRD ===
    "pip":      {"body": "#facc15", "outline": "#ca8a04", "ear": "#fef08a", "shape": "bird", "cheek": "#fef9c3", "belly": "#fefce8", "beak_color": "#f97316"},
    # === HAMSTER ===
    "mochi":    {"body": "#fdba74", "outline": "#ea580c", "ear": "#fed7aa", "shape": "hamster", "cheek": "#fff7ed", "belly": "#ffedd5"},
    # === DRAGON ===
    "ember":    {"body": "#dc2626", "outline": "#991b1b", "ear": "#fbbf24", "shape": "dragon", "cheek": "#fca5a5", "horn": "#fbbf24", "belly": "#fde047"},
    # === FOX ===
    "rusty":    {"body": "#ea580c", "outline": "#c2410c", "ear": "#fb923c", "shape": "fox", "cheek": "#fff7ed", "belly": "#fef3c7"},
    # === ROBOT ===
    "xiaodouding": {"body": "#8b5cf6", "outline": "#7c3aed", "ear": "#c4b5fd", "shape": "robot", "cheek": "#ddd6fe"},
    # === PENGUIN ===
    "waddles":  {"body": "#1e293b", "outline": "#0f172a", "ear": "#334155", "shape": "penguin", "cheek": "#cbd5e1", "belly": "#f8fafc", "beak_color": "#f97316"},
    # === BEAR ===
    "teddy":    {"body": "#92400e", "outline": "#78350f", "ear": "#b45309", "shape": "bear", "cheek": "#fef3c7", "belly": "#d97706"},
    # === ALIEN ===
    "pixel":    {"body": "#22c55e", "outline": "#15803d", "ear": "#4ade80", "shape": "alien", "cheek": "#bbf7d0", "eye_color": "#000000"},
    # === NEW FROM SOURCE PROJECTS ===
    "buddy":    {"body": "#3b82f6", "outline": "#2563eb", "ear": "#93c5fd", "shape": "cat", "cheek": "#dbeafe", "eye": "#ffffff"},
    "coco":     {"body": "#a16207", "outline": "#713f12", "ear": "#eab308", "shape": "dog", "cheek": "#fef3c7", "tongue": True},
    "panda":    {"body": "#1e1e1e", "outline": "#000000", "ear": "#333333", "shape": "bear", "cheek": "#ffcccc", "belly": "#ffffff"},
    "tiger":    {"body": "#ea580c", "outline": "#9a3412", "ear": "#fbbf24", "shape": "cat", "cheek": "#fef3c7", "stripes": True, "eye": "#fbbf24"},
    # === 5 NEW ANIMALS FROM COPET ===
    "monkey":   {"body": "#8B6914", "outline": "#5C4A0E", "ear": "#D4A853", "shape": "monkey", "cheek": "#F4D9A0", "belly": "#C4953A"},
    "ducky":    {"body": "#FDD835", "outline": "#F9A825", "ear": "#FFF9C4", "shape": "duck", "cheek": "#FFF9C4", "beak_color": "#FF6F00", "belly": "#FFFDE7"},
    "pony":     {"body": "#8D6E63", "outline": "#5D4037", "ear": "#A1887F", "shape": "horse", "cheek": "#D7CCC8", "mane_color": "#3E2723", "belly": "#BCAAA4"},
    "slinky":   {"body": "#66BB6A", "outline": "#2E7D32", "ear": "#A5D6A7", "shape": "snake", "cheek": "#C8E6C9", "belly": "#E8F5E9", "tongue_color": "#E53935"},
    # === ALL 11 NEW FROM SOURCES ===
    "goaty":    {"body": "#E8D5B7", "outline": "#A1887F", "ear": "#F5E6CC", "shape": "goat", "cheek": "#F5E6CC", "belly": "#FFF8E1", "horn_color": "#8D6E63"},
    "oxi":      {"body": "#D7CCC8", "outline": "#8D6E63", "ear": "#EFEBE9", "shape": "ox", "cheek": "#EFEBE9", "belly": "#FAFAFA", "horn_color": "#BCAAA4"},
    "ratty":    {"body": "#B0BEC5", "outline": "#78909C", "ear": "#ECEFF1", "shape": "rat", "cheek": "#ECEFF1", "belly": "#FAFAFA", "nose": "#F48FB1"},
    "rooster":  {"body": "#FFB300", "outline": "#F57F17", "ear": "#FFF8E1", "shape": "rooster", "cheek": "#FFF8E1", "beak_color": "#FF6F00", "belly": "#FFFDE7", "comb_color": "#E53935"},
    "mecha":    {"body": "#78909C", "outline": "#455A64", "ear": "#B0BEC5", "shape": "robot", "cheek": "#CFD8DC", "eye_color": "#00E676"},
    "neo":      {"body": "#00BCD4", "outline": "#0097A7", "ear": "#80DEEA", "shape": "cat", "cheek": "#E0F7FA", "eye": "#FFFFFF"},
    "nia":      {"body": "#E040FB", "outline": "#AA00FF", "ear": "#F3E5F5", "shape": "cat", "cheek": "#F3E5F5", "eye": "#FFFFFF"},
    "djfuzz":   {"body": "#FF6F00", "outline": "#E65100", "ear": "#FFE0B2", "shape": "dog", "cheek": "#FFF3E0", "tongue": True},
    "goku":     {"body": "#FF8F00", "outline": "#E65100", "ear": "#FFE082", "shape": "monkey", "cheek": "#FFF8E1", "belly": "#FFF3E0"},
    "lulu":     {"body": "#7B1FA2", "outline": "#4A148C", "ear": "#CE93D8", "shape": "bird", "cheek": "#F3E5F5", "beak_color": "#FF6F00", "belly": "#E1BEE7"},
    "xiaodou":  {"body": "#FDD835", "outline": "#F9A825", "ear": "#FFF9C4", "shape": "robot", "cheek": "#FFF9C4", "eye_color": "#1A237E"},
}

PERSONAS = [
    {"key": "blanky",      "name": "Blanky",      "emoji": "🐱"},
    {"key": "luna",        "name": "Luna",        "emoji": "🐈‍⬛"},
    {"key": "phoebe",      "name": "Phoebe",      "emoji": "🦁"},
    {"key": "cooper",      "name": "Cooper",      "emoji": "🐶"},
    {"key": "pepper",      "name": "Pepper",      "emoji": "🐕"},
    {"key": "nova",        "name": "Nova",        "emoji": "🐰"},
    {"key": "pip",         "name": "Pip",         "emoji": "🐦"},
    {"key": "mochi",       "name": "Mochi",       "emoji": "🐹"},
    {"key": "ember",       "name": "Ember",       "emoji": "🐲"},
    {"key": "rusty",       "name": "Rusty",       "emoji": "🦊"},
    {"key": "xiaodouding", "name": "XiaoDouDing", "emoji": "🤖"},
    {"key": "waddles",     "name": "Waddles",     "emoji": "🐧"},
    {"key": "teddy",       "name": "Teddy",       "emoji": "🐻"},
    {"key": "pixel",       "name": "Pixel",       "emoji": "👽"},
    {"key": "buddy",       "name": "Buddy",       "emoji": "🐱"},
    {"key": "coco",        "name": "Coco",        "emoji": "🐶"},
    {"key": "panda",       "name": "Panda",       "emoji": "🐻"},
    {"key": "tiger",       "name": "Tiger",       "emoji": "🐯"},
    {"key": "monkey",      "name": "Monkey",      "emoji": "🐵"},
    {"key": "ducky",       "name": "Ducky",       "emoji": "🦆"},
    {"key": "pony",        "name": "Pony",        "emoji": "🐴"},
    {"key": "goaty",       "name": "Goaty",       "emoji": "🐐"},
    {"key": "oxi",         "name": "Oxi",         "emoji": "🐂"},
    {"key": "ratty",       "name": "Ratty",       "emoji": "🐀"},
    {"key": "rooster",     "name": "Rooster",     "emoji": "🐓"},
    {"key": "mecha",       "name": "Mecha",       "emoji": "🤖"},
    {"key": "neo",         "name": "Neo",         "emoji": "🐱"},
    {"key": "nia",         "name": "Nia",         "emoji": "🐱"},
    {"key": "djfuzz",      "name": "DJ Fuzz",    "emoji": "🐶"},
    {"key": "goku",        "name": "Goku",        "emoji": "🐉"},
    {"key": "lulu",        "name": "Lulu",        "emoji": "🐦"},
    {"key": "xiaodou",     "name": "XiaoDou",     "emoji": "🤖"},
]

def get_active_character():
    try:
        r = api_call("/api/status")
        name = r.get("active_persona", "default").lower()
        return CHARACTERS.get(name, CHARACTERS["blanky"]), name
    except:
        return CHARACTERS["blanky"], "blanky"

# ─── Draw Character ───
# 11 completely different character shapes — each looks like a real, unique animal!
def draw_character(canvas, cx, cy, char, mood, blinking, sleeping, auto):
    bc = char["body"]
    oc = char["outline"]
    ie = char["ear"]
    ck = char["cheek"]
    shape = char["shape"]
    eo = 3 if auto == "look_around" else 0  # eye offset for look-around
    t = time.time()  # for animations

    # Helper: draw eyes based on mood/state
    def draw_eyes(eye_w, eye_h, pupil_size, ec="#1a1a2e"):
        if sleeping:
            canvas.create_line(cx - eye_w - 4, cy - 33, cx - 4, cy - 31, fill="white", width=2)
            canvas.create_line(cx + 4, cy - 31, cx + eye_w + 4, cy - 33, fill="white", width=2)
        elif blinking:
            canvas.create_line(cx - eye_w - 4, cy - 34, cx - 4, cy - 34, fill="white", width=2)
            canvas.create_line(cx + 4, cy - 34, cx + eye_w + 4, cy - 34, fill="white", width=2)
        elif mood in ("happy", "love", "excited"):
            canvas.create_arc(cx - eye_w - 6, cy - 42, cx - 2, cy - 28, start=0, extent=-180, fill="white", outline="")
            canvas.create_arc(cx + 2, cy - 42, cx + eye_w + 6, cy - 28, start=0, extent=-180, fill="white", outline="")
            canvas.create_oval(cx - eye_w - 2, cy - 38, cx - 4, cy - 33, fill=ec)
            canvas.create_oval(cx + 4, cy - 38, cx + eye_w + 2, cy - 33, fill=ec)
        else:
            canvas.create_oval(cx - eye_w - 6, cy - 42, cx - 2, cy - 28, fill="white", outline="")
            canvas.create_oval(cx + 2, cy - 42, cx + eye_w + 6, cy - 28, fill="white", outline="")
            px = random.choice([-2, 2]) if auto == "look_around" else 0
            canvas.create_oval(cx - eye_w, cy - 38, cx - 6 + px, cy - 33, fill=ec)
            canvas.create_oval(cx + 6 + px, cy - 38, cx + eye_w, cy - 33, fill=ec)

    # Helper: draw mouth based on mood
    def draw_mouth(w=10, y_off=0):
        my = cy - 20 + y_off
        if mood in ("happy", "love"):
            canvas.create_arc(cx - w, my - 5, cx + w, my + 5, start=0, extent=-180, outline=oc, width=2)
        elif mood == "sad":
            canvas.create_arc(cx - w, my + 5, cx + w, my - 5, start=0, extent=180, outline=oc, width=2)
        elif sleeping:
            canvas.create_line(cx - 5, my, cx + 5, my, fill=oc, width=2)
        elif auto == "yawn":
            canvas.create_oval(cx - 6, my - 4, cx + 6, my + 4, fill=oc)
        else:
            canvas.create_line(cx - 5, my, cx, my - 2, fill=oc, width=1)
            canvas.create_line(cx, my - 2, cx + 5, my, fill=oc, width=1)

    # ═══════════════════════════════════════════════════════════
    #  🐱 CAT — pointy triangle ears, whiskers, slim body, curly tail
    # ═══════════════════════════════════════════════════════════
    if shape == "cat":
        # Pointy triangle ears with inner ear
        canvas.create_polygon(cx - 28 + eo, cy - 50, cx - 18 + eo, cy - 78, cx - 8 + eo, cy - 50, fill=bc, outline=oc, width=2)
        canvas.create_polygon(cx + 8 + eo, cy - 50, cx + 18 + eo, cy - 78, cx + 28 + eo, cy - 50, fill=bc, outline=oc, width=2)
        canvas.create_polygon(cx - 24 + eo, cy - 48, cx - 18 + eo, cy - 67, cx - 12 + eo, cy - 48, fill=ie)
        canvas.create_polygon(cx + 12 + eo, cy - 48, cx + 18 + eo, cy - 67, cx + 24 + eo, cy - 48, fill=ie)
        # Head
        canvas.create_oval(cx - 30, cy - 55, cx + 30, cy - 5, fill=bc, outline=oc, width=2)
        # Stripes
        if char.get("stripes"):
            for i in range(-2, 3):
                canvas.create_line(cx + i * 10 - 2, cy - 50, cx + i * 10 + 2, cy - 35, fill=oc, width=1)
        # Eyes
        ec = char.get("eye", "#1a1a2e")
        draw_eyes(5, 7, 2, ec)
        # Nose — triangle
        canvas.create_polygon(cx - 4, cy - 26, cx + 4, cy - 26, cx, cy - 22, fill="#c7d2fe")
        # Whiskers
        for wy in [-22, -20]:
            canvas.create_line(cx - 15, wy, cx - 30, wy - 2, fill=oc, width=1)
            canvas.create_line(cx + 15, wy, cx + 30, wy - 2, fill=oc, width=1)
        # Mouth
        draw_mouth()
        # Cheeks
        canvas.create_oval(cx - 25, cy - 30, cx - 15, cy - 22, fill=ck, outline="")
        canvas.create_oval(cx + 15, cy - 30, cx + 25, cy - 22, fill=ck, outline="")
        # Body — slim oval
        canvas.create_oval(cx - 30, cy - 20, cx + 30, cy + 35, fill=bc, outline=oc, width=2)
        # Paws
        canvas.create_oval(cx - 28, cy + 25, cx - 12, cy + 38, fill=bc, outline=oc)
        canvas.create_oval(cx + 12, cy + 25, cx + 28, cy + 38, fill=bc, outline=oc)
        # Tail — curly wagging tail
        ws = 6 if mood in ("happy", "love", "excited") else 2
        for i in range(25):
            tx = cx + 30 + i * 1.5
            ty = cy + 10 + math.sin(t * ws + i * 0.4) * 10 - i * 0.8
            canvas.create_oval(tx - 2, ty - 2, tx + 2, ty + 2, fill=bc, outline="")

    # ═══════════════════════════════════════════════════════════
    #  🐶 DOG — floppy ears, big nose, tongue, stubby body
    # ═══════════════════════════════════════════════════════════
    elif shape == "dog":
        # Floppy droopy ears
        canvas.create_oval(cx - 40 + eo, cy - 48, cx - 16 + eo, cy - 12, fill=bc, outline=oc, width=2)
        canvas.create_oval(cx + 16 + eo, cy - 48, cx + 40 + eo, cy - 12, fill=bc, outline=oc, width=2)
        # Head — wider
        canvas.create_oval(cx - 32, cy - 55, cx + 32, cy - 2, fill=bc, outline=oc, width=2)
        # Eyes
        draw_eyes(5, 7, 2)
        # Nose — big triangle
        canvas.create_polygon(cx - 6, cy - 26, cx + 6, cy - 26, cx, cy - 18, fill="#1a1a2e")
        # Mouth
        draw_mouth(12)
        if char.get("tongue") and mood in ("happy", "love", "excited"):
            canvas.create_oval(cx - 4, cy - 13, cx + 4, cy - 4, fill="#ef4444", outline="")
        # Beard
        if char.get("beard"):
            canvas.create_line(cx - 10, cy - 18, cx - 16, cy - 8, fill=oc, width=1)
            canvas.create_line(cx + 10, cy - 18, cx + 16, cy - 8, fill=oc, width=1)
        # Cheeks
        canvas.create_oval(cx - 26, cy - 30, cx - 16, cy - 22, fill=ck, outline="")
        canvas.create_oval(cx + 16, cy - 30, cx + 26, cy - 22, fill=ck, outline="")
        # Body — wider, chunky
        canvas.create_oval(cx - 38, cy - 18, cx + 38, cy + 38, fill=bc, outline=oc, width=2)
        # Stubby paws
        canvas.create_oval(cx - 32, cy + 28, cx - 14, cy + 42, fill=bc, outline=oc)
        canvas.create_oval(cx + 14, cy + 28, cx + 32, cy + 42, fill=bc, outline=oc)
        # Tail — wagging
        ws = 8 if mood in ("happy", "love", "excited") else 2
        tail_x = cx + 38
        tail_y = cy + 15
        for i in range(4):
            tx = tail_x + 5 + i * 4
            ty = tail_y + math.sin(t * ws + i * 0.5) * (6 + i * 2) - i * 3
            canvas.create_oval(tx - 3, ty - 3, tx + 3, ty + 3, fill=bc, outline=oc)

    # ═══════════════════════════════════════════════════════════
    #  🐰 BUNNY — long floppy ears, cotton tail, pink belly
    # ═══════════════════════════════════════════════════════════
    elif shape == "bunny":
        # Long floppy ears (tall!)
        ear_wave = math.sin(t * 2) * 3
        canvas.create_oval(cx - 22 + eo, cy - 90 + ear_wave, cx - 8 + eo, cy - 48, fill=bc, outline=oc, width=2)
        canvas.create_oval(cx + 8 + eo, cy - 90 - ear_wave, cx + 22 + eo, cy - 48, fill=bc, outline=oc, width=2)
        # Inner ear
        canvas.create_oval(cx - 18 + eo, cy - 82 + ear_wave, cx - 12 + eo, cy - 52, fill="#f9a8d4", outline="")
        canvas.create_oval(cx + 12 + eo, cy - 82 - ear_wave, cx + 18 + eo, cy - 52, fill="#f9a8d4", outline="")
        # Head
        canvas.create_oval(cx - 28, cy - 55, cx + 28, cy - 5, fill=bc, outline=oc, width=2)
        # Eyes — big round
        ec = char.get("eye", "#1a1a2e")
        draw_eyes(6, 8, 3, ec)
        # Nose — tiny triangle
        canvas.create_polygon(cx - 3, cy - 24, cx + 3, cy - 24, cx, cy - 20, fill="#f472b6")
        # Mouth — w shape
        if mood in ("happy", "love"):
            canvas.create_arc(cx - 8, cy - 22, cx, cy - 16, start=0, extent=-180, outline=oc, width=1)
            canvas.create_arc(cx, cy - 22, cx + 8, cy - 16, start=0, extent=-180, outline=oc, width=1)
        else:
            draw_mouth(6)
        # Cheeks — pink
        canvas.create_oval(cx - 24, cy - 30, cx - 14, cy - 22, fill="#fbcfe8", outline="")
        canvas.create_oval(cx + 14, cy - 30, cx + 24, cy - 22, fill="#fbcfe8", outline="")
        # Body — round
        canvas.create_oval(cx - 30, cy - 18, cx + 30, cy + 35, fill=bc, outline=oc, width=2)
        # Belly patch
        belly = char.get("belly", "#fdf2f8")
        canvas.create_oval(cx - 18, cy - 8, cx + 18, cy + 25, fill=belly, outline="")
        # Paws
        canvas.create_oval(cx - 25, cy + 25, cx - 10, cy + 38, fill=bc, outline=oc)
        canvas.create_oval(cx + 10, cy + 25, cx + 25, cy + 38, fill=bc, outline=oc)
        # Cotton tail — white fluffy ball
        canvas.create_oval(cx + 28, cy + 8, cx + 42, cy + 22, fill="white", outline="#e5e7eb")

    # ═══════════════════════════════════════════════════════════
    #  🐦 BIRD — beak, wings, crest, feather tail
    # ═══════════════════════════════════════════════════════════
    elif shape == "bird":
        beak_c = char.get("beak_color", "#f97316")
        # Crest feathers on top
        for i in range(-1, 2):
            canvas.create_polygon(cx + i * 8 + eo, cy - 55, cx + i * 10 + eo, cy - 75, cx + i * 12 + eo, cy - 55, fill="#fef08a", outline="#ca8a04")
        # Head
        canvas.create_oval(cx - 25, cy - 55, cx + 25, cy - 10, fill=bc, outline=oc, width=2)
        # Eyes
        ec = char.get("eye", "#1a1a2e")
        draw_eyes(5, 7, 2, ec)
        # Beak — triangle
        canvas.create_polygon(cx - 4, cy - 26, cx + 4, cy - 26, cx + 12, cy - 22, fill=beak_c, outline="")
        canvas.create_polygon(cx - 4, cy - 24, cx + 4, cy - 24, cx + 10, cy - 20, fill="#ea580c", outline="")
        # Cheeks
        canvas.create_oval(cx - 22, cy - 28, cx - 12, cy - 20, fill="#fef9c3", outline="")
        canvas.create_oval(cx + 8, cy - 28, cx + 18, cy - 20, fill="#fef9c3", outline="")
        # Body — round
        canvas.create_oval(cx - 28, cy - 15, cx + 28, cy + 32, fill=bc, outline=oc, width=2)
        # Belly
        belly = char.get("belly", "#fefce8")
        canvas.create_oval(cx - 16, cy - 5, cx + 16, cy + 22, fill=belly, outline="")
        # Wings
        wing_angle = math.sin(t * 3) * 15 if mood in ("happy", "excited") else 5
        canvas.create_polygon(cx - 28, cy - 5, cx - 45 - wing_angle, cy + 5, cx - 28, cy + 18, fill="#facc15", outline="#ca8a04", width=2)
        canvas.create_polygon(cx + 28, cy - 5, cx + 45 + wing_angle, cy + 5, cx + 28, cy + 18, fill="#facc15", outline="#ca8a04", width=2)
        # Feet
        canvas.create_line(cx - 10, cy + 32, cx - 15, cy + 42, fill=beak_c, width=2)
        canvas.create_line(cx + 10, cy + 32, cx + 15, cy + 42, fill=beak_c, width=2)
        # Tail feathers
        for i in range(3):
            canvas.create_polygon(cx - 5 + i * 8, cy + 28, cx - 10 + i * 8, cy + 48, cx + i * 8, cy + 48, fill="#facc15", outline="#ca8a04")

    # ═══════════════════════════════════════════════════════════
    #  🐹 HAMSTER — round cheeks, tiny ears, chubby body
    # ═══════════════════════════════════════════════════════════
    elif shape == "hamster":
        # Tiny round ears
        canvas.create_oval(cx - 25 + eo, cy - 58, cx - 10 + eo, cy - 45, fill=bc, outline=oc, width=2)
        canvas.create_oval(cx + 10 + eo, cy - 58, cx + 25 + eo, cy - 45, fill=bc, outline=oc, width=2)
        canvas.create_oval(cx - 22 + eo, cy - 55, cx - 13 + eo, cy - 48, fill="#fed7aa", outline="")
        canvas.create_oval(cx + 13 + eo, cy - 55, cx + 22 + eo, cy - 48, fill="#fed7aa", outline="")
        # Head — very round
        canvas.create_oval(cx - 30, cy - 55, cx + 30, cy - 2, fill=bc, outline=oc, width=2)
        # Eyes — big and round
        draw_eyes(5, 7, 2)
        # Nose — tiny dot
        canvas.create_oval(cx - 2, cy - 22, cx + 2, cy - 18, fill="#c2410c")
        # Mouth
        draw_mouth(8)
        # BIG CHEEKS — hamster signature!
        canvas.create_oval(cx - 30, cy - 32, cx - 12, cy - 18, fill="#fff7ed", outline="")
        canvas.create_oval(cx + 12, cy - 32, cx + 30, cy - 18, fill="#fff7ed", outline="")
        # Body — very round & chubby
        canvas.create_oval(cx - 35, cy - 12, cx + 35, cy + 40, fill=bc, outline=oc, width=2)
        # Belly
        belly = char.get("belly", "#ffedd5")
        canvas.create_oval(cx - 20, cy - 2, cx + 20, cy + 30, fill=belly, outline="")
        # Tiny paws holding food
        canvas.create_oval(cx - 22, cy + 28, cx - 8, cy + 40, fill=bc, outline=oc)
        canvas.create_oval(cx + 8, cy + 28, cx + 22, cy + 40, fill=bc, outline=oc)
        # Seeds in paws
        canvas.create_oval(cx - 16, cy + 30, cx - 12, cy + 34, fill="#854d0e", outline="")
        canvas.create_oval(cx + 12, cy + 30, cx + 16, cy + 34, fill="#854d0e", outline="")

    # ═══════════════════════════════════════════════════════════
    #  🐲 DRAGON — horns, wings, fire breath, spiked tail
    # ═══════════════════════════════════════════════════════════
    elif shape == "dragon":
        horn_c = char.get("horn", "#fbbf24")
        # Horns
        canvas.create_polygon(cx - 18 + eo, cy - 52, cx - 25 + eo, cy - 78, cx - 10 + eo, cy - 55, fill=horn_c, outline="#b45309")
        canvas.create_polygon(cx + 10 + eo, cy - 55, cx + 25 + eo, cy - 78, cx + 18 + eo, cy - 52, fill=horn_c, outline="#b45309")
        # Head
        canvas.create_oval(cx - 30, cy - 55, cx + 30, cy - 5, fill=bc, outline=oc, width=2)
        # Spikes on head
        for i in range(-2, 3):
            canvas.create_polygon(cx + i * 10 - 3, cy - 50, cx + i * 10, cy - 62, cx + i * 10 + 3, cy - 50, fill="#fbbf24", outline="")
        # Eyes
        ec = char.get("eye", "#fbbf24")
        draw_eyes(5, 7, 2, ec)
        # Nose — nostrils
        canvas.create_oval(cx - 6, cy - 26, cx - 2, cy - 22, fill="#1a1a2e")
        canvas.create_oval(cx + 2, cy - 26, cx + 6, cy - 22, fill="#1a1a2e")
        # Fire breath when happy
        if mood in ("happy", "excited"):
            for i in range(5):
                fx = cx + 8 + i * 5
                fy = cy - 22 + math.sin(t * 8 + i) * 3
                colors = ["#ef4444", "#f97316", "#fbbf24", "#fde047", "#fef9c3"]
                canvas.create_oval(fx - 3, fy - 3, fx + 3, fy + 3, fill=colors[i % 5], outline="")
        else:
            draw_mouth(8)
        # Cheeks
        canvas.create_oval(cx - 25, cy - 30, cx - 15, cy - 22, fill="#fca5a5", outline="")
        canvas.create_oval(cx + 15, cy - 30, cx + 25, cy - 22, fill="#fca5a5", outline="")
        # Body
        canvas.create_oval(cx - 35, cy - 15, cx + 35, cy + 38, fill=bc, outline=oc, width=2)
        # Belly
        belly = char.get("belly", "#fde047")
        canvas.create_oval(cx - 20, cy - 5, cx + 20, cy + 28, fill=belly, outline="")
        # Wings
        wing_flap = math.sin(t * 4) * 12
        canvas.create_polygon(cx - 35, cy - 5, cx - 60, cy - 30 - wing_flap, cx - 50, cy + 5, fill="#dc2626", outline="#991b1b", width=1)
        canvas.create_polygon(cx + 35, cy - 5, cx + 60, cy - 30 - wing_flap, cx + 50, cy + 5, fill="#dc2626", outline="#991b1b", width=1)
        # Spiked tail
        for i in range(8):
            tx = cx + 35 + i * 5
            ty = cy + 15 + math.sin(t * 3 + i * 0.5) * 5 - i * 2
            canvas.create_oval(tx - 3, ty - 3, tx + 3, ty + 3, fill=bc, outline=oc)
            # Spike on top
            if i % 2 == 0:
                canvas.create_polygon(tx - 2, ty - 3, tx, ty - 10, tx + 2, ty - 3, fill="#fbbf24", outline="")

    # ═══════════════════════════════════════════════════════════
    #  🦊 FOX — pointy ears, big bushy tail, white chest
    # ═══════════════════════════════════════════════════════════
    elif shape == "fox":
        # Pointy tall ears
        canvas.create_polygon(cx - 26 + eo, cy - 48, cx - 18 + eo, cy - 80, cx - 6 + eo, cy - 48, fill=bc, outline=oc, width=2)
        canvas.create_polygon(cx + 6 + eo, cy - 48, cx + 18 + eo, cy - 80, cx + 26 + eo, cy - 48, fill=bc, outline=oc, width=2)
        # Inner ear
        canvas.create_polygon(cx - 22 + eo, cy - 50, cx - 18 + eo, cy - 70, cx - 10 + eo, cy - 50, fill="white", outline="")
        canvas.create_polygon(cx + 10 + eo, cy - 50, cx + 18 + eo, cy - 70, cx + 22 + eo, cy - 50, fill="white", outline="")
        # Head
        canvas.create_oval(cx - 30, cy - 55, cx + 30, cy - 5, fill=bc, outline=oc, width=2)
        # Eyes — sly/smart
        draw_eyes(5, 7, 2)
        # Nose
        canvas.create_oval(cx - 3, cy - 24, cx + 3, cy - 20, fill="#1a1a2e")
        # Mouth
        draw_mouth()
        # Cheeks
        canvas.create_oval(cx - 25, cy - 30, cx - 15, cy - 22, fill="white", outline="")
        canvas.create_oval(cx + 15, cy - 30, cx + 25, cy - 22, fill="white", outline="")
        # Body
        canvas.create_oval(cx - 32, cy - 15, cx + 32, cy + 35, fill=bc, outline=oc, width=2)
        # White chest/belly
        belly = char.get("belly", "#fef3c7")
        canvas.create_oval(cx - 18, cy - 5, cx + 18, cy + 25, fill=belly, outline="")
        # Paws
        canvas.create_oval(cx - 28, cy + 25, cx - 12, cy + 38, fill=bc, outline=oc)
        canvas.create_oval(cx + 12, cy + 25, cx + 28, cy + 38, fill=bc, outline=oc)
        # BIG BUSHY TAIL
        for i in range(15):
            tx = cx + 32 + i * 3
            ty = cy + 10 + math.sin(t * 3 + i * 0.3) * 8 - i * 1.5
            size = 4 + i * 0.5
            canvas.create_oval(tx - size, ty - size, tx + size, ty + size, fill=bc, outline="")
        # White tail tip
        canvas.create_oval(cx + 72, cy - 8, cx + 82, cy + 2, fill="white", outline="")

    # ═══════════════════════════════════════════════════════════
    #  🤖 ROBOT — square head, antenna, screen face, mechanical
    # ═══════════════════════════════════════════════════════════
    elif shape == "robot":
        # Antenna
        canvas.create_line(cx, cy - 55, cx, cy - 78, fill=oc, width=2)
        canvas.create_oval(cx - 5, cy - 82, cx + 5, cy - 72, fill="#fbbf24", outline="#f59e0b")
        # Antenna light blinks
        if int(t * 3) % 2 == 0:
            canvas.create_oval(cx - 3, cy - 80, cx + 3, cy - 74, fill="#ef4444", outline="")
        # Head — square/rounded rect
        canvas.create_rectangle(cx - 30, cy - 55, cx + 30, cy - 5, fill=bc, outline=oc, width=2)
        # Bolts
        canvas.create_oval(cx - 28, cy - 53, cx - 24, cy - 49, fill="#fbbf24", outline="")
        canvas.create_oval(cx + 24, cy - 53, cx + 28, cy - 49, fill="#fbbf24", outline="")
        canvas.create_oval(cx - 28, cy - 11, cx - 24, cy - 7, fill="#fbbf24", outline="")
        canvas.create_oval(cx + 24, cy - 11, cx + 28, cy - 7, fill="#fbbf24", outline="")
        # Screen face
        canvas.create_rectangle(cx - 22, cy - 48, cx + 22, cy - 12, fill="#0f172a", outline="#334155")
        # Eyes — digital
        if sleeping:
            canvas.create_text(cx - 10, cy - 32, text="_ _", fill="#4ade80", font=("Courier", 10))
            canvas.create_text(cx + 10, cy - 32, text="_ _", fill="#4ade80", font=("Courier", 10))
        elif mood in ("happy", "love", "excited"):
            canvas.create_text(cx - 10, cy - 32, text="^ ^", fill="#4ade80", font=("Courier", 10))
        else:
            canvas.create_text(cx - 10, cy - 32, text="o o", fill="#4ade80", font=("Courier", 10))
        # Mouth — digital line
        canvas.create_text(cx, cy - 22, text="---", fill="#4ade80", font=("Courier", 8))
        # Cheeks
        canvas.create_oval(cx - 25, cy - 28, cx - 18, cy - 22, fill="#c4b5fd", outline="")
        canvas.create_oval(cx + 18, cy - 28, cx + 25, cy - 22, fill="#c4b5fd", outline="")
        # Body — rectangular
        canvas.create_rectangle(cx - 30, cy - 2, cx + 30, cy + 38, fill=bc, outline=oc, width=2)
        # Chest panel
        canvas.create_rectangle(cx - 16, cy + 5, cx + 16, cy + 30, fill="#0f172a", outline="#334155")
        canvas.create_oval(cx - 4, cy + 12, cx + 4, cy + 20, fill="#22c55e", outline="")
        canvas.create_rectangle(cx - 8, cy + 22, cx + 8, cy + 26, fill="#ef4444", outline="")
        # Arms
        canvas.create_rectangle(cx - 42, cy, cx - 30, cy + 25, fill=bc, outline=oc, width=2)
        canvas.create_rectangle(cx + 30, cy, cx + 42, cy + 25, fill=bc, outline=oc, width=2)
        # Hands
        canvas.create_oval(cx - 45, cy + 22, cx - 28, cy + 34, fill="#fbbf24", outline="")
        canvas.create_oval(cx + 28, cy + 22, cx + 45, cy + 34, fill="#fbbf24", outline="")
        # Feet
        canvas.create_rectangle(cx - 25, cy + 35, cx - 10, cy + 45, fill=oc, outline="")
        canvas.create_rectangle(cx + 10, cy + 35, cx + 25, cy + 45, fill=oc, outline="")

    # ═══════════════════════════════════════════════════════════
    #  🐧 PENGUIN — black & white, orange beak/feet, flipper wings
    # ═══════════════════════════════════════════════════════════
    elif shape == "penguin":
        beak_c = char.get("beak_color", "#f97316")
        # No ears — smooth head
        canvas.create_oval(cx - 28, cy - 55, cx + 28, cy - 8, fill=bc, outline=oc, width=2)
        # Eyes
        draw_eyes(5, 7, 2)
        # Beak — orange triangle
        canvas.create_polygon(cx - 5, cy - 24, cx + 5, cy - 24, cx, cy - 18, fill=beak_c, outline="#c2410c", width=1)
        # Cheeks
        canvas.create_oval(cx - 24, cy - 30, cx - 14, cy - 22, fill="#cbd5e1", outline="")
        canvas.create_oval(cx + 14, cy - 30, cx + 24, cy - 22, fill="#cbd5e1", outline="")
        # Body — oval
        canvas.create_oval(cx - 32, cy - 12, cx + 32, cy + 38, fill=bc, outline=oc, width=2)
        # White belly patch
        belly = char.get("belly", "#f8fafc")
        canvas.create_oval(cx - 20, cy - 5, cx + 20, cy + 30, fill=belly, outline="")
        # Flipper wings
        flip_angle = math.sin(t * 2) * 8 if mood in ("happy", "excited") else 0
        canvas.create_polygon(cx - 32, cy - 5, cx - 45 - flip_angle, cy + 15, cx - 32, cy + 25, fill=bc, outline=oc, width=1)
        canvas.create_polygon(cx + 32, cy - 5, cx + 45 + flip_angle, cy + 15, cx + 32, cy + 25, fill=bc, outline=oc, width=1)
        # Feet — orange
        canvas.create_oval(cx - 22, cy + 35, cx - 5, cy + 44, fill=beak_c, outline="#c2410c")
        canvas.create_oval(cx + 5, cy + 35, cx + 22, cy + 44, fill=beak_c, outline="#c2410c")

    # ═══════════════════════════════════════════════════════════
    #  🐻 BEAR — round ears, big nose, chunky body, stubby limbs
    # ═══════════════════════════════════════════════════════════
    elif shape == "bear":
        # Round ears
        canvas.create_oval(cx - 30 + eo, cy - 68, cx - 10 + eo, cy - 48, fill=bc, outline=oc, width=2)
        canvas.create_oval(cx + 10 + eo, cy - 68, cx + 30 + eo, cy - 48, fill=bc, outline=oc, width=2)
        # Inner ear
        canvas.create_oval(cx - 26 + eo, cy - 64, cx - 14 + eo, cy - 52, fill="#d97706", outline="")
        canvas.create_oval(cx + 14 + eo, cy - 64, cx + 26 + eo, cy - 52, fill="#d97706", outline="")
        # Head — big round
        canvas.create_oval(cx - 32, cy - 55, cx + 32, cy - 2, fill=bc, outline=oc, width=2)
        # Muzzle — lighter
        canvas.create_oval(cx - 15, cy - 28, cx + 15, cy - 10, fill="#d97706", outline="")
        # Eyes
        draw_eyes(5, 7, 2)
        # Nose — big round
        canvas.create_oval(cx - 5, cy - 24, cx + 5, cy - 18, fill="#1a1a2e")
        # Mouth
        draw_mouth(10, 2)
        # Cheeks
        canvas.create_oval(cx - 26, cy - 30, cx - 16, cy - 22, fill="#fef3c7", outline="")
        canvas.create_oval(cx + 16, cy - 30, cx + 26, cy - 22, fill="#fef3c7", outline="")
        # Body — big & chunky
        canvas.create_oval(cx - 38, cy - 8, cx + 38, cy + 42, fill=bc, outline=oc, width=2)
        # Belly
        belly = char.get("belly", "#d97706")
        canvas.create_oval(cx - 22, cy + 2, cx + 22, cy + 32, fill=belly, outline="")
        # Stubby arms
        canvas.create_oval(cx - 45, cy + 2, cx - 30, cy + 25, fill=bc, outline=oc, width=2)
        canvas.create_oval(cx + 30, cy + 2, cx + 45, cy + 25, fill=bc, outline=oc, width=2)
        # Stubby legs
        canvas.create_oval(cx - 30, cy + 35, cx - 10, cy + 48, fill=bc, outline=oc)
        canvas.create_oval(cx + 10, cy + 35, cx + 30, cy + 48, fill=bc, outline=oc)
        # Paw pads
        canvas.create_oval(cx - 24, cy + 38, cx - 14, cy + 44, fill="#92400e", outline="")
        canvas.create_oval(cx + 14, cy + 38, cx + 24, cy + 44, fill="#92400e", outline="")

    # ═══════════════════════════════════════════════════════════
    #  👽 ALIEN — big eyes, antennae, green skin, three fingers
    # ═══════════════════════════════════════════════════════════
    elif shape == "alien":
        # Antennae
        ant_wave = math.sin(t * 3) * 5
        canvas.create_line(cx - 10, cy - 55, cx - 15 + ant_wave, cy - 80, fill=bc, width=2)
        canvas.create_line(cx + 10, cy - 55, cx + 15 - ant_wave, cy - 80, fill=bc, width=2)
        # Antenna tips — glow
        canvas.create_oval(cx - 18 + ant_wave, cy - 84, cx - 12 + ant_wave, cy - 78, fill="#fbbf24", outline="")
        canvas.create_oval(cx + 12 - ant_wave, cy - 84, cx + 18 - ant_wave, cy - 78, fill="#fbbf24", outline="")
        # Head — inverted egg shape
        canvas.create_oval(cx - 28, cy - 58, cx + 28, cy - 2, fill=bc, outline=oc, width=2)
        # BIG alien eyes
        ec = char.get("eye_color", "#000000")
        canvas.create_oval(cx - 22, cy - 48, cx - 4, cy - 26, fill="white", outline=oc, width=1)
        canvas.create_oval(cx + 4, cy - 48, cx + 22, cy - 26, fill="white", outline=oc, width=1)
        # Pupils
        if sleeping:
            canvas.create_line(cx - 18, cy - 38, cx - 8, cy - 36, fill=ec, width=2)
            canvas.create_line(cx + 8, cy - 36, cx + 18, cy - 38, fill=ec, width=2)
        elif blinking:
            canvas.create_line(cx - 18, cy - 38, cx - 8, cy - 38, fill=ec, width=2)
            canvas.create_line(cx + 8, cy - 38, cx + 18, cy - 38, fill=ec, width=2)
        else:
            px = random.choice([-2, 2]) if auto == "look_around" else 0
            canvas.create_oval(cx - 16 + px, cy - 42, cx - 8 + px, cy - 32, fill=ec)
            canvas.create_oval(cx + 8 + px, cy - 42, cx + 16 + px, cy - 32, fill=ec)
            # Shine
            canvas.create_oval(cx - 14 + px, cy - 40, cx - 12 + px, cy - 38, fill="white", outline="")
            canvas.create_oval(cx + 10 + px, cy - 40, cx + 12 + px, cy - 38, fill="white", outline="")
        # No mouth — mysterious
        # Cheeks
        canvas.create_oval(cx - 24, cy - 26, cx - 14, cy - 18, fill="#bbf7d0", outline="")
        canvas.create_oval(cx + 14, cy - 26, cx + 24, cy - 18, fill="#bbf7d0", outline="")
        # Body — slim
        canvas.create_oval(cx - 22, cy - 5, cx + 22, cy + 35, fill=bc, outline=oc, width=2)
        # Belly emblem
        canvas.create_text(cx, cy + 15, text="★", fill="#fbbf24", font=("Segoe UI", 14))
        # Arms — thin
        canvas.create_line(cx - 22, cy + 5, cx - 40, cy + 20, fill=bc, width=3)
        canvas.create_line(cx + 22, cy + 5, cx + 40, cy + 20, fill=bc, width=3)
        # Three-fingered hands
        for angle in [-20, 0, 20]:
            rad = math.radians(angle)
            hx, hy = cx - 40 + int(8 * math.sin(rad)), cy + 20 + int(8 * math.cos(rad))
            canvas.create_oval(hx - 2, hy - 2, hx + 2, hy + 2, fill=bc, outline="")
            hx2, hy2 = cx + 40 + int(8 * math.sin(rad)), cy + 20 + int(8 * math.cos(rad))
            canvas.create_oval(hx2 - 2, hy2 - 2, hx2 + 2, hy2 + 2, fill=bc, outline="")
        # Legs
        canvas.create_oval(cx - 18, cy + 32, cx - 5, cy + 44, fill=bc, outline=oc)
        canvas.create_oval(cx + 5, cy + 32, cx + 18, cy + 44, fill=bc, outline=oc)

    # ═══════════════════════════════════════════════════════════
    #  🐵 MONKEY — round ears, big grin, curling tail, human-like
    # ═══════════════════════════════════════════════════════════
    elif shape == "monkey":
        # Round ears
        canvas.create_oval(cx - 28 + eo, cy - 52, cx - 14 + eo, cy - 40, fill=bc, outline=oc, width=2)
        canvas.create_oval(cx + 14 + eo, cy - 52, cx + 28 + eo, cy - 40, fill=bc, outline=oc, width=2)
        canvas.create_oval(cx - 25 + eo, cy - 50, cx - 17 + eo, cy - 43, fill=ie, outline="")
        canvas.create_oval(cx + 17 + eo, cy - 50, cx + 25 + eo, cy - 43, fill=ie, outline="")
        # Head — round
        canvas.create_oval(cx - 28, cy - 55, cx + 28, cy - 2, fill=bc, outline=oc, width=2)
        # Face patch — lighter
        canvas.create_oval(cx - 18, cy - 40, cx + 18, cy - 15, fill="#D4A853", outline="")
        # Eyes
        draw_eyes(5, 7, 2)
        # Big wide grin
        if mood in ("happy", "love", "excited"):
            canvas.create_arc(cx - 10, cy - 18, cx + 10, cy - 8, start=0, extent=-180, outline=oc, width=2)
            canvas.create_oval(cx - 2, cy - 16, cx + 2, cy - 12, fill="#E53935", outline="")  # tongue
        elif mood == "sad":
            canvas.create_arc(cx - 8, cy - 12, cx + 8, cy - 2, start=0, extent=180, outline=oc, width=2)
        else:
            canvas.create_line(cx - 6, cy - 14, cx, cy - 16, fill=oc, width=1)
            canvas.create_line(cx, cy - 16, cx + 6, cy - 14, fill=oc, width=1)
        # Cheeks
        canvas.create_oval(cx - 24, cy - 28, cx - 15, cy - 22, fill=ck, outline="")
        canvas.create_oval(cx + 15, cy - 28, cx + 24, cy - 22, fill=ck, outline="")
        # Body
        canvas.create_oval(cx - 28, cy - 8, cx + 28, cy + 38, fill=bc, outline=oc, width=2)
        # Belly
        belly = char.get("belly", "#C4953A")
        canvas.create_oval(cx - 18, cy - 2, cx + 18, cy + 28, fill=belly, outline="")
        # Arms
        canvas.create_line(cx - 28, cy + 5, cx - 45, cy + 25, fill=bc, width=4, capstyle='round')
        canvas.create_line(cx + 28, cy + 5, cx + 45, cy + 25, fill=bc, width=4, capstyle='round')
        # Hands
        canvas.create_oval(cx - 47, cy + 22, cx - 42, cy + 28, fill=bc, outline=oc)
        canvas.create_oval(cx + 42, cy + 22, cx + 47, cy + 28, fill=bc, outline=oc)
        # Legs
        canvas.create_oval(cx - 22, cy + 32, cx - 8, cy + 46, fill=bc, outline=oc)
        canvas.create_oval(cx + 8, cy + 32, cx + 22, cy + 46, fill=bc, outline=oc)
        # Curling tail
        for i in range(20):
            tx = cx + 28 + i * 2
            ty = cy + 20 + math.sin(t * 3 + i * 0.5) * 8 - i * 1.5
            canvas.create_oval(tx - 2, ty - 2, tx + 2, ty + 2, fill=bc, outline="")

    # ═══════════════════════════════════════════════════════════
    #  🐷 PIG — round snout, floppy ears, chubby body, curly tail
    # ═══════════════════════════════════════════════════════════
    elif shape == "pig":
        # Floppy ears
        canvas.create_oval(cx - 35 + eo, cy - 48, cx - 12 + eo, cy - 22, fill=bc, outline=oc, width=2)
        canvas.create_oval(cx + 12 + eo, cy - 48, cx + 35 + eo, cy - 22, fill=bc, outline=oc, width=2)
        canvas.create_oval(cx - 32 + eo, cy - 46, cx - 15 + eo, cy - 25, fill="#FCE4EC", outline="")
        canvas.create_oval(cx + 15 + eo, cy - 46, cx + 32 + eo, cy - 25, fill="#FCE4EC", outline="")
        # Head — round
        canvas.create_oval(cx - 30, cy - 55, cx + 30, cy - 2, fill=bc, outline=oc, width=2)
        # Snout — big oval
        snout_c = char.get("nose", "#E91E63")
        canvas.create_oval(cx - 14, cy - 26, cx + 14, cy - 14, fill=snout_c, outline="#D81B60")
        # Nostrils
        canvas.create_oval(cx - 8, cy - 22, cx - 3, cy - 18, fill="#880E4F", outline="")
        canvas.create_oval(cx + 3, cy - 22, cx + 8, cy - 18, fill="#880E4F", outline="")
        # Eyes — small
        draw_eyes(4, 6, 2)
        # Mouth
        if mood in ("happy", "love", "excited"):
            canvas.create_arc(cx - 8, cy - 10, cx + 8, cy - 2, start=0, extent=-180, outline=oc, width=2)
        elif mood == "sad":
            canvas.create_arc(cx - 6, cy - 6, cx + 6, cy, start=0, extent=180, outline=oc, width=2)
        else:
            canvas.create_line(cx - 4, cy - 6, cx, cy - 8, fill=oc, width=1)
            canvas.create_line(cx, cy - 8, cx + 4, cy - 6, fill=oc, width=1)
        # Cheeks
        canvas.create_oval(cx - 25, cy - 30, cx - 15, cy - 22, fill=ck, outline="")
        canvas.create_oval(cx + 15, cy - 30, cx + 25, cy - 22, fill=ck, outline="")
        # Body — very chunky
        canvas.create_oval(cx - 35, cy - 8, cx + 35, cy + 40, fill=bc, outline=oc, width=2)
        # Belly
        belly = char.get("belly", "#FCE4EC")
        canvas.create_oval(cx - 22, cy - 2, cx + 22, cy + 30, fill=belly, outline="")
        # Stubby legs
        canvas.create_oval(cx - 28, cy + 32, cx - 12, cy + 46, fill=bc, outline=oc)
        canvas.create_oval(cx + 12, cy + 32, cx + 28, cy + 46, fill=bc, outline=oc)
        # Curly tail
        for i in range(15):
            tx = cx + 35 + i * 2
            ty = cy + 15 + math.sin(t * 3 + i * 0.6) * 6 - i * 1.2
            canvas.create_oval(tx - 2, ty - 2, tx + 2, ty + 2, fill=bc, outline="")

    # ═══════════════════════════════════════════════════════════
    #  🦆 DUCK — flat beak, round body, small wings, webbed feet
    # ═══════════════════════════════════════════════════════════
    elif shape == "duck":
        beak_c = char.get("beak_color", "#FF6F00")
        # Head
        canvas.create_oval(cx - 24, cy - 52, cx + 24, cy - 8, fill=bc, outline=oc, width=2)
        # Eyes
        draw_eyes(4, 6, 2)
        # Beak — flat orange triangle
        canvas.create_polygon(cx - 8, cy - 24, cx + 8, cy - 24, cx + 18, cy - 18, fill=beak_c, outline=oc, width=1)
        canvas.create_polygon(cx - 6, cy - 22, cx + 6, cy - 22, cx + 14, cy - 18, fill="#E65100", outline="")
        # Cheeks
        canvas.create_oval(cx - 20, cy - 28, cx - 12, cy - 22, fill=ck, outline="")
        canvas.create_oval(cx + 8, cy - 28, cx + 16, cy - 22, fill=ck, outline="")
        # Body — round
        canvas.create_oval(cx - 30, cy - 12, cx + 30, cy + 35, fill=bc, outline=oc, width=2)
        # Belly
        belly = char.get("belly", "#FFFDE7")
        canvas.create_oval(cx - 18, cy - 5, cx + 18, cy + 25, fill=belly, outline="")
        # Wings
        wing_flap = math.sin(t * 4) * 8 if mood in ("happy", "excited") else 3
        canvas.create_polygon(cx - 30, cy - 2, cx - 42 + wing_flap, cy + 8, cx - 30, cy + 18, fill=bc, outline=oc, width=1)
        canvas.create_polygon(cx + 30, cy - 2, cx + 42 - wing_flap, cy + 8, cx + 30, cy + 18, fill=bc, outline=oc, width=1)
        # Tail feathers
        for i in range(3):
            canvas.create_polygon(cx + 28, cy + 10, cx + 38, cy + 5 + i * 4, cx + 28, cy + 16, fill=bc, outline=oc)
        # Webbed feet
        canvas.create_line(cx - 14, cy + 34, cx - 18, cy + 44, fill=beak_c, width=2)
        canvas.create_line(cx - 18, cy + 44, cx - 10, cy + 44, fill=beak_c, width=2)
        canvas.create_line(cx + 14, cy + 34, cx + 10, cy + 44, fill=beak_c, width=2)
        canvas.create_line(cx + 10, cy + 44, cx + 18, cy + 44, fill=beak_c, width=2)

    # ═══════════════════════════════════════════════════════════
    #  🐴 HORSE — long face, mane, pointed ears, tall legs, tail
    # ═══════════════════════════════════════════════════════════
    elif shape == "horse":
        mc = char.get("mane_color", "#3E2723")
        # Pointed ears
        canvas.create_polygon(cx - 16 + eo, cy - 52, cx - 12 + eo, cy - 70, cx - 8 + eo, cy - 52, fill=bc, outline=oc, width=2)
        canvas.create_polygon(cx + 8 + eo, cy - 52, cx + 12 + eo, cy - 70, cx + 16 + eo, cy - 52, fill=bc, outline=oc, width=2)
        # Inner ear
        canvas.create_polygon(cx - 14 + eo, cy - 54, cx - 12 + eo, cy - 64, cx - 10 + eo, cy - 54, fill="#D7CCC8", outline="")
        canvas.create_polygon(cx + 10 + eo, cy - 54, cx + 12 + eo, cy - 64, cx + 14 + eo, cy - 54, fill="#D7CCC8", outline="")
        # Head — long oval for horse face
        canvas.create_oval(cx - 20, cy - 52, cx + 20, cy - 2, fill=bc, outline=oc, width=2)
        # Mane — along the neck
        for i in range(-2, 3):
            canvas.create_oval(cx + i * 8, cy - 50, cx + i * 8 + 5, cy - 65, fill=mc, outline="")
        # Eyes
        draw_eyes(4, 6, 2)
        # Nose — oval on muzzle
        canvas.create_oval(cx - 6, cy - 22, cx + 6, cy - 14, fill="#4E342E", outline="")
        # Nostrils
        canvas.create_oval(cx - 4, cy - 20, cx - 1, cy - 17, fill="#1a1a2e", outline="")
        canvas.create_oval(cx + 1, cy - 20, cx + 4, cy - 17, fill="#1a1a2e", outline="")
        # Mouth
        draw_mouth(8)
        # Cheeks
        canvas.create_oval(cx - 18, cy - 28, cx - 10, cy - 22, fill=ck, outline="")
        canvas.create_oval(cx + 10, cy - 28, cx + 18, cy - 22, fill=ck, outline="")
        # Neck
        canvas.create_rectangle(cx - 15, cy - 10, cx + 15, cy + 8, fill=bc, outline="")
        # Body
        canvas.create_oval(cx - 30, cy - 5, cx + 30, cy + 35, fill=bc, outline=oc, width=2)
        # Belly
        belly = char.get("belly", "#BCAAA4")
        canvas.create_oval(cx - 18, cy + 2, cx + 18, cy + 25, fill=belly, outline="")
        # Legs — long
        canvas.create_rectangle(cx - 25, cy + 30, cx - 14, cy + 48, fill=bc, outline=oc, width=1)
        canvas.create_rectangle(cx + 14, cy + 30, cx + 25, cy + 48, fill=bc, outline=oc, width=1)
        # Hooves
        canvas.create_rectangle(cx - 25, cy + 44, cx - 14, cy + 48, fill="#3E2723", outline="")
        canvas.create_rectangle(cx + 14, cy + 44, cx + 25, cy + 48, fill="#3E2723", outline="")
        # Tail
        for i in range(8):
            tx = cx - 30 - i * 3
            ty = cy + 10 + math.sin(t * 2 + i * 0.3) * 5 - i * 0.5
            canvas.create_oval(tx - 2, ty - 2, tx + 2, ty + 2, fill=mc, outline="")

    # ═══════════════════════════════════════════════════════════
    #  🐍 SNAKE — long winding body, forked tongue, no legs
    # ═══════════════════════════════════════════════════════════
    elif shape == "snake":
        tc = char.get("tongue_color", "#E53935")
        # Head — oval
        canvas.create_oval(cx - 18, cy - 48, cx + 18, cy - 8, fill=bc, outline=oc, width=2)
        # Eyes — big
        if sleeping:
            canvas.create_line(cx - 10, cy - 30, cx - 4, cy - 30, fill=oc, width=2)
            canvas.create_line(cx + 4, cy - 30, cx + 10, cy - 30, fill=oc, width=2)
        elif blinking:
            canvas.create_line(cx - 10, cy - 32, cx - 4, cy - 32, fill=oc, width=2)
            canvas.create_line(cx + 4, cy - 32, cx + 10, cy - 32, fill=oc, width=2)
        elif mood in ("happy", "love", "excited"):
            canvas.create_arc(cx - 12, cy - 38, cx - 2, cy - 26, start=0, extent=-180, fill="white", outline="")
            canvas.create_arc(cx + 2, cy - 38, cx + 12, cy - 26, start=0, extent=-180, fill="white", outline="")
        else:
            canvas.create_oval(cx - 12, cy - 38, cx - 4, cy - 28, fill="white", outline="")
            canvas.create_oval(cx + 4, cy - 38, cx + 12, cy - 28, fill="white", outline="")
        # Pupils — vertical slits
        canvas.create_oval(cx - 9, cy - 34, cx - 7, cy - 32, fill="#1a1a2e", outline="")
        canvas.create_oval(cx + 7, cy - 34, cx + 9, cy - 32, fill="#1a1a2e", outline="")
        # Forked tongue — animated
        if not sleeping:
            tongue_out = math.sin(t * 3) > 0.3  # flickers in/out
            if tongue_out:
                canvas.create_line(cx, cy - 12, cx, cy + 2, fill=tc, width=1)
                canvas.create_line(cx, cy + 2, cx - 3, cy + 6, fill=tc, width=1)
                canvas.create_line(cx, cy + 2, cx + 3, cy + 6, fill=tc, width=1)
        # Cheeks
        canvas.create_oval(cx - 16, cy - 26, cx - 8, cy - 20, fill=ck, outline="")
        canvas.create_oval(cx + 8, cy - 26, cx + 16, cy - 20, fill=ck, outline="")
        # Body — winding coil shape
        body_points = []
        for i in range(20):
            bx = cx + math.sin(i * 0.8 + t * 2) * (20 + i * 2)
            by = cy + 5 + i * 2.5
            body_points.extend([bx, by])
        if body_points:
            canvas.create_polygon(body_points, fill=bc, outline=oc, width=1, smooth=True)
        # Belly pattern along body
        for i in range(0, 20, 2):
            bx = cx + math.sin(i * 0.8 + t * 2) * (15 + i * 1.5)
            by = cy + 7 + i * 2.5
            canvas.create_oval(bx - 3, by - 1, bx + 3, by + 1, fill="#E8F5E9", outline="")

# ═══════════════════════════════════════════════════════════
    #  🐐 GOAT — curved horns, beard, hooves, floppy ears
    # ═══════════════════════════════════════════════════════════
    elif shape == "goat":
        hc = char.get("horn_color", "#8D6E63")
        # Horns — curved
        canvas.create_arc(cx - 22 + eo, cy - 70, cx - 8 + eo, cy - 45, start=180, extent=-120, outline=hc, width=3, style="arc")
        canvas.create_arc(cx + 8 + eo, cy - 70, cx + 22 + eo, cy - 45, start=0, extent=120, outline=hc, width=3, style="arc")
        # Floppy ears
        canvas.create_oval(cx - 32 + eo, cy - 45, cx - 16 + eo, cy - 28, fill=bc, outline=oc, width=1)
        canvas.create_oval(cx + 16 + eo, cy - 45, cx + 32 + eo, cy - 28, fill=bc, outline=oc, width=1)
        # Head
        canvas.create_oval(cx - 25, cy - 50, cx + 25, cy - 2, fill=bc, outline=oc, width=2)
        # Eyes
        draw_eyes(4, 6, 2)
        # Nose
        canvas.create_oval(cx - 3, cy - 20, cx + 3, cy - 16, fill="#8D6E63", outline="")
        # Mouth
        draw_mouth(6)
        # Beard
        canvas.create_polygon(cx - 8, cy - 12, cx + 8, cy - 12, cx, cy + 2, fill=bc, outline=oc, width=1)
        # Cheeks
        canvas.create_oval(cx - 22, cy - 28, cx - 14, cy - 22, fill=ck, outline="")
        canvas.create_oval(cx + 14, cy - 28, cx + 22, cy - 22, fill=ck, outline="")
        # Body
        canvas.create_oval(cx - 28, cy - 8, cx + 28, cy + 35, fill=bc, outline=oc, width=2)
        # Belly
        belly = char.get("belly", "#FFF8E1")
        canvas.create_oval(cx - 16, cy - 2, cx + 16, cy + 25, fill=belly, outline="")
        # Legs
        canvas.create_rectangle(cx - 22, cy + 28, cx - 10, cy + 44, fill=bc, outline=oc, width=1)
        canvas.create_rectangle(cx + 10, cy + 28, cx + 22, cy + 44, fill=bc, outline=oc, width=1)
        # Hooves
        canvas.create_rectangle(cx - 22, cy + 40, cx - 10, cy + 44, fill="#5D4037", outline="")
        canvas.create_rectangle(cx + 10, cy + 40, cx + 22, cy + 44, fill="#5D4037", outline="")
        # Tail — small
        canvas.create_oval(cx + 27, cy + 8, cx + 33, cy + 14, fill=bc, outline=oc)

    # ═══════════════════════════════════════════════════════════
    #  🐂 OX — big body, wide horns, large snout, sturdy legs
    # ═══════════════════════════════════════════════════════════
    elif shape == "ox":
        hc = char.get("horn_color", "#BCAAA4")
        # Wide horns
        canvas.create_polygon(cx - 28 + eo, cy - 48, cx - 18 + eo, cy - 72, cx - 8 + eo, cy - 48, fill=hc, outline=oc, width=1)
        canvas.create_polygon(cx + 8 + eo, cy - 48, cx + 18 + eo, cy - 72, cx + 28 + eo, cy - 48, fill=hc, outline=oc, width=1)
        # Ears
        canvas.create_oval(cx - 28 + eo, cy - 48, cx - 16 + eo, cy - 36, fill=bc, outline=oc)
        canvas.create_oval(cx + 16 + eo, cy - 48, cx + 28 + eo, cy - 36, fill=bc, outline=oc)
        # Head — wide
        canvas.create_oval(cx - 32, cy - 55, cx + 32, cy - 5, fill=bc, outline=oc, width=2)
        # Eyes
        draw_eyes(5, 7, 2)
        # Big snout
        canvas.create_oval(cx - 14, cy - 22, cx + 14, cy - 10, fill="#BCAAA4", outline=oc, width=1)
        # Nostrils
        canvas.create_oval(cx - 7, cy - 18, cx - 3, cy - 14, fill="#5D4037", outline="")
        canvas.create_oval(cx + 3, cy - 18, cx + 7, cy - 14, fill="#5D4037", outline="")
        # Mouth
        if mood in ("happy", "love"):
            canvas.create_arc(cx - 8, cy - 8, cx + 8, cy, start=0, extent=-180, outline=oc, width=2)
        else:
            canvas.create_line(cx - 4, cy - 6, cx, cy - 8, fill=oc, width=1)
            canvas.create_line(cx, cy - 8, cx + 4, cy - 6, fill=oc, width=1)
        # Cheeks
        canvas.create_oval(cx - 28, cy - 30, cx - 18, cy - 22, fill=ck, outline="")
        canvas.create_oval(cx + 18, cy - 30, cx + 28, cy - 22, fill=ck, outline="")
        # Body — big & sturdy
        canvas.create_oval(cx - 38, cy - 5, cx + 38, cy + 40, fill=bc, outline=oc, width=2)
        # Belly
        belly = char.get("belly", "#FAFAFA")
        canvas.create_oval(cx - 22, cy + 2, cx + 22, cy + 30, fill=belly, outline="")
        # Sturdy legs
        canvas.create_rectangle(cx - 30, cy + 32, cx - 14, cy + 48, fill=bc, outline=oc, width=1)
        canvas.create_rectangle(cx + 14, cy + 32, cx + 30, cy + 48, fill=bc, outline=oc, width=1)
        # Hooves
        canvas.create_rectangle(cx - 30, cy + 44, cx - 14, cy + 48, fill="#4E342E", outline="")
        canvas.create_rectangle(cx + 14, cy + 44, cx + 30, cy + 48, fill="#4E342E", outline="")
        # Tail
        canvas.create_line(cx + 38, cy + 18, cx + 48, cy + 12, fill=oc, width=3)
        canvas.create_oval(cx + 46, cy + 10, cx + 52, cy + 16, fill=bc, outline=oc)

    # ═══════════════════════════════════════════════════════════
    #  🐀 RAT — oversized round ears, whiskers, long pink tail
    # ═══════════════════════════════════════════════════════════
    elif shape == "rat":
        # BIG round ears — rat signature!
        canvas.create_oval(cx - 32 + eo, cy - 52, cx - 8 + eo, cy - 32, fill=bc, outline=oc, width=2)
        canvas.create_oval(cx + 8 + eo, cy - 52, cx + 32 + eo, cy - 32, fill=bc, outline=oc, width=2)
        canvas.create_oval(cx - 28 + eo, cy - 48, cx - 12 + eo, cy - 36, fill=ie, outline="")
        canvas.create_oval(cx + 12 + eo, cy - 48, cx + 28 + eo, cy - 36, fill=ie, outline="")
        # Head — pointy
        canvas.create_oval(cx - 22, cy - 48, cx + 22, cy - 5, fill=bc, outline=oc, width=2)
        # Eyes — black bead eyes
        draw_eyes(4, 5, 2, "#1a1a2e")
        # Nose — pointy
        canvas.create_oval(cx - 4, cy - 22, cx + 4, cy - 16, fill="#F48FB1", outline="")
        # Whiskers
        for wy in [-22, -20]:
            canvas.create_line(cx - 10, wy, cx - 28, wy - 1, fill=oc, width=1)
            canvas.create_line(cx + 10, wy, cx + 28, wy - 1, fill=oc, width=1)
        # Mouth
        draw_mouth(5)
        # Cheeks
        canvas.create_oval(cx - 18, cy - 28, cx - 10, cy - 22, fill=ck, outline="")
        canvas.create_oval(cx + 10, cy - 28, cx + 18, cy - 22, fill=ck, outline="")
        # Body — small
        canvas.create_oval(cx - 22, cy - 8, cx + 22, cy + 28, fill=bc, outline=oc, width=2)
        # Belly
        belly = char.get("belly", "#FAFAFA")
        canvas.create_oval(cx - 14, cy - 2, cx + 14, cy + 20, fill=belly, outline="")
        # Tiny legs
        canvas.create_oval(cx - 16, cy + 22, cx - 6, cy + 32, fill=bc, outline=oc)
        canvas.create_oval(cx + 6, cy + 22, cx + 16, cy + 32, fill=bc, outline=oc)
        # Long pink tail
        for i in range(20):
            tx = cx + 22 + i * 2
            ty = cy + 15 + math.sin(t * 3 + i * 0.4) * 5 - i * 0.5
            canvas.create_oval(tx - 1, ty - 1, tx + 1, ty + 1, fill="#F48FB1", outline="")

    # ═══════════════════════════════════════════════════════════
    #  🐓 ROOSTER — comb, wattle, beak, tail feathers, wings
    # ═══════════════════════════════════════════════════════════
    elif shape == "rooster":
        comb_c = char.get("comb_color", "#E53935")
        beak_c = char.get("beak_color", "#FF6F00")
        # Comb — red crest on top
        canvas.create_polygon(cx - 4 + eo, cy - 50, cx + 4 + eo, cy - 62, cx + 8 + eo, cy - 50, fill=comb_c, outline="#C62828")
        canvas.create_polygon(cx + 8 + eo, cy - 50, cx + 12 + eo, cy - 58, cx + 14 + eo, cy - 48, fill=comb_c, outline="#C62828")
        # Head
        canvas.create_oval(cx - 20, cy - 48, cx + 20, cy - 8, fill=bc, outline=oc, width=2)
        # Eyes
        draw_eyes(4, 5, 2)
        # Beak
        canvas.create_polygon(cx - 4, cy - 20, cx + 4, cy - 20, cx + 12, cy - 16, fill=beak_c, outline=oc, width=1)
        canvas.create_polygon(cx - 4, cy - 18, cx + 4, cy - 18, cx + 10, cy - 14, fill="#E65100", outline="")
        # Wattle
        canvas.create_polygon(cx - 4, cy - 14, cx + 4, cy - 14, cx, cy - 6, fill=comb_c, outline="#C62828")
        # Cheeks
        canvas.create_oval(cx - 18, cy - 26, cx - 10, cy - 20, fill=ck, outline="")
        canvas.create_oval(cx + 8, cy - 26, cx + 16, cy - 20, fill=ck, outline="")
        # Body — round
        canvas.create_oval(cx - 26, cy - 10, cx + 26, cy + 30, fill=bc, outline=oc, width=2)
        # Belly
        belly = char.get("belly", "#FFFDE7")
        canvas.create_oval(cx - 16, cy - 2, cx + 16, cy + 22, fill=belly, outline="")
        # Wings
        wing_angle = math.sin(t * 3) * 10 if mood in ("happy", "excited") else 3
        canvas.create_polygon(cx - 26, cy - 2, cx - 38 + wing_angle, cy + 8, cx - 26, cy + 16, fill=bc, outline=oc, width=1)
        canvas.create_polygon(cx + 26, cy - 2, cx + 38 - wing_angle, cy + 8, cx + 26, cy + 16, fill=bc, outline=oc, width=1)
        # Tail feathers — upright and colorful!
        for i in range(5):
            tx = cx + 24
            ty = cy + 5 + i * 3
            colors = ["#E53935", "#FF6F00", "#FDD835", "#43A047", "#1E88E5"]
            canvas.create_polygon(tx, ty, tx + 20 + i * 4, ty - 30 - i * 3, tx + 8, ty + 4, fill=colors[i % 5], outline=oc, width=1)
        # Feet
        canvas.create_line(cx - 10, cy + 28, cx - 14, cy + 38, fill=beak_c, width=2)
        canvas.create_line(cx + 10, cy + 28, cx + 14, cy + 38, fill=beak_c, width=2)
        # Claws
        for dx in [-18, -14, -10]:
            canvas.create_line(dx, cy + 38, dx, cy + 42, fill=beak_c, width=1)
        for dx in [10, 14, 18]:
            canvas.create_line(dx, cy + 38, dx, cy + 42, fill=beak_c, width=1)

# ─── Pet State ───
class PetState:
    def __init__(self):
        self.mood = 70; self.energy = 80; self.hunger = 30; self.affection = 50
        self.last_interaction = time.time()
        self.state = "idle";        self.auto_action = None; self.auto_timer = 0; self.auto_action_end = 0
        # Animation frame counter
        self.tick = 0
        # Movement
        self.pos_x = 0.0; self.pos_y = 0.0
        self.vel_x = 0.0; self.vel_y = 0.0
        self.walking = False; self.walk_timer = 0; self.walk_duration = 0
        self.facing = 1  # 1=right, -1=left
        self.activity = "idle"  # idle, walking, jumping, dancing, stretching, sleeping
        self.activity_timer = 0; self.activity_duration = 0
        self.jump_y = 0.0; self.jump_phase = 0
        self.dance_angle = 0.0
        self.zzz = False  # sleeping zzz animation
        # Need prompts
        self.needs_message = None  # Current need to express
        self.needs_cooldown = 0    # Time until next need check
        self.last_needs_time = time.time()
        # Care reactions. A care click asks for an animation by setting these two
        # fields; autonomous_tick() consumes the request on its next pass. The
        # request is deliberately NOT applied by the click handler itself —
        # mutating animation state from a UI event is what caused the old
        # frame-drop flicker, so all animation changes stay inside the loop.
        self.requested_activity = None
        self.requested_duration = 0
        self.last_care_time = time.time()
        self.neglect_stage = 0  # 0 none, 1 sad (30m), 2 angry (1h), 3 crying (2h)
        self.last_neglect_cry = 0.0
        # Do-not-disturb. While asleep the pet parks on the sleep animation,
        # stops wandering and says nothing — only an alarm the user set
        # themselves is allowed through. Cleared by "Wake Up" in the Care menu.
        self.sleep_mode = False
    def decay(self):
        h = (time.time() - self.last_interaction) / 3600
        if h > 0.01:
            self.mood = max(0, min(100, round(self.mood - 3 * h)))
            self.energy = max(0, min(100, round(self.energy - 4 * h)))
            self.hunger = max(0, min(100, round(self.hunger + 6 * h)))
            self.affection = max(0, min(100, round(self.affection - 1 * h)))
            self.last_interaction = time.time()
    def boost(self, action):
        fx = {"click": {"mood": 5, "affection": 3}, "pet": {"mood": 10, "affection": 8}, "feed": {"hunger": -30}, "play": {"mood": 12, "energy": -10}}
        for k, v in fx.get(action, {"mood": 3}).items():
            setattr(self, k, max(0, min(100, getattr(self, k) + v)))
        self.last_interaction = time.time()
        # boost() is the one call every interaction path goes through, so this is
        # where "the user is around" gets recorded for the attention ladder.
        self.register_care()
    def request_activity(self, activity, seconds=6):
        """Ask for an animation. Safe to call from a click handler: it only sets a
        request, it never touches self.state or self.activity directly."""
        self.requested_activity = activity
        self.requested_duration = seconds

    def register_care(self):
        """Any attention at all — a click, a care action, a chat message — resets
        the attention ladder back to contented."""
        self.last_care_time = time.time()
        self.neglect_stage = 0
        self.last_neglect_cry = 0.0

    def neglect_hours(self):
        return (time.time() - self.last_care_time) / 3600

    def compute_emotion(self):
        if self.energy < 20: return "sleepy"
        if self.mood > 70 and self.affection > 70: return "love"
        if self.mood > 80: return "excited"
        if self.mood > 60: return "happy"
        if self.mood < 30: return "sad"
        return "neutral"
    def compute_state(self):
        if self.energy < 15: return "sleep"
        if self.hunger > 85 or self.mood < 25: return "sad"
        em = self.compute_emotion()
        if em in ("happy", "excited"): return "happy"
        if em == "love": return "waving"
        return "idle"
    def autonomous_tick(self):
        now = time.time()
        # Do-not-disturb: hold the sleep pose, stop moving (which also parks the
        # window, since it only travels while velocity is non-zero) and drop any
        # queued chatter. Nothing else in this method runs.
        if self.sleep_mode:
            self.activity = "sleeping"
            self.activity_timer = now
            self.activity_duration = 999999
            self.walking = False
            self.vel_x = 0.0
            self.vel_y = 0.0
            self.zzz = True
            self.needs_message = None
            self.requested_activity = None
            return
        # Check for needs to express
        if now - self.last_needs_time > 20 and now > self.needs_cooldown:
            self.last_needs_time = now
            if self.hunger > 70:
                msgs = ["I'm hungry! Feed me? 🍽️", "My tummy is rumbling... 🥺", "Can I have some food? 🐾"]
                self.needs_message = random.choice(msgs)
                self.needs_cooldown = now + 60
            elif self.affection < 30:
                msgs = ["Pet me please! 🥺", "I need some love! 💕", "Don't forget about me! 😢"]
                self.needs_message = random.choice(msgs)
                self.needs_cooldown = now + 45
            elif self.energy < 25:
                msgs = ["So sleepy... zzz 😴", "Time for a nap... 💤", "I'm exhausted... 😪"]
                self.needs_message = random.choice(msgs)
                self.needs_cooldown = now + 60
            elif self.mood < 35:
                msgs = ["I'm sad... Play with me? 😔", "Feeling lonely... 🥺", "Cheer me up? 😢"]
                self.needs_message = random.choice(msgs)
                self.needs_cooldown = now + 45
        # Attention ladder: 30 min quietly sad, 1 hour annoyed, 2 hours crying.
        # It re-expresses on a timer at the current stage instead of sulking once
        # and going quiet, because the whole point is seeking attention. Nothing
        # here changes self.state — it queues a message and an animation request,
        # exactly like any other autonomous behaviour.
        ignored_for = time.time() - self.last_care_time
        stage = 0
        for level, (threshold, _, _) in enumerate(NEGLECT_STAGES, start=1):
            if ignored_for >= threshold:
                stage = level
        escalated = stage > self.neglect_stage
        due_again = stage > 0 and now - self.last_neglect_cry > NEGLECT_REPEAT_SECONDS
        if stage and (escalated or due_again) and now > self.needs_cooldown:
            self.neglect_stage = stage
            self.last_neglect_cry = now
            _, kind, sound = NEGLECT_STAGES[stage - 1]
            # "cry" and "angry" have no dedicated clip yet and stand in with
            # sigh/oof until one is dropped into assets/sounds — see
            # voice_presets.SOUND_FALLBACKS.
            play_sound(sound)
            self.needs_message = pool_line(f"neglect_{kind}") or {
                "sad": "Hello? Still here, you know... 😔",
                "angry": "An hour! Not one click! 😤",
                "cry": "Two hours... I thought you'd forgotten me. 😭",
            }[kind]
            self.request_activity("sulking", 10 + stage * 4)
            self.needs_cooldown = now + 60
        # A care click (or a sulk above) asked for a specific animation — consume
        # it here, inside the loop, before the usual random pick.
        if self.requested_activity:
            self.activity = self.requested_activity
            self.activity_duration = self.requested_duration
            self.activity_timer = now
            self.requested_activity = None
        # Pick new activity — more frequent transitions for livelier pet
        elif now - self.activity_timer > self.activity_duration:
            emotion = self.compute_emotion()
            if emotion == "sleepy" or self.energy < 20:
                self.activity = random.choice(["sleeping", "idle", "yawn"]); self.activity_duration = random.randint(8, 18)
            elif emotion in ("happy", "excited"):
                self.activity = random.choice(["dancing", "jumping", "walking", "spinning", "waving"]); self.activity_duration = random.randint(4, 10)
            elif emotion == "love":
                self.activity = random.choice(["dancing", "stretching", "waving", "walking"]); self.activity_duration = random.randint(4, 8)
            elif emotion == "sad":
                self.activity = random.choice(["idle", "stretching", "yawn"]); self.activity_duration = random.randint(6, 12)
            else:
                self.activity = random.choice(["walking", "stretching", "looking", "spinning", "waving", "idle"]); self.activity_duration = random.randint(4, 10)
            self.activity_timer = now
        # Movement update — bigger range for visible motion
        if self.activity == "walking":
            if not self.walking:
                self.walking = True
                speed = random.uniform(3, 7)  # Increased for more visible walking
                self.vel_x = speed * random.choice([-1, 1])
                self.vel_y = random.uniform(-1.5, 1.5)
                self.facing = 1 if self.vel_x > 0 else -1
        elif self.activity == "spinning":
            self.walking = True
            self.dance_angle += 0.1
            self.vel_x = 8 * math.cos(self.dance_angle)  # Increased from 6
            self.vel_y = 6 * math.sin(self.dance_angle)  # Increased from 4
        elif self.activity == "waving":
            self.walking = True
            self.dance_angle += 0.1
            self.vel_x = 3 * math.sin(self.dance_angle)  # Reduced from 8
            self.vel_y = 0
        else:
            self.walking = False; self.vel_x = 0; self.vel_y = 0
        if self.activity == "jumping":
            self.jump_phase += 0.3
            self.jump_y = max(0, math.sin(self.jump_phase) * 40)
        else:
            self.jump_y = 0; self.jump_phase = 0
        if self.activity == "dancing":
            self.dance_angle += 0.25
        # Autonomous micro-actions — CoPet-style layered idle animations!
        # Pet is always doing SOMETHING — blink, look, stretch, wave, dance, peek
        if now - self.auto_timer > random.randint(3, 8):
            self.auto_timer = now
            self.auto_action = random.choice([
                "blink", "look_around", "stretch", "yawn", "tail_wag",
                "wave", "dance", "spin", "peek", "sneeze",
                "ear_twitch", "head_tilt", "bounce", "shy", "curious"
            ])
            self.auto_action_end = now + random.uniform(0.8, 2.5)
        elif self.auto_action and now > self.auto_action_end:
            self.auto_action = None

# ─── Pet Window ───
def run_pet():
    import tkinter as tk
    root = tk.Tk()
    root.title("BLANKPET"); root.attributes("-topmost", True)
    # Aggressive always-on-top settings
    try: root.attributes("-toolwindow", True)
    except: pass
    try: root.wm_attributes("-topmost", 1)
    except: pass
    try: root.attributes("-transparentcolor", "#010101"); root.config(bg="#010101")
    except:
        try: root.wm_attributes("-transparentcolor", "#010101"); root.configure(bg="#010101")
        except: root.configure(bg="black")
    root.overrideredirect(True)
    W, H = 280, 320  # Increased for better message display
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    # ─── Drift tuning (see the movement block in draw()) ───
    # The pet is moved by TWO systems at once: draw() slides the sprite around
    # inside this window, and animate() slides the window itself across the
    # screen. Both used to apply the FULL pet.vel_x/vel_y, so the sprite rode the
    # window's inner edge while the box kept travelling — the pet and its
    # invisible box visibly came apart, and at the bottom of the screen the
    # sprite's feet ended up behind the taskbar (the "half pet"). The window
    # still does all the real travelling; the sprite only gets a small share of
    # the velocity and is pulled back to the middle every frame.
    DRIFT_SHARE = 0.25     # fraction of velocity spent drifting inside the box
    DRIFT_RECENTER = 0.90  # per-frame pull back toward centre (equilibrium ~±18px)
    DRIFT_MAX_X = 40       # hard clamp; sprite is 96x104 inside a 280x320 canvas
    DRIFT_MAX_Y = 35
    DRIFT_MIN_Y = -60
    TASKBAR_MARGIN = 40    # keep the window clear of the always-on-top taskbar
    root.geometry(f"{W}x{H}+{sw-W-50}+{sh-H-100}")

    # ─── Visibility Guardian ───
    # Periodically ensures pet window is ALWAYS visible & on top
    def keep_visible():
        """Pet guardian: never let the window hide or go off-screen.

        Everything here is CONDITIONAL on purpose. This used to re-assert
        -topmost, -transparentcolor and lift() unconditionally every 2 seconds.
        On Windows, re-applying -transparentcolor rebuilds the layered window
        and forces a full repaint, and lift() re-stacks it — so the pet blanked
        out for a frame on a fixed few-second cadence, which reads as flicker.
        Reading an attribute is cheap; writing one is what costs a repaint."""
        try:
            # Only restore -topmost if something actually stole it.
            try:
                if not root.attributes("-topmost"):
                    root.attributes("-topmost", True)
                    root.lift()
            except:
                root.attributes("-topmost", True)
            # Same for transparentcolor: Windows/Tkinter can silently drop this
            # after focus changes, monitor/DPI events, or sleep/wake, which makes
            # the window background render as a solid box. Re-set it only when
            # the value has actually gone missing.
            try:
                if str(root.attributes("-transparentcolor")).lower() != "#010101":
                    root.attributes("-transparentcolor", "#010101")
            except:
                try: root.wm_attributes("-transparentcolor", "#010101")
                except: pass
            # Check window position — reset if it's off-screen
            x, y = root.winfo_x(), root.winfo_y()
            sw2 = root.winfo_screenwidth()
            sh2 = root.winfo_screenheight()
            # If window is off-screen or hidden, reset to bottom-right
            if x < -W+20 or x > sw2-20 or y < -20 or y > sh2-20:
                root.geometry(f"{W}x{H}+{sw2-W-50}+{sh2-H-100}")
        except:
            pass
        root.after(2000, keep_visible)  # Check every 2 seconds
    root.after(2000, keep_visible)

    canvas = tk.Canvas(root, width=W, height=H, highlightthickness=0, bg="#010101", bd=0, highlightcolor="#010101")
    canvas.pack()

    pet = PetState()
    blink = [False]; blink_t = [time.time()]

    # Load last used pet or select random one
    def load_last_pet():
        try:
            last_pet_file = Path(__file__).parent / "storage" / "last_pet.txt"
            if last_pet_file.exists():
                last_pet = last_pet_file.read_text().strip()
                if last_pet in CHARACTERS:
                    return last_pet
        except:
            pass
        # Random pet if no saved pet
        return random.choice(list(CHARACTERS.keys()))

    def save_current_pet(pet_name):
        try:
            last_pet_file = Path(__file__).parent / "storage" / "last_pet.txt"
            last_pet_file.parent.mkdir(parents=True, exist_ok=True)
            last_pet_file.write_text(pet_name)
        except:
            pass

    # Start with last saved character (or random if none saved)
    current_pet = load_last_pet()
    char_cache = [CHARACTERS[current_pet]]; char_name = [current_pet]
    save_current_pet(current_pet)

    def refresh_char():
        # Skip refresh if persona was just manually changed (2 second cooldown)
        if time.time() - last_persona_switch[0] < 2:
            return
        c, n = get_active_character()
        # Ignore "default" responses (API not ready yet)
        if n == "default":
            return
        char_cache[0] = c; char_name[0] = n

    def draw():
        # DELETE all EXCEPT bubble (let show_bubble() manage bubble timing)
        for item in canvas.find_all():
            if "bubble" not in canvas.gettags(item):
                canvas.delete(item)
        # Movement update — only a SHARE of the velocity drifts the sprite inside
        # the window; animate() spends the rest moving the window itself. Applying
        # the full velocity in both places is what let the two come apart.
        if pet.walking:
            pet.pos_x += pet.vel_x * DRIFT_SHARE
            pet.pos_y += pet.vel_y * DRIFT_SHARE
        # Pull back toward the centre EVERY frame, walking or not, so the drift
        # settles around ±18px and the pet is always found in the middle of its
        # box instead of parked against an edge.
        pet.pos_x *= DRIFT_RECENTER
        pet.pos_y *= DRIFT_RECENTER
        # Hard safety clamp. Sprite is 96x104 (half 48x52) on a 280x320 canvas, so
        # these bounds leave a wide margin on every side even at maximum drift.
        if pet.pos_x > DRIFT_MAX_X: pet.pos_x = DRIFT_MAX_X; pet.vel_x = -abs(pet.vel_x) * 0.5; pet.facing = -1
        if pet.pos_x < -DRIFT_MAX_X: pet.pos_x = -DRIFT_MAX_X; pet.vel_x = abs(pet.vel_x) * 0.5; pet.facing = 1
        if pet.pos_y > DRIFT_MAX_Y: pet.pos_y = DRIFT_MAX_Y; pet.vel_y = -abs(pet.vel_y) * 0.5
        if pet.pos_y < DRIFT_MIN_Y: pet.pos_y = DRIFT_MIN_Y; pet.vel_y = abs(pet.vel_y) * 0.5
        cx = W // 2 + int(pet.pos_x)
        cy = H // 2 + 30 - int(pet.jump_y) + int(pet.pos_y)
        mood = pet.compute_emotion()
        pet.autonomous_tick()
        is_blink = blink[0]
        is_sleep = pet.activity == "sleeping"
        # Activity visual effects
        auto = pet.auto_action
        if pet.activity == "dancing":
            cx += int(math.sin(pet.dance_angle) * 8)
        elif pet.activity == "jumping":
            cy -= int(abs(math.sin(pet.jump_phase)) * 20)
        # Try sprite rendering FIRST (beautiful pixel art from CoPet spritesheets!)
        # If sprite succeeds → NO canvas, NO fallback — only ONE pet visible!
        sprite_rendered = False
        if HAS_SPRITES:
            try:
                sprite_name = CHAR_TO_SPRITE.get(char_name[0], char_name[0])
                # pet.activity drives real movement physics (walking/spinning/waving/jumping/dancing)
                # and uses its own "-ing" vocabulary. The sprite sheet only has 9 rows named
                # idle/walk/jump/dance/play/sleep/eat/sad/work, so translate here without touching
                # the physics vocabulary above.
                sprite_state = ACTIVITY_TO_SPRITE_ROW.get(pet.activity, "idle")
                sprite_ok = render_pet_sprite(canvas, cx, cy, sprite_name, mood, is_blink, is_sleep, auto, sprite_state, pet.tick)
                if sprite_ok:
                    sprite_rendered = True
                else:
                    _log_sprite_problem(f"[SPRITE FAIL] char={sprite_name}, frame={int(pet.tick % 8)}, activity={pet.activity}")
            except Exception as e:
                _log_sprite_problem(f"[SPRITE ERROR] {e}")
        # Canvas fallback — only if sprite wasn't available
        drawn = sprite_rendered  # Mark as drawn if sprite succeeded
        if not sprite_rendered:
            try:
                draw_character(canvas, cx, cy, char_cache[0], mood, is_blink, is_sleep, auto)
                drawn = True
            except Exception as e:
                _log_sprite_problem(f"[CANVAS FAIL] {e}")

        # GUARANTEED SAFETY NET - if NOTHING was drawn, draw a simple circle
        if not drawn and not sprite_rendered:
            _log_sprite_problem("[FALLBACK DRAW] Using guaranteed fallback")
            try:
                body_color = char_cache[0].get("body", "#6366f1") if char_cache[0] else "#6366f1"
                eye_color = char_cache[0].get("eye", "#1a1a2e") if char_cache[0] else "#1a1a2e"
            except:
                body_color = "#6366f1"
                eye_color = "#1a1a2e"
            # Draw SIMPLE pet that ALWAYS works
            canvas.create_oval(cx-30, cy-30, cx+30, cy+40, fill=body_color, outline="", tags="pet_body")
            canvas.create_oval(cx-14, cy-18, cx-2, cy-4, fill="white", outline="", tags="pet_body")
            canvas.create_oval(cx+2, cy-18, cx+14, cy-4, fill="white", outline="", tags="pet_body")
            canvas.create_oval(cx-10, cy-14, cx-5, cy-9, fill=eye_color, outline="", tags="pet_body")
            canvas.create_oval(cx+5, cy-14, cx+10, cy-9, fill=eye_color, outline="", tags="pet_body")
        # Mood indicator removed - hover tooltip shows emotion instead

        # Tag all non-bubble items as pet body for flip support
        for item in canvas.find_all():
            if "bubble" not in canvas.gettags(item):
                canvas.addtag_withtag("pet_body", item)
        # Flip character horizontally when facing left
        if pet.facing == -1:
            try:
                canvas.scale("pet_body", cx, cy, -1, 1)
            except:
                pass
        # Zzz animation for sleeping (keep this, it's cute!)
        if pet.activity == "sleeping":
            for i in range(3):
                zx = cx + 20 + i*12
                zy = cy - 50 - i*10
                canvas.create_text(zx, zy, text="z", fill="#a78bfa", font=("Segoe UI", 8, "bold"), anchor="center")

        # Store state for hover tooltip (no text on screen)
            canvas.pet_info = {
                "name": char_name[0].title(),
                "mood": mood,
                "activity": pet.activity,
                "energy": pet.energy,
                "hunger": pet.hunger,
                "affection": pet.affection
            }

    def blink_loop():
        now = time.time()
        if now - blink_t[0] > random.uniform(2, 5):
            blink[0] = True; blink_t[0] = now
            root.after(150, lambda: blink.__setitem__(0, False))

    bubble_t = [None]
    def show_bubble(text, dur=None, sound=None, priority=False, speak=True):
        if sound: play_sound(sound)
        # speak=False is for filler like the "thinking..." placeholder — visible
        # but not worth hearing, and speaking it would also occupy the voice slot
        # that the real answer needs a moment later.
        if speak:
            speak_message(text, priority=priority)
        canvas.delete("bubble")
        # Calculate bubble dimensions for large messages (with line limit)
        words = text.split(); lines, line = [], ""
        max_chars_per_line = 40  # Increased for wider window
        max_lines = 5  # Limit to 5 lines to prevent overflow
        for w in words:
            if len(lines) >= max_lines:
                break  # Stop adding lines if we hit max
            if len(line + " " + w) > max_chars_per_line:
                lines.append(line.strip()); line = w
            else:
                line = line + " " + w if line else w
        if line and len(lines) < max_lines:
            lines.append(line.strip())
        # Truncate if message is too long
        if len(lines) >= max_lines and line:
            lines[-1] = lines[-1][:37] + "..."  # Add ellipsis to last line if truncated
        num_lines = len(lines)

        # Bubble height: 25px base + 20px per line (increased for new size)
        bh = 35 + num_lines * 20
        by = max(10, 10)

        # Auto-calculate duration: 5-8 seconds MINIMUM depending on message size
        if dur is None:
            char_count = len(text)
            # Size-based minimum: small (1-50 chars) = 5s, medium (51-150) = 6s, large (150+) = 8s
            if char_count <= 50:
                min_dur = 5000  # 5 seconds for small messages
            elif char_count <= 150:
                min_dur = 6000  # 6 seconds for medium messages
            else:
                min_dur = 8000  # 8 seconds for large messages
            # Then scale with length: ~30 chars per 5 seconds
            calculated_dur = max(min_dur, int((char_count / 30) * 5000))
            # Cap at 120 seconds max
            dur = min(calculated_dur, 120000)

        # Create rounded rectangle bubble using PIL
        bubble_img = Image.new("RGBA", (W-24, bh), (0, 0, 0, 0))
        draw = ImageDraw.Draw(bubble_img)
        draw.rounded_rectangle([0, 0, W-25, bh-1], radius=15, fill="white", outline="#ddd", width=2)
        bubble_photo = ImageTk.PhotoImage(bubble_img)
        canvas.create_image(12, by, image=bubble_photo, anchor="nw", tags="bubble")
        canvas.bubble_photo = bubble_photo
        # Tail triangle
        canvas.create_polygon(W//2-5, by+bh, W//2+5, by+bh, W//2, by+bh+12, fill="white", tags="bubble")
        canvas.create_text(W//2, by+bh//2, text="\n".join(lines), fill="#1a1a2e", font=("Segoe UI", 11, "bold"), tags="bubble", width=W-40)
        if bubble_t[0]: root.after_cancel(bubble_t[0])
        bubble_t[0] = root.after(dur, lambda: canvas.delete("bubble"))

    # Care confirmation prompt (water/stretch/break/sleep) — shows the reminder
    # text plus Yes/Skip buttons so the user can confirm they actually did it,
    # which gets logged into the memory/insights system.
    care_prompt_win = [None]
    care_skips = {}  # care_type -> consecutive skips, for escalating cheek

    def show_care_prompt(message, care_type):
        # Close any previous care prompt still open so they don't stack up
        if care_prompt_win[0] is not None:
            try: care_prompt_win[0].destroy()
            except: pass
            care_prompt_win[0] = None

        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#1a1a24")
        care_prompt_win[0] = win

        pw, ph = 300, 100
        pet_cx = root.winfo_x() + W // 2
        pet_cy = root.winfo_y() + H // 2
        screen_h = root.winfo_screenheight()
        if pet_cy + H // 2 + ph + 10 < screen_h:
            py = pet_cy + H // 2 + 10
        else:
            py = pet_cy - H // 2 - ph - 10
        px = max(10, min(pet_cx - pw // 2, root.winfo_screenwidth() - pw - 10))
        py = max(10, min(py, screen_h - ph - 10))
        win.geometry(f"{pw}x{ph}+{px}+{py}")

        tk.Label(win, text=message, bg="#1a1a24", fg="white", font=("Segoe UI", 10, "bold"),
                 wraplength=270, justify="center").pack(pady=(12, 10), padx=10)

        def close_prompt():
            if care_prompt_win[0] is win:
                care_prompt_win[0] = None
            try: win.destroy()
            except: pass

        def confirm_yes():
            close_prompt()
            care_skips[care_type] = 0
            log_memory_event("care_confirmed", care_type)
            show_bubble(random.choice([
                "🎉 Nice one!", "✅ Great job!", "💪 Way to go!", "🌟 Proud of you!",
                "🙌 That's my human!", "😎 Look at you, being healthy.",
                "💚 Body says thanks. So do I!", "🥳 Ten out of ten. Would remind again."]))

        def skip_for_now():
            """Skip is a snooze, never a dismissal — the nudge comes back shortly,
            and the pet gets progressively cheekier about being ignored."""
            close_prompt()
            timer = care_timers.get(care_type)
            if timer is not None:
                interval = load_care_config().get(f"{care_type}_seconds", CARE_SNOOZE_SECONDS)
                # Wind the clock forward so the next nudge lands in CARE_SNOOZE_SECONDS
                # rather than a full interval away.
                timer[0] = time.time() - max(0, interval - CARE_SNOOZE_SECONDS)
            care_skips[care_type] = care_skips.get(care_type, 0) + 1
            skips = care_skips[care_type]
            log_memory_event("care_skipped", care_type)
            if skips == 1:
                line = random.choice(["😌 Fine, fine — I'll ask again in a bit!",
                                      "⏳ Snoozed! But I never forget. 🐾",
                                      "🙂 Okay, five more minutes. Then I'm back."])
            elif skips == 2:
                line = random.choice(["🤨 That's twice now. I'm watching you.",
                                      "😏 Skipped again? Bold. See you in five!",
                                      "⏳ Round two dodged. Round three incoming."])
            elif skips < 5:
                line = random.choice([f"🙄 Skip number {skips}. This is becoming a bit.",
                                      "😤 I'm a PET. Nagging is my whole job!",
                                      "😹 You can run, but I run on a timer."])
            else:
                line = random.choice([f"😹 {skips} skips. Should I just move in permanently?",
                                      "🫠 I've given up. (I haven't. Back in five.)",
                                      "😼 Fine. But I'm telling the admin panel."])
            show_bubble(line)

        btn_frame = tk.Frame(win, bg="#1a1a24")
        btn_frame.pack(pady=(0, 10))
        tk.Button(btn_frame, text="✅ Yes, I did!", bg="#22c55e", fg="white", font=("Segoe UI", 9, "bold"),
                  command=confirm_yes, bd=0, relief="flat", padx=10, pady=4).pack(side="left", padx=6)
        tk.Button(btn_frame, text="⏳ Later", bg="#3a3a4a", fg="white", font=("Segoe UI", 9),
                  command=skip_for_now, bd=0, relief="flat", padx=10, pady=4).pack(side="left", padx=6)

        # Ignoring it counts as a skip too, so the nudge always comes back.
        root.after(20000, lambda: skip_for_now() if care_prompt_win[0] is win else None)

    # ─── Task / reminder / event follow-up ───
    # When something falls due the pet asks whether it is finished. "Done" archives
    # it (it disappears from the pet and shows up in the admin history list);
    # "Not yet" keeps it active but goes quiet for an hour. Ignoring the prompt
    # counts as "Not yet", so an unattended pet never sits on a stuck dialog.
    followup_win = [None]

    def show_followup_prompt(kind, item):
        if followup_win[0] is not None:
            try: followup_win[0].destroy()
            except: pass
            followup_win[0] = None

        title = item.get("title", "this")
        is_alarm = bool(item.get("alarm"))
        # Alarms snooze in minutes, not an hour — that's the point of a timer.
        snooze_for = 600 if is_alarm else SNOOZE_SECONDS
        snooze_text = "10 minutes" if is_alarm else "an hour"
        # How many times the user has already pushed this one back. Repeat
        # offenders get progressively cheekier wording — that's the whole joke.
        nags = item.get("snooze_count", 0)
        if is_alarm:
            spent = format_duration(item.get("duration_minutes", 0))
            if nags == 0:
                message = f"⏰ TIME'S UP! {spent} gone.\n{title}"
            elif nags == 1:
                message = f"⏰ Time's up AGAIN! That's {spent} + 10.\n{title}"
            elif nags == 2:
                message = f"😤 Third time! Your '10 more minutes' is a lie.\n{title}"
            elif nags < 5:
                message = f"🙄 Round {nags + 1}. I'm keeping count, you know.\n{title}"
            else:
                message = f"😹 {nags} snoozes. At this point it's a lifestyle.\n{title}"
            done_label = "✅ Stop"
            later_label = "⏳ +10 min"
        elif kind == "task":
            message = f"📝 '{title}' is due — did you finish it?"
            done_label = "✅ Done"
            later_label = "⏳ Not yet"
        elif kind == "reminder":
            message = f"⏰ {title}\nAll handled?"
            done_label = "✅ Handled"
            later_label = "⏳ Not yet"
        else:
            message = f"📅 '{title}' starts now.\nGot it?"
            done_label = "✅ Got it"
            later_label = "⏳ Not yet"

        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#1a1a24")
        followup_win[0] = win

        pw, ph = 320, 120
        pet_cx = root.winfo_x() + W // 2
        pet_cy = root.winfo_y() + H // 2
        screen_h = root.winfo_screenheight()
        if pet_cy + H // 2 + ph + 10 < screen_h:
            py = pet_cy + H // 2 + 10
        else:
            py = pet_cy - H // 2 - ph - 10
        px = max(10, min(pet_cx - pw // 2, root.winfo_screenwidth() - pw - 10))
        py = max(10, min(py, screen_h - ph - 10))
        win.geometry(f"{pw}x{ph}+{px}+{py}")

        tk.Label(win, text=message, bg="#1a1a24", fg="white", font=("Segoe UI", 10, "bold"),
                 wraplength=290, justify="center").pack(pady=(14, 10), padx=10)
        play_sound("surprised" if is_alarm else "tap")

        def close_prompt():
            if followup_win[0] is win:
                followup_win[0] = None
            try: win.destroy()
            except: pass

        def answer_done():
            close_prompt()
            threading.Thread(target=lambda: mark_item_done(kind, item.get("id")), daemon=True).start()
            log_memory_event(f"{kind}_completed", title)
            play_sound("yay")
            show_bubble(random.choice(["🎉 Nice one — ticked off!", "✅ Done and dusted!",
                                       "💪 Love that. Cleared it!", "🌟 One less thing!"]))

        def answer_later():
            close_prompt()
            # Pass the existing count through, otherwise every snooze rewrote it
            # as 1 and the escalating wording never got past its second line.
            threading.Thread(target=lambda: snooze_item(kind, item.get("id"), snooze_for, nags),
                             daemon=True).start()
            show_bubble(random.choice([f"No worries — I'll ask again in {snooze_text} ⏳",
                                       f"OK, checking back in {snooze_text}!",
                                       "Fine by me. It stays on your list ⏳"]))

        btn_frame = tk.Frame(win, bg="#1a1a24")
        btn_frame.pack(pady=(0, 12))
        tk.Button(btn_frame, text=done_label, bg="#22c55e", fg="white", font=("Segoe UI", 9, "bold"),
                  command=answer_done, bd=0, relief="flat", padx=12, pady=4).pack(side="left", padx=6)
        tk.Button(btn_frame, text=later_label, bg="#3a3a4a", fg="white", font=("Segoe UI", 9),
                  command=answer_later, bd=0, relief="flat", padx=12, pady=4).pack(side="left", padx=6)

        # Unanswered after 30s = "Not yet", so the prompt can't wedge the pet and
        # can't immediately re-fire on the next scan either.
        root.after(30000, lambda: answer_later() if followup_win[0] is win else None)

    def _followup_watcher():
        """Background thread: never touch Tkinter here — schedule onto the main
        thread with root.after(). Same rule as _poll_admin_worker."""
        while True:
            time.sleep(FOLLOWUP_SCAN_SECONDS)
            try:
                if followup_win[0] is not None:
                    # One prompt at a time — but only while that prompt is really
                    # on screen. If the window went away without going through
                    # close_prompt the reference stayed set, and this `continue`
                    # then silenced every future alert for the rest of the
                    # session (a snoozed alarm would never come back).
                    try:
                        alive = bool(followup_win[0].winfo_exists())
                    except Exception:
                        alive = False
                    if alive:
                        continue
                    followup_win[0] = None
                found = scan_due_items()
                if not found:
                    continue
                action, kind, item = found
                # Do-not-disturb holds everything back except an alarm, which the
                # user set deliberately and expects to go off regardless. Nothing
                # is lost: due items simply surface once the pet is woken.
                if pet.sleep_mode and not item.get("alarm"):
                    continue
                if action == "heads_up":
                    update_item(kind, item.get("id"), {"heads_up_sent": True})
                    label = item.get("title", "something")
                    msg = (f"⏰ '{label}' is due in 15 minutes!" if kind == "task"
                           else f"⏰ 15 minutes until: {label}" if kind == "reminder"
                           else f"📅 '{label}' starts in 15 minutes!")
                    root.after(0, lambda m=msg: show_bubble(m))
                else:
                    root.after(0, lambda k=kind, i=item: show_followup_prompt(k, i))
            except Exception:
                pass  # a bad record must never kill the watcher

    threading.Thread(target=_followup_watcher, daemon=True).start()

    def show_alarm_dialog():
        """Alarm setup with separate hour/minute boxes, matching the admin page.

        It used to be the generic free-text dialog, which meant guessing what the
        user typed ("half an hour", "1.5h", "20 mins ish") — separate numeric
        fields remove the guesswork entirely."""
        last_chat_time[0] = time.time()
        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#1a1a24")

        pw, ph = 300, 160
        pet_cx = root.winfo_x() + W // 2
        pet_cy = root.winfo_y() + H // 2
        screen_h = root.winfo_screenheight()
        py = pet_cy + H // 2 + 10 if pet_cy + H // 2 + ph + 10 < screen_h else pet_cy - H // 2 - ph - 10
        px = max(10, min(pet_cx - pw // 2, root.winfo_screenwidth() - pw - 10))
        py = max(10, min(py, screen_h - ph - 10))
        win.geometry(f"{pw}x{ph}+{px}+{py}")

        tk.Label(win, text="⏱ Set Alarm", bg="#1a1a24", fg="white",
                 font=("Segoe UI", 10, "bold")).pack(pady=(12, 8))

        row = tk.Frame(win, bg="#1a1a24")
        row.pack(padx=14)
        entry_style = {"font": ("Segoe UI", 11), "bg": "#22222e", "fg": "white",
                       "insertbackground": "white", "bd": 0, "justify": "center"}
        hours_e = tk.Entry(row, width=4, **entry_style)
        hours_e.pack(side="left")
        tk.Label(row, text="h", bg="#1a1a24", fg="#7878a0", font=("Segoe UI", 9)).pack(side="left", padx=(3, 10))
        mins_e = tk.Entry(row, width=4, **entry_style)
        mins_e.pack(side="left")
        tk.Label(row, text="min", bg="#1a1a24", fg="#7878a0", font=("Segoe UI", 9)).pack(side="left", padx=(3, 0))

        label_e = tk.Entry(win, **entry_style)
        label_e.pack(fill="x", padx=14, pady=(10, 0))
        label_e.insert(0, "")
        tk.Label(win, text="what for? (optional)", bg="#1a1a24", fg="#7878a0",
                 font=("Segoe UI", 8)).pack(pady=(2, 0))
        mins_e.focus_set()

        def submit(_=None):
            def as_int(widget):
                try:
                    return max(0, int(widget.get().strip() or 0))
                except ValueError:
                    return 0
            total = as_int(hours_e) * 60 + as_int(mins_e)
            if total <= 0:
                show_bubble("Give me an hour or minute value first! ⏱")
                return
            win.destroy()
            # Reuses the same "alarm" command the typed version used, so there is
            # one code path creating alarms.
            do_action_with_value("alarm", f"{total}m {label_e.get().strip()}".strip())

        def cancel(_=None):
            win.destroy()

        bf = tk.Frame(win, bg="#1a1a24")
        bf.pack(pady=(12, 0))
        tk.Button(bf, text="Start", bg="#6366f1", fg="white", font=("Segoe UI", 9, "bold"),
                  bd=0, relief="flat", padx=14, pady=4, command=submit).pack(side="left", padx=5)
        tk.Button(bf, text="Cancel", bg="#3a3a4a", fg="white", font=("Segoe UI", 9),
                  bd=0, relief="flat", padx=14, pady=4, command=cancel).pack(side="left", padx=5)
        for widget in (hours_e, mins_e, label_e):
            widget.bind("<Return>", submit)
            widget.bind("<Escape>", cancel)

    # Input Dialog
    def show_input_dialog(title, prefix, action):
        """Show a small input dialog for adding tasks/reminders/events."""
        last_chat_time[0] = time.time()  # don't interrupt during dialog
        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#1a1a24")
        pw, ph = 280, 120
        # Position dialog near pet — below or above depending on screen space
        pet_cx = root.winfo_x() + W // 2
        pet_cy = root.winfo_y() + H // 2
        screen_h = root.winfo_screenheight()
        if pet_cy + H // 2 + ph + 10 < screen_h:
            # Enough space below pet
            py = pet_cy + H // 2 + 10
        else:
            # Show above pet
            py = pet_cy - H // 2 - ph - 10
        px = pet_cx - pw // 2
        # Clamp to screen bounds
        px = max(10, min(px, root.winfo_screenwidth() - pw - 10))
        py = max(10, min(py, screen_h - ph - 10))
        win.geometry(f"{pw}x{ph}+{px}+{py}")
        # Title
        tk.Label(win, text=title, bg="#1a1a24", fg="white", font=("Segoe UI", 10, "bold")).pack(pady=(10,5))
        # Entry
        entry = tk.Entry(win, font=("Segoe UI", 11), bg="#22222e", fg="white", insertbackground="white", bd=0)
        entry.pack(fill="x", padx=12, pady=5)
        entry.focus_set()
        entry.insert(0, prefix)
        entry.icursor(len(prefix))
        # Buttons frame
        bf = tk.Frame(win, bg="#1a1a24")
        bf.pack(fill="x", padx=12, pady=(5,10))
        def submit():
            val = entry.get().strip().replace(prefix, "").strip()
            if not val: return
            win.destroy()
            do_action_with_value(action, val)
        def cancel(): win.destroy()
        tk.Button(bf, text="Add", bg="#6366f1", fg="white", font=("Segoe UI", 9, "bold"), bd=0, command=submit).pack(side="left", padx=(0,6))
        tk.Button(bf, text="Cancel", bg="#3a3a4a", fg="white", font=("Segoe UI", 9), bd=0, command=cancel).pack(side="left")
        entry.bind("<Return>", lambda e: submit())
        entry.bind("<Escape>", lambda e: cancel())

    def do_action_with_value(action, value):
        """Execute an action with a user-provided value."""
        play_sound("click")
        def run():
            result = execute_command(action, value)
            root.after(0, lambda: show_bubble(result))  # Auto-duration based on length
        threading.Thread(target=run, daemon=True).start()

    # Chat - PERSISTENT WINDOW (stays open)
    chat_dlg = [None]  # Track chat dialog for movement

    def toggle_chat():
        """Simple compact chat - 1-2 line input, response in bubble."""
        # Create compact input dialog (no persistent window)
        dlg = tk.Toplevel(root)
        dlg.overrideredirect(True)
        dlg.attributes("-topmost", True)
        dlg.configure(bg="#1a1a24")

        # Keep window opaque for text readability (plain box design)

        chat_dlg[0] = dlg  # Store reference so it can follow pet

        # Position below pet
        pet_x, pet_y = root.winfo_x(), root.winfo_y()
        screen_h = root.winfo_screenheight()
        dlg_w, dlg_h = 360, 50  # Widened slightly to fit the mic button

        if pet_y + H + dlg_h + 20 < screen_h:
            dlg_y = pet_y + H + 10
        else:
            dlg_y = max(10, pet_y - dlg_h - 10)
        dlg_x = max(10, min(pet_x + W//2 - dlg_w//2, root.winfo_screenwidth() - dlg_w - 10))

        dlg.geometry(f"{dlg_w}x{dlg_h}+{int(dlg_x)}+{int(dlg_y)}")

        # Input frame (no title - just plain box)
        inp_frame = tk.Frame(dlg, bg="#1a1a24")
        inp_frame.pack(fill="both", expand=True, padx=6, pady=6)

        # Input field
        entry = tk.Entry(inp_frame, font=("Segoe UI", 10), bg="#22222e", fg="white",
                        insertbackground="white", bd=1, relief="solid")
        entry.pack(side="left", fill="both", expand=True, padx=(0, 4))
        entry.focus_set()

        def send(e=None):
            msg = entry.get().strip()
            if not msg: return
            chat_dlg[0] = None  # Clear reference
            dlg.destroy()

            last_chat_time[0] = time.time()
            # Talking to the pet counts as attention — resets the ladder that
            # takes it from sad to angry to crying.
            pet.register_care()

            # Commands that CHANGE something (add a task, log water) still run
            # locally and synchronously — they touch pet state and local files,
            # and the user needs the confirmation to be true, not canned.
            # Anything else is small talk, which the server answers from
            # responses.json by keyword. Word-boundary matched, so "what's this"
            # is no longer treated as "hi".
            try:
                lower = msg.lower()
                words = msg.split()
                tail = msg.split(" ", 2)[-1] if len(words) > 2 else msg
                if "task" in lower: response = execute_command("task", tail)
                elif "remind" in lower: response = execute_command("reminder", tail)
                elif "event" in lower: response = execute_command("event", tail)
                elif "water" in lower: response = execute_command("water", "")
                elif "exercise" in lower: response = execute_command("exercise", "")
                elif "briefing" in lower or "morning" in lower: response = execute_command("briefing", "morning")
                elif "help" in lower: response = execute_command("help", "")
                else: response = None  # small talk → answered below
            except Exception as ex:
                response = f"Error: {str(ex)[:30]}"

            if response is not None:
                root.after(100, lambda: show_bubble(response, priority=True))
                return

            def chat_worker():
                """Ask the server for a reply. This is a network call, so it must
                not run on the Tkinter thread — that is what froze the pet
                mid-animation. Falls back to the local copy of responses.json if
                the server isn't up.

                /api/smart-answer answers from the keyword pools when they cover
                the question (instant, no AI) and only asks a configured AI
                provider when nothing matched."""
                thinking = [False]

                def show_thinking():
                    # Only if the reply is genuinely slow, i.e. it went to the AI.
                    # Silent: speaking "thinking..." aloud would be maddening.
                    if not thinking[0]:
                        thinking[0] = True
                        show_bubble(random.choice(["🤔 ...", "💭 thinking...", "🤔 one sec..."]), speak=False)

                timer = root.after(900, show_thinking)
                try:
                    res = api_call(f"/api/smart-answer?q={quote(msg)}", "GET")
                    reply = (res or {}).get("answer")
                except Exception:
                    reply = None
                finally:
                    try: root.after_cancel(timer)
                    except Exception: pass
                if not reply:
                    try:
                        reply = quick_answers.answer(msg)[0]
                    except Exception:
                        reply = execute_command("chat", msg)
                root.after(0, lambda: show_bubble(reply, priority=True))

            threading.Thread(target=chat_worker, daemon=True).start()

        # Button frame
        btn_frame = tk.Frame(inp_frame, bg="#1a1a24")
        btn_frame.pack(side="right", padx=(4, 0))

        def start_voice_input():
            """Record a short clip from the mic and drop the transcribed text into
            the entry box (user still reviews/edits before sending — doesn't bypass
            the existing send() path at all)."""
            if not HAS_VOICE:
                show_bubble("Voice input isn't available on this install")
                return
            mic_btn.config(text="🔴", state="disabled")

            def worker():
                text = transcribe_from_mic()

                def apply():
                    if not dlg.winfo_exists():
                        return  # dialog was closed/sent while we were recording
                    mic_btn.config(text="🎤", state="normal")
                    if text:
                        entry.delete(0, tk.END)
                        entry.insert(0, text)
                        entry.focus_set()
                    else:
                        show_bubble("Didn't catch that — try again?")

                root.after(0, apply)

            threading.Thread(target=worker, daemon=True).start()

        # Mic button (voice input)
        mic_btn = tk.Button(btn_frame, text="🎤", bg="#22222e", fg="white",
                           font=("Segoe UI", 9), command=start_voice_input,
                           bd=0, relief="flat", padx=6, pady=1)
        mic_btn.pack(side="left", padx=(0, 2))

        # Cancel button
        cancel_btn = tk.Button(btn_frame, text="✕", bg="#6b7280", fg="white",
                             font=("Segoe UI", 8, "bold"), command=lambda: (chat_dlg.__setitem__(0, None), dlg.destroy()),
                             bd=0, relief="flat", padx=6, pady=1)
        cancel_btn.pack(side="left", padx=(0, 2))

        # Send button
        send_btn = tk.Button(btn_frame, text="Send", bg="#6366f1", fg="white",
                           font=("Segoe UI", 9, "bold"), command=send, bd=0, relief="flat", padx=8, pady=1)
        send_btn.pack(side="left")

        entry.bind("<Return>", send)
        entry.bind("<Escape>", lambda e: (chat_dlg.__setitem__(0, None), dlg.destroy()))

    def show_task_list(title, items):
        """Show a task/reminder/event list in a dedicated window."""
        if not items:
            show_bubble(f"{title}: None")
            return

        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#1a1a24")

        # Size based on item count
        item_count = min(len(items), 12)
        win_height = 40 + (item_count * 25) + 40
        win_width = 400

        # Position near pet
        pet_x, pet_y = root.winfo_x(), root.winfo_y()
        screen_w = root.winfo_screenwidth()
        win_x = max(10, min(pet_x - win_width//2 + W//2, screen_w - win_width - 10))
        win_y = max(10, pet_y - win_height - 20)

        win.geometry(f"{win_width}x{win_height}+{int(win_x)}+{int(win_y)}")

        # Title
        tk.Label(win, text=title, bg="#1a1a24", fg="#6366f1", font=("Segoe UI", 11, "bold")).pack(pady=(10, 5))

        # Scrollable frame
        canvas = tk.Canvas(win, bg="#22222e", highlightthickness=0, height=item_count*25)
        canvas.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        frame = tk.Frame(canvas, bg="#22222e")
        canvas.create_window((0, 0), window=frame, anchor="nw")

        for i, item in enumerate(items[:12]):
            title_text = item.get("title", str(item))[:60]
            item_label = tk.Label(frame, text=f"• {title_text}", bg="#22222e", fg="white",
                                 font=("Segoe UI", 9), justify="left", wraplength=350)
            item_label.pack(anchor="w", pady=3, padx=5)

        frame.update_idletasks()
        canvas.config(scrollregion=canvas.bbox("all"))

        # Close button
        tk.Button(win, text="✕ Close", bg="#3a3a4a", fg="white", font=("Segoe UI", 8),
                 bd=0, command=win.destroy).pack(side="bottom", pady=5)

        # Auto-close after 15 seconds
        root.after(15000, lambda: win.destroy() if win.winfo_exists() else None)

    def do_action(action):
        last_chat_time[0] = time.time()  # don't interrupt after action

        # INSTANT actions (no API calls needed) - execute immediately
        instant_actions = {"greet", "cuddle", "tickle", "treat", "nap", "party", "sing", "hug", "help", "open_admin", "sleep_mode"}
        is_persona = action.startswith("persona_")

        if action in instant_actions or is_persona:
            # Each care action asks for its own animation, so the pet visibly *does*
            # something instead of only replying. request_activity() just sets a
            # field; the animation loop applies it on its next tick (never here —
            # see the flicker note on PetState.request_activity).
            care_activities = {
                "cuddle": ("waving", 6), "tickle": ("jumping", 5), "treat": ("eating", 7),
                "nap": ("sleeping", 12), "party": ("dancing", 8), "sing": ("dancing", 7),
                "hug": ("waving", 6), "greet": ("waving", 4),
            }
            if action in care_activities:
                activity, secs = care_activities[action]
                pet.request_activity(activity, secs)
                pet.register_care()
                # A little noise of appreciation — the visual reaction alone read
                # as silent, which undercut the whole point of a care click.
                play_sound("purr" if action in ("cuddle", "hug", "nap") else "smile")
            # Fast path - no threading needed
            try:
                if action == "cuddle": result = random.choice(["🎀 Awww so cozy! 💕", "🎀 I love you! 💖", "🎀 Best cuddles!", "🎀 So warm! 🥰", "🎀 Pure love! 💝"]); log_memory_event("care_click", "cuddle")
                elif action == "tickle": result = random.choice(["🎮 Hehehehe! 😄", "🎮 That tickles! 😆", "🎮 Laughing hard!", "🎮 More! 😝", "🎮 Can't stop! 😂"]); log_memory_event("care_click", "tickle")
                elif action == "treat": result = random.choice(["🍪 Nom nom! 😋", "🍪 Yummy! 🤤", "🍪 Favorite! 🤩", "🍪 Delicious! 😍", "🍪 Heaven! 🌟"]); log_memory_event("care_click", "treat")
                elif action == "nap": result = random.choice(["💤 Zzzzz... 😴", "💤 Refreshed! ✨", "💤 Best nap! 🛌", "💤 Sweet dreams! 💭", "💤 So cozy! 🌙"]); log_memory_event("care_click", "nap")
                elif action == "party": result = random.choice(["🎉 WOOHOO! 🎊", "🎉 Celebrate! 🥳", "🎉 Amazing! 🎈", "🎉 Party! 🎆", "🎉 YES! 🎉"]); log_memory_event("care_click", "party")
                elif action == "sing": result = random.choice(["🎵 La la la! 🎶", "🎵 Love singing! 🎤", "🎵 Lovely song! 🎼", "🎵 Sing together! 🎹", "🎵 Harmony! 🎶"]); log_memory_event("care_click", "sing")
                elif action == "hug": result = random.choice(["🤗 Needed! 💕", "🤗 Best! 🥰", "🤗 You're best! 💖", "🤗 Cozy! 😊", "🤗 Love you! 💗"]); log_memory_event("care_click", "hug")
                elif action == "sleep_mode":
                    # Toggling only flips a flag — autonomous_tick() applies the
                    # sleep pose on its next pass, so no animation state is
                    # touched from inside this click handler.
                    pet.sleep_mode = not pet.sleep_mode
                    if pet.sleep_mode:
                        result = random.choice(["😴 Okay... going quiet. Wake me when you need me. 💤",
                                                "💤 Nap mode on. I'll stop bugging you!",
                                                "😴 Shhh... sleeping. Go get your work done! 💤"])
                        log_memory_event("sleep_mode", "on")
                    else:
                        pet.register_care()
                        pet.request_activity("jumping", 5)
                        result = random.choice(["☀️ I'm awake! Missed you! 🐾",
                                                "🌟 Back in action! What did I miss?",
                                                "😃 Yawn... okay, I'm up! Let's go!"])
                        log_memory_event("sleep_mode", "off")
                elif action == "help": result = execute_command("help", "")
                elif action == "greet": result = execute_command("greet", "")
                elif action == "open_admin":
                    try: webbrowser.open("http://127.0.0.1:8010/admin")
                    except: pass
                    result = "Admin opened!"
                elif is_persona:
                    key = action.replace("persona_", "")
                    if key not in CHARACTERS:
                        result = f"Unknown persona: {key}"
                    elif key not in enabled_characters[0]:
                        result = f"Character '{key}' is disabled in admin. Enable it to switch!"
                    elif not sprite_available(key):
                        # Say so instead of reporting a switch that can't happen.
                        result = f"'{key}' has no sprite sheet, so I can't wear it! 🎭"
                    else:
                        char_cache[0] = CHARACTERS[key]
                        char_name[0] = key
                        last_persona[0] = key
                        last_persona_switch[0] = time.time()
                        # Both of these touch the outside world — api_call is a
                        # network request with a 10s timeout and save_current_pet
                        # writes a file. They were running inline on the Tkinter
                        # thread inside this "instant actions, no threading
                        # needed" fast path, so every character switch stalled the
                        # animation loop until the server answered. Switching a
                        # few times in a row left the window sitting there frozen
                        # and empty — the invisible box.
                        def _persist_switch(k=key):
                            try: save_current_pet(k)
                            except Exception: pass
                            try: api_call(f"/api/characters/{k}/switch", "POST")
                            except Exception: pass
                        threading.Thread(target=_persist_switch, daemon=True).start()
                        result = f"Switched to {display_name(key)}!"
                        log_memory_event("character_switch", key)
                else: result = "Unknown"
            except: result = "Error"
            # Show result IMMEDIATELY (no thread delay)
            show_bubble(result)
            return

        # SLOW actions (API calls) - use threading to avoid blocking UI
        def run():
            try:
                if action == "show_tasks":
                    try:
                        tasks_data = load_local_tasks()
                        now = int(time.time())
                        today_start = int(time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, 0)))
                        today_end = today_start + 86400
                        tasks = [t for t in tasks_data["tasks"]
                                if not t.get("completed") and today_start <= t.get("created", 0) < today_end]
                        if tasks:
                            root.after(0, lambda: show_task_list(f"📝 Today's Tasks ({len(tasks)})", tasks))
                            result = f"Showing {len(tasks)} tasks for today..."
                        else:
                            result = "No tasks for today!"
                    except Exception as e:
                        result = f"Error loading tasks: {str(e)[:50]}"
                elif action == "show_reminders":
                    try:
                        tasks_data = load_local_tasks()
                        reminders = tasks_data.get("reminders", [])
                        if reminders:
                            root.after(0, lambda: show_task_list(f"⏰ Reminders ({len(reminders)})", reminders))
                            result = f"Showing {len(reminders)} reminders..."
                        else:
                            result = "No reminders set!"
                    except Exception as e:
                        result = f"Error loading reminders: {str(e)[:50]}"
                elif action == "show_events":
                    try:
                        tasks_data = load_local_tasks()
                        events = tasks_data.get("events", [])
                        if events:
                            root.after(0, lambda: show_task_list(f"📅 Events ({len(events)})", events))
                            result = f"Showing {len(events)} events..."
                        else:
                            result = "No events scheduled!"
                    except Exception as e:
                        result = f"Error loading events: {str(e)[:50]}"
                elif action == "briefing":
                    try:
                        result = execute_command("briefing", "morning")
                    except:
                        result = "☀️ Good morning! Have a great day!"
                elif action == "status":
                    try:
                        result = execute_command("status", "")
                    except:
                        result = f"📊 I'm doing great! Mood: {int(pet.mood)}%, Energy: {int(pet.energy)}%"
                elif action == "delete_task":
                    r = api_call("/api/integrations/modules/todo")
                    tasks = [t for t in r.get("tasks", []) if not t.get("completed")]
                    if tasks: api_call(f"/api/integrations/todo/{tasks[0]['id']}/complete", "POST"); result = f"Done: {tasks[0]['title']}"
                    else: result = "No tasks!"
                else: result = "Unknown"
            except: result = "Server offline"
            root.after(0, lambda: show_bubble(result))  # Auto-duration based on length

        threading.Thread(target=run, daemon=True).start()

    def make_menu():
        menu = tk.Menu(root, tearoff=0, bg="#1a1a24", fg="white", activebackground="#6366f1", font=("Segoe UI", 10))
        menu.add_command(label="Chat with me...", command=toggle_chat)
        menu.add_command(label="Greet!", command=lambda: do_action("greet"))
        menu.add_separator()
        # Planning submenu
        plan_m = tk.Menu(menu, tearoff=0, bg="#1a1a24", fg="white", activebackground="#6366f1", font=("Segoe UI", 10))
        plan_m.add_command(label="Add Task", command=lambda: show_input_dialog("Add Task", "", "task"))
        plan_m.add_command(label="Set Reminder", command=lambda: show_input_dialog("Set Reminder", "", "reminder"))
        plan_m.add_command(label="Add Event", command=lambda: show_input_dialog("Add Event", "", "event"))
        plan_m.add_command(label="Set Alarm", command=show_alarm_dialog)
        plan_m.add_separator()
        plan_m.add_command(label="Show Tasks", command=lambda: do_action("show_tasks"))
        plan_m.add_command(label="Show Reminders", command=lambda: do_action("show_reminders"))
        plan_m.add_command(label="Show Events", command=lambda: do_action("show_events"))
        menu.add_cascade(label="Tasks & Reminders", menu=plan_m)
        menu.add_separator()
        # Care submenu - cute & fun!
        care_m = tk.Menu(menu, tearoff=0, bg="#1a1a24", fg="white", activebackground="#6366f1", font=("Segoe UI", 10))
        care_m.add_command(label="☀️ Wake Up" if pet.sleep_mode else "😴 Make Sleep (do not disturb)",
                           command=lambda: do_action("sleep_mode"))
        care_m.add_separator()
        care_m.add_command(label="🎀 Cuddle", command=lambda: do_action("cuddle"))
        care_m.add_command(label="🎮 Tickle", command=lambda: do_action("tickle"))
        care_m.add_command(label="🍪 Treat Time", command=lambda: do_action("treat"))
        care_m.add_command(label="💤 Nap Time", command=lambda: do_action("nap"))
        care_m.add_separator()
        care_m.add_command(label="🎉 Party Time", command=lambda: do_action("party"))
        care_m.add_command(label="🎵 Sing Song", command=lambda: do_action("sing"))
        care_m.add_command(label="🤗 Hug", command=lambda: do_action("hug"))
        menu.add_cascade(label="Care", menu=care_m)
        menu.add_separator()
        # Persona submenu — only shows characters currently enabled in admin.
        # enabled_characters[0] is refreshed from admin every ~3s by poll_admin,
        # and this menu is rebuilt fresh on every click, so disabling a character
        # in admin removes it here within a few seconds automatically.
        pm = tk.Menu(menu, tearoff=0, bg="#1a1a24", fg="white", activebackground="#6366f1", font=("Segoe UI", 10))
        for p in PERSONAS:
            # Must be both enabled in admin AND have a real sprite — some
            # characters can end up in the "enabled" list without a sprite
            # (they're display-only in the admin gallery), so both checks
            # are needed to avoid a dead-end "Unknown persona" menu item.
            # `in CHARACTERS` was doing the sprite check here, but CHARACTERS is
            # the canvas-drawing table — 9 of its entries have no sprite sheet,
            # so they passed this test and then failed to render.
            if p["key"] in enabled_characters[0] and sprite_available(p["key"]):
                # display_name() so a rename in admin shows up here too.
                pm.add_command(label=f"{p['emoji']} {display_name(p['key'])}",
                               command=lambda k=p["key"]: do_action(f"persona_{k}"))
        menu.add_cascade(label="Persona", menu=pm)
        menu.add_separator()
        menu.add_command(label="🔇 Mute" if not _pet_muted[0] else "🔊 Unmute", command=toggle_mute)
        menu.add_separator()
        menu.add_command(label="Open Admin", command=lambda: do_action("open_admin"))
        menu.add_separator()
        menu.add_command(label="Stop Pet", command=lambda: (root.destroy(), os._exit(0)))
        return menu

    def toggle_mute():
        _pet_muted[0] = not _pet_muted[0]
        show_bubble("🔇 Muted — I'll stay quiet for now" if _pet_muted[0] else "🔊 Unmuted — I'm back!")

    # Mouse
    drag = {"x": 0, "y": 0, "moved": False}
    def on_press(e): drag["x"] = e.x; drag["y"] = e.y; drag["moved"] = False
    def on_drag(e):
        if abs(e.x - drag["x"]) > 5 or abs(e.y - drag["y"]) > 5:
            drag["moved"] = True
            new_x = root.winfo_x() + e.x - drag["x"]
            new_y = root.winfo_y() + e.y - drag["y"]
            # Keep the window fully on-screen — dragging near an edge could otherwise
            # push it partially or fully off-screen with nothing left to click.
            sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
            new_x = max(0, min(sw - W, new_x))
            new_y = max(0, min(sh - H, new_y))
            root.geometry(f"+{int(new_x)}+{int(new_y)}")
    menu_open = [None]  # Track open menu

    def close_menu():
        if menu_open[0]:
            try: menu_open[0].unpost()
            except: pass
            menu_open[0] = None

    def on_release(e):
        if not drag["moved"]:
            pet.boost("click")
            play_sound("click")
            last_chat_time[0] = time.time()  # don't interrupt after click
            try:
                close_menu()  # Close any existing menu first
                menu = make_menu()
                menu_open[0] = menu
                menu.tk_popup(e.x_root, e.y_root)
                # Auto-close menu after a delay or on any key press
                root.after(5000, close_menu)
            except: pass

    def on_right(e):
        try:
            close_menu()  # Close any existing menu first
            menu = make_menu()
            menu_open[0] = menu
            menu.tk_popup(e.x_root, e.y_root)
            root.after(5000, close_menu)
        except: pass

    # The hover emotion tooltip (a yellow HAPPY / SAD / EXCITED label) has been
    # removed. It was bound to <Motion>, so it fired on every mouse move: each
    # call cancelled the pending timer but never destroyed the tooltip window
    # already on screen, then overwrote the only reference to it. Those orphaned
    # Toplevels could not be destroyed by anything afterwards, which is why mood
    # text got stuck on the desktop. The mood still drives the sprite animation.

    # Close menu on Escape key
    root.bind("<Escape>", lambda e: close_menu())

    canvas.bind("<Button-1>", on_press)
    canvas.bind("<B1-Motion>", on_drag)
    canvas.bind("<ButtonRelease-1>", on_release)
    canvas.bind("<Button-3>", on_right)
    root.protocol("WM_DELETE_WINDOW", lambda: (root.destroy(), os._exit(0)))

    # No X button — stop via right-click menu only

    # Poll server every 3 seconds for admin changes (persona switch, etc.)
    last_poll = [time.time()]
    last_persona = [char_name[0]]
    last_persona_switch = [0.0]  # skip poll_admin for 0.2s after local switch
    # Autonomous speech timer — pet talks every 30-120 seconds
    last_speech = [time.time()]
    speech_interval = [random.randint(30, 90)]  # next speech interval in seconds
    # Health reminder timers
    last_water_reminder = [time.time()]
    last_stretch_reminder = [time.time()]
    last_break_reminder = [time.time()]
    last_sleep_reminder = [time.time()]
    # Lets show_care_prompt wind a specific reminder's clock forward when the
    # user picks "Later" — skip has to behave as a snooze, not a dismissal.
    care_timers = {"water": last_water_reminder, "stretch": last_stretch_reminder,
                   "break": last_break_reminder, "sleep": last_sleep_reminder}
    last_chat_time = [0.0]  # track when user last chatted so we don't interrupt
    # Auto-character cycle timer — changes character every 3-6 minutes
    cycle_time = [time.time()]
    cycle_interval = [random.randint(180, 360)]  # 3-6 minutes between character changes
    poll_startup_time = [time.time()]  # Track startup for first 10 seconds
    # Seeded with the current hour so the pet doesn't chime the moment it starts.
    last_hour_announced = [time.localtime().tm_hour]
    enabled_characters = [list(CHARACTERS.keys())]  # Sync'd from admin
    # True = rotate through the enabled characters every few minutes (default);
    # False = stay on the one the user picked. Kept in sync by _poll_admin_worker.
    auto_cycle_enabled = [True]
    # {key: custom name} from admin renames, also refreshed by the poll.
    character_names = [{}]

    def display_name(key):
        """Admin's custom name if one was set, otherwise the built-in one."""
        custom = character_names[0].get(key)
        if custom:
            return custom
        for p in PERSONAS:
            if p["key"] == key:
                return p["name"]
        return key.title()

    def _poll_admin_worker():
        """Runs on a background thread — never touch Tkinter widgets here directly.
        The previous version made this network call inline inside poll_admin(), which
        is scheduled via root.after() and therefore runs on the main thread. That
        blocked the UI/animation loop for the duration of every request, every 3
        seconds like clockwork — exactly the periodic freeze/hide symptom."""
        try:
            res = api_call("/api/characters/enabled", "GET")
            if not res or "enabled" not in res:
                return
            # Drop anything the pet can't actually render. The admin gallery
            # lists concept-only characters (mochi, pip, rusty…) that have no
            # entry in CHARACTERS, and one of those reaching the auto-cycle
            # raised KeyError straight into a bare `except: pass`.
            # Drop anything that can't be drawn as well as anything unknown —
            # a spriteless character reaching the auto-cycle left the pet
            # apparently frozen on its previous look.
            enabled = [c for c in res.get("enabled", list(CHARACTERS.keys()))
                       if c in CHARACTERS and sprite_available(c)]
            if not enabled:
                enabled = [c for c in CHARACTERS if sprite_available(c)] or list(CHARACTERS.keys())
            active = res.get("active")
            # Whether the pet may rotate characters. Read from this poll rather
            # than pet_config.json because the config file is only loaded once at
            # import — changing it in admin would not have reached a running pet.
            auto_cycle = res.get("auto_cycle", True)
            names = res.get("names") or {}

            def apply_result():
                enabled_characters[0] = enabled
                auto_cycle_enabled[0] = bool(auto_cycle)
                character_names[0] = names
                # `active in enabled` is the important half of this condition.
                # Without it the pet ping-ponged every 3 seconds: the poll
                # switched TO the server's active character, the next poll saw
                # it wasn't enabled and switched away, the server hadn't caught
                # up yet so the poll after that switched back — a visible
                # character flick every poll, for as long as a disabled
                # character was selected.
                if active and active in CHARACTERS and active in enabled and active != last_persona[0]:
                    char_cache[0] = CHARACTERS[active]
                    char_name[0] = active
                    last_persona[0] = active
                    save_current_pet(active)
                    show_bubble(f"Switched to {display_name(active)}!")
                elif char_name[0] not in enabled_characters[0] and enabled_characters[0]:
                    new_char = enabled_characters[0][0]
                    char_cache[0] = CHARACTERS[new_char]
                    char_name[0] = new_char
                    last_persona[0] = new_char
                    save_current_pet(new_char)
                    show_bubble(f"Character disabled - switched to {display_name(new_char)}")
                    # Tell the server about the switch too — otherwise its stale
                    # "active" field keeps pointing at the now-disabled character,
                    # which the next poll would see and switch back to, forever.
                    threading.Thread(target=lambda: api_call(f"/api/characters/{new_char}/switch", "POST"), daemon=True).start()

            root.after(0, apply_result)
        except:
            pass  # Keep using last known config

    def poll_admin():
        # Skip first 10 seconds (startup phase - no character loading to preserve random selection)
        if time.time() - poll_startup_time[0] < 10:
            last_poll[0] = time.time()
            root.after(3000, poll_admin)
            return

        # Skip if user just switched persona locally (2s cooldown to let server update)
        if time.time() - last_persona_switch[0] < 2:
            last_poll[0] = time.time()
            root.after(1000, poll_admin)  # Check again soon
            return
        threading.Thread(target=_poll_admin_worker, daemon=True).start()
        last_poll[0] = time.time()
        root.after(3000, poll_admin)  # Poll every 3 seconds for sync

    def animate():
        try:
            pet.tick += 1  # Increment animation frame counter
            pet.decay(); pet.autonomous_tick(); blink_loop(); draw()
            # Auto-character cycling — change every 3-6 minutes, unless the user
            # has pinned one character in admin. auto_cycle_enabled is kept live
            # by the 3-second admin poll, so toggling it needs no restart.
            now = time.time()
            if auto_cycle_enabled[0] and now - cycle_time[0] > cycle_interval[0]:
                cycle_time[0] = now
                cycle_interval[0] = random.randint(180, 360)  # 3-6 minutes
                # Pick a different random character (not the current one) - from ENABLED ONLY
                keys = enabled_characters[0] if enabled_characters[0] else list(CHARACTERS.keys())
                current = char_name[0] if char_name[0] in keys else keys[0] if keys else "blanky"
                choices = [k for k in keys if k != current]
                if choices:
                    new_char = random.choice(choices)
                    char_cache[0] = CHARACTERS[new_char]
                    char_name[0] = new_char
                    # Keep last_persona in step and tell the server, otherwise the
                    # pet and the admin page hold different ideas of the active
                    # character: the config kept pointing at whatever was last
                    # switched explicitly, and the next poll could yank the pet
                    # back to it. Both writes go off-thread — this runs inside the
                    # animation loop.
                    last_persona[0] = new_char
                    def _sync_cycle(k=new_char):
                        try: save_current_pet(k)
                        except Exception: pass
                        try: api_call(f"/api/characters/{k}/switch", "POST")
                        except Exception: pass
                    threading.Thread(target=_sync_cycle, daemon=True).start()
        except:
            pass  # Never let animate() crash — keeps pet running!
        # Move window and speech (wrapped so animation NEVER stops)
        try:
            if pet.vel_x != 0 or pet.vel_y != 0:
                x, y = root.winfo_x(), root.winfo_y()
                new_x = x + pet.vel_x
                new_y = y + pet.vel_y
                # Read the screen size NOW rather than using the values captured
                # at startup. A resolution or DPI change (or a monitor being
                # plugged in) left those stale, and the pet stayed fenced into
                # the old area — an invisible wall part-way across the screen.
                # The drag handler already read them fresh, so the two disagreed.
                live_sw = root.winfo_screenwidth()
                live_sh = root.winfo_screenheight()
                # The bottom limit stops short of the screen edge: the taskbar is
                # always-on-top too, so a window flush with sh-H put the sprite's
                # feet behind it.
                max_x = max(0, live_sw - W)
                max_y = max(0, live_sh - H - TASKBAR_MARGIN)
                new_x = max(0, min(max_x, new_x))
                new_y = max(0, min(max_y, new_y))
                if new_x <= 0 or new_x >= max_x:
                    pet.vel_x = (-pet.vel_x * 0.3) if abs(pet.vel_x) > 1 else 0
                if new_y <= 0 or new_y >= max_y:
                    pet.vel_y = (-pet.vel_y * 0.3) if abs(pet.vel_y) > 1 else 0
                root.geometry(f"{W}x{H}+{int(new_x)}+{int(new_y)}")
                # Move chat dialog with pet if it's open
                if chat_dlg[0] and chat_dlg[0].winfo_exists():
                    try:
                        pet_y = new_y
                        screen_h = root.winfo_screenheight()
                        dlg_h = 50  # Smaller without title
                        dlg_w = 320
                        # Position below pet or above if not enough space
                        if pet_y + H + dlg_h + 20 < screen_h:
                            dlg_y = pet_y + H + 10
                        else:
                            dlg_y = max(10, pet_y - dlg_h - 10)
                        dlg_x = max(10, min(new_x + W//2 - dlg_w//2, root.winfo_screenwidth() - dlg_w - 10))
                        chat_dlg[0].geometry(f"{dlg_w}x{dlg_h}+{int(dlg_x)}+{int(dlg_y)}")
                    except: pass
            # Autonomous speech with timed health reminders
            now = time.time()
            if pet.sleep_mode:
                # Do-not-disturb: no chatter, no health nags. Just an occasional
                # sleepy bubble so it's obvious the pet is snoozing, not broken.
                if now - last_speech[0] > 240:
                    last_speech[0] = now
                    root.after(0, lambda: show_bubble(random.choice(
                        ["💤 zzz...", "💤 zzzZZZ...", "😴 ...zzz", "💤 *snore*"])))
            elif now - last_speech[0] > speech_interval[0] and now - last_chat_time[0] > 15:
                msg = None
                # On the hour, the pet says the hour — and now and then it
                # volunteers the weather. Both read cached values only (see
                # quick_answers), so neither ever waits on the network.
                current_hour = time.localtime(now).tm_hour
                if last_hour_announced[0] != current_hour and quick_answers:
                    last_hour_announced[0] = current_hour
                    try:
                        msg = quick_answers.announce_hour()
                    except Exception:
                        msg = None
                if msg is None and pet.needs_message:
                    msg = pet.needs_message
                    pet.needs_message = None
                elif msg is None and quick_answers and random.random() < 0.08:
                    try:
                        msg = quick_answers.weather_chatter()
                    except Exception:
                        msg = None
                if msg:
                    # These three paths used to assign msg and fall straight
                    # through without ever displaying it — the display lived only
                    # in the innermost else below, so every "I'm hungry" / "pet
                    # me" need message was silently swallowed. Show it here and
                    # leave the rest of the tick alone.
                    last_speech[0] = now
                    speech_interval[0] = random.randint(30, 90)
                    root.after(0, lambda m=msg: show_bubble(m))
                else:
                    # Check timed health reminders first (intervals are admin-configurable)
                    care_cfg = load_care_config()
                    sound = "snore"  # All reminders use sleep sound
                    care_type = None
                    if now - last_water_reminder[0] > care_cfg["water_seconds"]:
                        msg = random.choice(["💧 Time to drink water!", "💧 Stay hydrated! Drink some water!", "💧 Water break time!"])
                        care_type = "water"
                        last_water_reminder[0] = now
                    elif now - last_stretch_reminder[0] > care_cfg["stretch_seconds"]:
                        msg = random.choice(["🪑 Please stand up and stretch!", "🤸 Time for some stretching!", "🪑 Stand up, you've been sitting long!"])
                        care_type = "stretch"
                        last_stretch_reminder[0] = now
                    elif now - last_break_reminder[0] > care_cfg["break_seconds"]:
                        msg = random.choice(["☕ Take a break! Have some coffee or snacks!", "☕ Break time! Rest and refresh!", "☕ You deserve a break!"])
                        care_type = "break"
                        last_break_reminder[0] = now
                    elif now - last_sleep_reminder[0] > care_cfg["sleep_seconds"]:
                        msg = random.choice(["😴 Time to rest! Take a break and sleep well!", "😴 You need sleep! Take a rest!", "😴 Sleep is important! Get some rest soon!"])
                        care_type = "sleep"
                        last_sleep_reminder[0] = now
                    if msg and care_type:
                        # Previously this branch only played a sound and never showed
                        # anything — the reminder text was silently discarded every time.
                        play_sound(sound)
                        root.after(0, lambda m=msg, ct=care_type: show_care_prompt(m, ct))
                    else:
                        # Regular messages when no reminder is due
                        mood = pet.compute_emotion()
                        msg = get_random_message(mood)
                        sound = "snore"  # All sounds use sleep sound
                        # Override with state-specific messages. These pull from
                        # the mood_* pools in content_packs/ (20-30 lines each,
                        # rotated without repeats) instead of the four hardcoded
                        # strings that used to live here.
                        if pet.hunger > 70:
                            msg = pool_line("mood_hungry") or msg
                        elif pet.energy < 30:
                            msg = pool_line("mood_sleepy") or msg
                        elif pet.affection < 25:
                            msg = pool_line("mood_lonely") or msg
                        elif mood == "excited":
                            msg = pool_line("mood_excited") or msg
                        elif random.random() < 0.25:
                            # Occasionally have the pet explicitly explain how it's
                            # feeling and why, instead of only trivia/jokes/news.
                            msg = describe_mood(pet)
                        if msg:
                            last_speech[0] = now
                            speech_interval[0] = random.randint(30, 90)
                            if sound:
                                play_sound(sound)
                            root.after(0, lambda m=msg: show_bubble(m))
        except:
            pass
        root.after(250, animate)  # Always re-schedule — pet NEVER dies!

    # Don't call refresh_char at startup - we already loaded via load_last_pet()
    pet.state = pet.compute_state()

    # NOTE: the old "task sync timer" (load_local_tasks -> save_local_tasks every 30s)
    # is gone on purpose. It re-saved the file it had just read, which re-POSTed every
    # task to the backend, which appended them back into the same file — the task list
    # doubled every 30 seconds. There is nothing to sync: the pet and the server share
    # storage/tasks.json, and every read path (show_tasks, /api/tasks) loads it fresh.

    # Show proper greeting on startup (not "system default")
    startup_greetings = [
        "Hey there! Ready to go?",
        "Good to see you! Let's get stuff done!",
        "Welcome! I'm here for you!",
        "Hi! What can I help with today?",
        "Hello! Excited to see you!",
        "I'm ready when you are!",
        "Let's make today awesome!",
        "Here to help with anything you need!",
    ]
    show_bubble(random.choice(startup_greetings))  # Auto-duration
    root.after(1000, poll_admin)  # Start polling admin for persona changes
    root.after(500, animate)
    root.mainloop()

def demo_mode():
    """Run demo of all messages and sounds - one every 20 seconds."""
    import tkinter as tk
    root = tk.Tk()
    root.title("BLANKPET v2.0 — Demo Mode")
    root.geometry("400x200")
    root.configure(bg="#1a1a24")

    label = tk.Label(root, text="Demo Starting...", bg="#1a1a24", fg="#00FF00", font=("Arial", 14, "bold"))
    label.pack(pady=20)

    demos = [
        ("💧 Water Reminder", "chirp"),
        ("🪑 Stretch Reminder", "bark"),
        ("☕ Break Reminder", "happy"),
        ("😴 Sleep Reminder", "snore"),
        ("😋 Hungry", "crunch"),
        ("😢 Sad/Lonely", "sad"),
        ("😴 Sleepy", "snore"),
        ("🤩 Excited", "happy"),
    ]

    counter = [0]
    def show_next():
        if counter[0] < len(demos):
            msg, sound = demos[counter[0]]
            label.config(text=msg)
            play_sound(sound)
            counter[0] += 1
            root.after(20000, show_next)  # 20 seconds
        else:
            label.config(text="✅ Demo Complete!", fg="#00FF00")
            root.after(3000, root.destroy)

    show_next()
    root.mainloop()

def main():
    # Single-instance lock — KILL old process, then start fresh
    lock_file = Path(__file__).parent / "storage" / ".pet_lock"
    if lock_file.exists():
        try:
            old_pid = int(lock_file.read_text().strip())
            # Kill the old process
            try:
                if sys.platform == "win32":
                    import ctypes
                    # PROCESS_TERMINATE = 0x0001
                    handle = ctypes.windll.kernel32.OpenProcess(0x0001, False, old_pid)
                    if handle:
                        ctypes.windll.kernel32.TerminateProcess(handle, 0)
                        ctypes.windll.kernel32.CloseHandle(handle)
                        print(f"BLANKPET: Killed old pet process ({old_pid})")
                else:
                    os.kill(old_pid, 15)  # SIGTERM
                    print(f"BLANKPET: Killed old pet process ({old_pid})")
            except:
                # Process already dead
                pass
            lock_file.unlink(missing_ok=True)
        except:
            try: lock_file.unlink(missing_ok=True)
            except: pass
    lock_file.write_text(str(os.getpid()))
    try:
        if not is_server_running():
            t = threading.Thread(target=start_server, daemon=True); t.start()
            print("BLANKPET: Starting server...")
            if not wait_for_server(): print("BLANKPET: Server failed!"); sys.exit(1)
        else:
            print("BLANKPET: Server already running!")
        print("BLANKPET: Opening browser...")
        # Open browser in background (delayed so server is ready)
        def _open_browser():
            time.sleep(2)
            try: webbrowser.open("http://127.0.0.1:8010/admin")
            except: print("BLANKPET: Could not open browser automatically. Open http://127.0.0.1:8010/admin manually.")
        threading.Thread(target=_open_browser, daemon=True).start()
        print("BLANKPET: Opening floating pet...")
        run_pet()
    finally:
        lock_file.unlink(missing_ok=True)

if __name__ == "__main__":
    # Run demo mode if requested: python pet.py demo
    if len(sys.argv) > 1 and sys.argv[1].lower() == "demo":
        print("Starting demo mode... showing all sounds and messages!")
        demo_mode()
    else:
        main()
