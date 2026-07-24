"""
BLANKPET — Quick answers
========================
Instant, LLM-free replies for the pet's chat box. The point is speed and
character, not correctness: a canned line that lands in 5ms feels far more like
a real pet than a thoughtful sentence that arrives two seconds later. Being
wrong occasionally is an accepted trade — the pet is a companion, not an oracle.

Answering happens in four passes, most specific first:

  1. SMART_ANSWERS — the handful of questions a pet must not fluff (its name,
     the time, who made it). These compute a real answer.
  2. quick_responses — the phrase→category map inside responses.json.
  3. KEYWORD_CATEGORIES — single topic words.
  4. fallback to the "questions" category, so the pet always says something.

Matching is on WORD BOUNDARIES, deliberately. The old `keyword in text` checks
fired on substrings — "this is fun" contains "hi", so it was answered as a
greeting.
"""
import json
import random
import re
import time
from datetime import datetime
from pathlib import Path

RESPONSES_FILE = Path(__file__).parent / "responses.json"

_cache = {"data": None, "mtime": 0.0}


def _responses():
    """Reload responses.json when it changes on disk, so edits show up without
    restarting the pet."""
    try:
        mtime = RESPONSES_FILE.stat().st_mtime
        if _cache["data"] is None or mtime != _cache["mtime"]:
            _cache["data"] = json.loads(RESPONSES_FILE.read_text(encoding="utf-8"))
            _cache["mtime"] = mtime
    except Exception:
        if _cache["data"] is None:
            _cache["data"] = {}
    return _cache["data"]


def _pick(category):
    """Delegates to response_pool so answers come from the merged pool (base file
    plus content packs) AND rotate without repeating. Falls back to the plain
    file if that module is unavailable for any reason."""
    try:
        import response_pool
        line = response_pool.pick(category)
        if line:
            return line
    except Exception:
        pass
    pool = _responses().get(category)
    if isinstance(pool, list) and pool:
        return random.choice(pool)
    return None


def _normalize(text):
    text = (text or "").lower().strip()
    return re.sub(r"[^a-z0-9\s']", " ", text)


def _has_phrase(text, phrase):
    """Word-boundary containment, so 'hi' doesn't match 'this'."""
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text) is not None


# ── Pass 1: questions that deserve a real answer ────────────────────────────

STORAGE_DIR = Path(__file__).parent / "storage"


def _read_storage_json(name):
    try:
        return json.loads((STORAGE_DIR / name).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _configured_now():
    """Local time in the zone set in the admin page. Falls back to the tz offset
    the weather provider reported, then to this machine's clock — the chat box
    must answer instantly, so nothing here touches the network."""
    cfg = _read_storage_json("world_config.json")
    tz_name = (cfg.get("timezone") or "").strip()
    if tz_name:
        try:
            from zoneinfo import ZoneInfo
            return datetime.now(ZoneInfo(tz_name))
        except Exception:
            pass
        offset = _read_storage_json("weather_cache.json").get("utc_offset_seconds")
        if offset:
            from datetime import timedelta, timezone as _tz
            return datetime.now(_tz.utc) + timedelta(seconds=offset)
    return datetime.now()


def _answer_time(_):
    now = _configured_now()
    stamp = now.strftime('%I:%M %p').lstrip('0')
    return random.choice([
        f"It's {stamp}! ⏰",
        f"{stamp} — time flies when we're together!",
        f"Clock says {stamp}. ⏱",
    ])


def _answer_date(_):
    now = _configured_now()
    return random.choice([
        f"Today is {now.strftime('%A, %d %B')}! 📅",
        f"It's {now.strftime('%A')} — {now.strftime('%d %B')}.",
    ])


# A reading older than this is not spoken as if it were current. The server
# refreshes every 10 minutes, so this only bites when the network is down.
WEATHER_MAX_AGE = 1800


def _weather_reading():
    """Cached weather, flagged stale once it passes WEATHER_MAX_AGE."""
    w = _read_storage_json("weather_cache.json")
    if w and w.get("fetched_at"):
        if time.time() - w["fetched_at"] > WEATHER_MAX_AGE:
            w["stale"] = True
    return w


def _answer_weather(_):
    """Reads the cached reading the server keeps warm — never fetches inline."""
    w = _weather_reading()
    if not w or w.get("error") or w.get("temperature") is None:
        return random.choice([
            "I can't see outside yet! Set a location in the admin page and I'll tell you. 🌤",
            "No weather station wired up yet — add your city in admin! 📍",
        ])
    temp = round(w["temperature"])
    unit = w.get("units", "C")
    desc = w.get("description", "")
    place = w.get("location", "")
    feels = w.get("feels_like")
    lines = [
        f"It's {temp}°{unit} and {desc} in {place}! 🌤",
        f"{place}: {temp}°{unit}, {desc}.",
    ]
    if feels is not None and abs(feels - w["temperature"]) >= 2:
        lines.append(f"{temp}°{unit} in {place} — {desc}, though it feels more like {round(feels)}°{unit}!")
    if w.get("stale"):
        lines = [line + " (last reading I have)" for line in lines]
    return random.choice(lines)


def _answer_name(_):
    return random.choice([
        "I'm your BLANKPET! 🐾", "They call me BLANKPET — but you can call me anything!",
        "BLANKPET! Your desk buddy. 💜",
    ])


def _answer_maker(_):
    return random.choice([
        "Pavel made me! 💜", "Pavel built me to keep you company.",
        "I was made by Pavel — best human ever. 🐾",
    ])


def _answer_abilities(_):
    return random.choice([
        "I can hold your tasks, nudge you about water, tell jokes, and keep you company! 🐾",
        "Tasks, reminders, events, jokes, and cuddles. Mostly cuddles. 💕",
        "Ask me for a joke, set a task, or just chat — I'm always here!",
    ])


def _answer_feeling(_):
    return random.choice([
        "I'm great now that you're here! 💕", "Feeling bouncy! How about you?",
        "Happy! You just made my day better. 🥰", "So good! I've been waiting for you.",
    ])


def current_hour():
    """Hour (0-23) in the pet's configured zone — what the hourly chime fires on.
    Using the system hour here would chime on this PC's clock while announcing a
    different zone's time."""
    return _configured_now().hour


def announce_hour():
    """The pet's hourly chime — used by the autonomous speech loop, not chat."""
    now = _configured_now()
    hour = now.strftime('%I %p').lstrip('0')
    clock = now.strftime('%I:%M %p').lstrip('0')
    lines = [
        f"🕐 It's {hour} — just so you know!",
        f"⏰ {clock}. Another hour down!",
        f"🕐 {hour} already. Where does it go?",
        f"⏰ Clock check: {clock}!",
        f"🕐 {hour}. Still here, still cute. 🐾",
    ]
    if now.hour == 12:
        lines.append("🕐 Midday! Have you eaten? 🍽")
    elif now.hour >= 23 or now.hour <= 4:
        lines.append(f"🌙 It's {hour}... shouldn't you be asleep? 😴")
    elif 6 <= now.hour <= 8:
        lines.append(f"☀️ {hour} — morning! Let's make it a good one. 🌤")
    return random.choice(lines)


def weather_chatter():
    """An unprompted weather aside. Returns None when no location is set, so the
    pet just carries on with its normal chatter instead of nagging about setup."""
    w = _weather_reading()
    # Don't volunteer weather at all if the reading has gone stale — an unprompted
    # "it's sunny!" that is hours out of date is worse than saying nothing.
    if not w or w.get("temperature") is None or w.get("stale"):
        return None
    temp = round(w["temperature"])
    unit = w.get("units", "C")
    desc = w.get("description", "")
    place = w.get("location", "outside")
    lines = [
        f"🌤 Weather check: {temp}°{unit}, {desc} in {place}.",
        f"🌤 It's {desc} out there — {temp}°{unit}.",
        f"🌡 {temp}°{unit} in {place} right now. Just so you know!",
    ]
    if temp <= 5:
        lines.append(f"🥶 Only {temp}°{unit} out there — stay warm!")
    elif temp >= 30:
        lines.append(f"🥵 {temp}°{unit}! Drink some water, seriously. 💧")
    if "rain" in desc or "shower" in desc or "drizzle" in desc:
        lines.append("☔ It's wet out — take a brolly if you're heading off!")
    if "snow" in desc:
        lines.append("❄️ Snow out there! Wrap up. ☃️")
    if "clear" in desc:
        lines.append(f"☀️ Clear skies and {temp}°{unit} — nice one to step outside.")
    return random.choice(lines)


# Phrases are checked longest-first so "how are you" wins over "how".
SMART_ANSWERS = [
    (["what's the weather", "whats the weather", "how's the weather", "hows the weather",
      "the weather", "weather like", "weather today", "is it raining", "how hot is it",
      "how cold is it", "temperature outside", "the temperature", "how warm is it"], _answer_weather),
    (["what time is it", "what's the time", "whats the time", "the time", "time now"], _answer_time),
    (["what day is it", "what's the date", "whats the date", "today's date", "what date"], _answer_date),
    (["what is your name", "what's your name", "whats your name", "who are you", "your name"], _answer_name),
    (["who made you", "who created you", "who built you", "your owner", "your creator"], _answer_maker),
    (["what can you do", "what do you do", "your skills", "help me with"], _answer_abilities),
    (["how are you", "how do you feel", "how you doing", "you okay", "you ok"], _answer_feeling),
]

# ── Pass 3: single topic words ──────────────────────────────────────────────

KEYWORD_CATEGORIES = {
    "joke": "jokes", "funny": "jokes", "laugh": "jokes",
    "task": "task_responses", "todo": "task_responses",
    "remind": "reminders", "reminder": "reminders",
    "water": "care_responses", "drink": "care_responses", "eat": "care_responses",
    "food": "care_responses", "hungry": "care_responses", "sleep": "care_responses",
    "tired": "care_responses", "rest": "care_responses",
    "play": "playful", "fun": "playful", "bored": "playful",
    "game": "gaming", "gaming": "gaming",
    "sport": "sports", "football": "sports", "cricket": "sports",
    "news": "news", "tech": "news",
    "motivate": "motivational", "motivation": "motivational",
    "encourage": "motivational", "sad": "motivational", "stressed": "motivational",
    "fact": "idle_facts", "learn": "idle_facts",
    "love": "affection", "cute": "affection", "thanks": "affection",
    "thank": "affection", "miss": "affection",
    "hug": "hug", "cuddle": "cuddle", "tickle": "tickle",
    "treat": "treat", "nap": "nap", "party": "party", "sing": "sing",
    "meeting": "calendar_alerts", "event": "calendar_alerts",
    "calendar": "calendar_alerts", "appointment": "calendar_alerts",
    "work": "work_encouragement", "busy": "work_encouragement",
    "sorry": "error_recovery", "oops": "error_recovery",
    "help": "responses_to_commands", "tip": "tips",
}


def answer(user_text):
    """Return (reply, source) for `user_text`. Never raises, never returns None
    — the pet must always have something to say."""
    text = _normalize(user_text)
    if not text:
        return (_pick("greetings") or "Hi! 🐾", "greetings")

    # 1. Real answers
    for phrases, handler in SMART_ANSWERS:
        for phrase in phrases:
            if _has_phrase(text, phrase):
                return (handler(text), "smart")

    # 2. responses.json's own phrase map, longest phrase first so a specific
    #    match ("tell me a joke") beats a generic one ("hi").
    quick_map = _responses().get("quick_responses", {})
    for phrase in sorted(quick_map, key=len, reverse=True):
        if _has_phrase(text, phrase.lower()):
            reply = _pick(quick_map[phrase])
            if reply:
                return (reply, quick_map[phrase])

    # 3. Topic words
    for keyword, category in KEYWORD_CATEGORIES.items():
        if _has_phrase(text, keyword):
            reply = _pick(category)
            if reply:
                return (reply, category)

    # 4. Always say something
    return (_pick("questions") or "Tell me more! 🐾", "questions")


def stats():
    """Counts for the admin page / sanity checks."""
    data = _responses()
    lines = sum(len(v) for v in data.values() if isinstance(v, list))
    return {
        "categories": sum(1 for v in data.values() if isinstance(v, list)),
        "lines": lines,
        "phrases": len(data.get("quick_responses", {})),
        "smart_answers": sum(len(p) for p, _ in SMART_ANSWERS),
        "keywords": len(KEYWORD_CATEGORIES),
    }


if __name__ == "__main__":
    for q in ["hi", "this is fun", "how are you?", "what time is it",
              "tell me a joke", "who made you", "i'm so tired", "blah blah"]:
        t = time.perf_counter()
        reply, src = answer(q)
        print(f"{q!r:22} -> [{src}] {reply}  ({(time.perf_counter()-t)*1000:.2f} ms)")
