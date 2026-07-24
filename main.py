"""
BLANKPET — Main Entry Point (Enhanced v2)
==========================================
Portable AI companion server with:
  - Brain (multi-provider LLM with auto-failover)
  - Memory (short-term, long-term, semantic)
  - Persona (multi-character from 9 GitHub refs)
  - Pet Simulation (mood/energy/hunger/affection)
  - MCP (tool integration)
  - Admin (web interface with persona editor, chat, email)
  - Desktop (overlay UI with sprite animations)
  - Learning (user profiling)
  - Integration Hub (calendar, reminders, todo, finance, health, social, email)
"""
import os, sys, re, json, time, logging, asyncio, argparse, subprocess, threading
from logging.handlers import RotatingFileHandler
from datetime import datetime, timedelta, timezone as dt_timezone
from pathlib import Path
from contextlib import asynccontextmanager

BASE_DIR = Path(__file__).resolve().parent
CONFIG_DIR = BASE_DIR / "config"
STORAGE_DIR = BASE_DIR / "storage"
os.chdir(str(BASE_DIR))

# All available characters
CHARACTERS = {
    "blanky": {"shape": "cat"}, "luna": {"shape": "cat"}, "phoebe": {"shape": "tiger"},
    "cooper": {"shape": "dog"}, "pepper": {"shape": "dog"}, "nova": {"shape": "rabbit"},
    "ember": {"shape": "dragon"}, "teddy": {"shape": "bear"}, "buddy": {"shape": "cat"},
    "coco": {"shape": "dog"}, "panda": {"shape": "panda"}, "tiger": {"shape": "tiger"},
    "monkey": {"shape": "monkey"}, "ducky": {"shape": "duck"}, "pony": {"shape": "horse"},
    "goaty": {"shape": "goat"}, "oxi": {"shape": "ox"}, "ratty": {"shape": "rat"},
    "rooster": {"shape": "rooster"}, "mecha": {"shape": "copet-mecha"}, "neo": {"shape": "copet-neo"},
    "nia": {"shape": "copet-nia"}, "djfuzz": {"shape": "dj-fuzz"}, "goku": {"shape": "goku"}
}

# Full character gallery (name + emoji) — includes characters with real sprites
# (has_sprite=True, safe to switch/animate) and concept-only ones (has_sprite=False,
# no sprite folder exists yet so the desktop pet cannot render them).
CHARACTER_GALLERY = [
    {"key": "blanky", "name": "Blanky", "emoji": "🐱"},
    {"key": "luna", "name": "Luna", "emoji": "🐈‍⬛"},
    {"key": "phoebe", "name": "Phoebe", "emoji": "🦁"},
    {"key": "cooper", "name": "Cooper", "emoji": "🐶"},
    {"key": "pepper", "name": "Pepper", "emoji": "🐕"},
    {"key": "nova", "name": "Nova", "emoji": "🐰"},
    {"key": "ember", "name": "Ember", "emoji": "🐲"},
    {"key": "teddy", "name": "Teddy", "emoji": "🐻"},
    {"key": "buddy", "name": "Buddy", "emoji": "🐱"},
    {"key": "coco", "name": "Coco", "emoji": "🐶"},
    {"key": "panda", "name": "Panda", "emoji": "🐼"},
    {"key": "tiger", "name": "Tiger", "emoji": "🐯"},
    {"key": "monkey", "name": "Monkey", "emoji": "🐵"},
    {"key": "ducky", "name": "Ducky", "emoji": "🦆"},
    {"key": "pony", "name": "Pony", "emoji": "🐴"},
    {"key": "goaty", "name": "Goaty", "emoji": "🐐"},
    {"key": "oxi", "name": "Oxi", "emoji": "🐂"},
    {"key": "ratty", "name": "Ratty", "emoji": "🐀"},
    {"key": "rooster", "name": "Rooster", "emoji": "🐓"},
    {"key": "mecha", "name": "Mecha", "emoji": "🤖"},
    {"key": "neo", "name": "Neo", "emoji": "🐱"},
    {"key": "nia", "name": "Nia", "emoji": "🐱"},
    {"key": "djfuzz", "name": "DJ Fuzz", "emoji": "🐶"},
    {"key": "goku", "name": "Goku", "emoji": "🐉"},
    {"key": "pip", "name": "Pip", "emoji": "🐦"},
    {"key": "mochi", "name": "Mochi", "emoji": "🐹"},
    {"key": "rusty", "name": "Rusty", "emoji": "🦊"},
    {"key": "xiaodouding", "name": "XiaoDouDing", "emoji": "🤖"},
    {"key": "waddles", "name": "Waddles", "emoji": "🐧"},
    {"key": "pixel", "name": "Pixel", "emoji": "👽"},
    {"key": "piggy", "name": "Piggy", "emoji": "🐷"},
    {"key": "slinky", "name": "Slinky", "emoji": "🐍"},
    {"key": "lulu", "name": "Lulu", "emoji": "🐦"},
]

def _load_char_config() -> dict:
    config_file = STORAGE_DIR / "characters_config.json"
    if config_file.exists():
        try:
            return json.loads(config_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}

def _save_char_config(config: dict):
    config_file = STORAGE_DIR / "characters_config.json"
    config_file.parent.mkdir(parents=True, exist_ok=True)
    config_file.write_text(json.dumps(config, indent=2), encoding="utf-8")

# Rotating, not plain append: the pet is meant to run 24/7, and a plain
# FileHandler grew blankpet.log without any ceiling (~1.5 MB/day). Capped at
# 5 MB x 3 backups = 20 MB no matter how long it runs.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        RotatingFileHandler(BASE_DIR / "storage" / "blankpet.log",
                            maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"),
    ],
)
logger = logging.getLogger("blankpet")

def load_config() -> dict:
    cfg_file = CONFIG_DIR / "config.json"
    if cfg_file.exists():
        return json.loads(cfg_file.read_text(encoding="utf-8"))
    return {}

class MemoryContainer:
    def get_stats(self):
        stats = {}
        for attr in ["short_term", "long_term", "semantic", "profile"]:
            try:
                stats[attr] = getattr(self, attr).get_stats()
            except Exception:
                pass
        return stats

class BrainContainer: pass
class LearningContainer: pass

class BlankPetSystem:
    def __init__(self, config: dict):
        self.config = config
        self.brain = None
        self.memory = None
        self.persona = None
        self.learn = None
        self.admin_api = None
        self.hub = None
        self.mcp_tools = None
        self.brain_mcp = None
        self.pet_sim = None
        self._tasks = []
        self._running = False

    async def startup(self):
        logger.info("* BLANKPET v2.0 - Starting up...")
        STORAGE_DIR.mkdir(parents=True, exist_ok=True)

        # 1. Pet Simulation
        try:
            from pet_simulation import get_pet_simulation
            self.pet_sim = get_pet_simulation()
            self.pet_sim.name = self.config.get("pet", {}).get("name", "Blanky")
            logger.info(f"OK: Pet Simulation - {self.pet_sim.describe()}")
        except Exception as e:
            logger.warning(f"Pet simulation not available: {e}")

        # 2. Memory
        from memory import ShortTermMemory, LongTermMemory, SemanticMemory, ProfileMemory
        cfg_mem = self.config.get("memory", {})
        self.memory = MemoryContainer()
        self.memory.short_term = ShortTermMemory(max_size=cfg_mem.get("short_term_size", 50), summarize_threshold=cfg_mem.get("auto_summarize_threshold", 30))
        self.memory.long_term = LongTermMemory(db_path=STORAGE_DIR / (cfg_mem.get("long_term_db", "memory.db")))
        self.memory.semantic = SemanticMemory(db_path=STORAGE_DIR / (cfg_mem.get("chroma_db_path", "chroma")), embedding_model=cfg_mem.get("embedding_model", "all-MiniLM-L6-v2"))
        self.memory.profile = ProfileMemory(long_term_memory=self.memory.long_term)
        logger.info("OK: Memory system initialized")

        # 3. Persona
        from persona import PersonaEngine
        self.persona = PersonaEngine(personas_dir=CONFIG_DIR / "personas")
        active = self.config.get("persona", {}).get("active", "")
        if active:
            self.persona.activate(active)
        logger.info(f"OK: Persona engine - {len(self.persona.list_personas())} personas, active: {self.persona.active_persona}")

        # 4. Learning
        try:
            from learn import FactExtractor, UserProfiler
            self.learn = LearningContainer()
            self.learn.facts = FactExtractor()
            self.learn.profile = UserProfiler(profile_memory=self.memory.profile)
            logger.info("OK: Learning engine initialized")
        except Exception as e:
            logger.warning(f"Learning engine not available: {e}")
            self.learn = LearningContainer()

        # 5. Brain
        try:
            from brain import LLMEngine, ProviderManager
            self.brain = BrainContainer()
            self.brain.provider = ProviderManager(config_path=Path(CONFIG_DIR / "providers.json"))
            self.brain.llm = LLMEngine(provider_manager=self.brain.provider)
            await self.brain.provider.start_health_checks(interval=self.config.get("brain", {}).get("health_check_interval", 60))
            logger.info("OK: Brain - LLM engine with multi-provider failover")
        except Exception as e:
            logger.warning(f"Brain not fully available: {e}")
            self.brain = BrainContainer()

        # 6. MCP Tools
        try:
            from mcp_tools import MCPToolServer
            self.mcp_tools = MCPToolServer(config=self.config)
            logger.info(f"OK: MCP tools - {self.mcp_tools.get_tool_count()} tools available")
        except Exception as e:
            logger.warning(f"MCP tools not available: {e}")

        # 7. MCP Server
        if self.config.get("mcp", {}).get("enabled", True):
            try:
                from brain import MCPServer as BrainMCPServer
                self.brain_mcp = BrainMCPServer(brain=self.brain.llm, memory=self.memory, persona=self.persona)
                self.brain_mcp.build()
                logger.info("OK: MCP server configured")
            except Exception as e:
                logger.warning(f"MCP server not available: {e}")

        # 8. Admin API
        from admin.api import AdminAPI
        self.admin_api = AdminAPI(brain=self.brain, memory=self.memory, persona=self.persona, learn=self.learn, config_dir=CONFIG_DIR)
        logger.info("OK: Admin API ready")

        # 9. Integration Hub
        try:
            from integrations import (
                IntegrationHub, CalendarModule, ReminderEngine, TodoModule,
                FinanceModule, HealthCoach, SocialConnector, NotificationSystem, DailyBriefing, NewsModule,
            )
            self.hub = IntegrationHub(brain=self.brain, memory=self.memory, persona=self.persona)
            self.hub.config = self.config
            self.hub.storage_path = STORAGE_DIR
            self.hub.register_module("calendar", CalendarModule(self.hub))
            self.hub.register_module("reminders", ReminderEngine(self.hub))
            self.hub.register_module("todo", TodoModule(self.hub))
            self.hub.register_module("finance", FinanceModule(self.hub))
            self.hub.register_module("health", HealthCoach(self.hub))
            self.hub.register_module("social", SocialConnector(self.hub))
            self.hub.register_module("notifications", NotificationSystem(self.hub))
            self.hub.register_module("briefing", DailyBriefing(self.hub))
            self.hub.register_module("news", NewsModule(self.hub))
            # Email module
            try:
                from integrations.email import EmailModule
                self.hub.register_module("email", EmailModule(self.hub))
                logger.info("OK: Email module loaded")
            except Exception as e:
                logger.warning(f"Email module not available: {e}")
            await self.hub.start()
            logger.info(f"OK: Integration Hub - {len(self.hub._modules)} modules loaded")
        except Exception as e:
            logger.warning(f"Integration Hub not available: {e}")

        if self.brain_mcp:
            try:
                self.brain_mcp.set_hub(self.hub)
            except Exception:
                pass
        if self.admin_api:
            self.admin_api.hub = self.hub
        self._running = True
        logger.info("* BLANKPET v2.0 ready! Living by your side.")

    async def shutdown(self):
        logger.info("* BLANKPET shutting down...")
        self._running = False
        if self.brain and hasattr(self.brain, 'provider') and self.brain.provider:
            try:
                await self.brain.provider.stop()
            except Exception:
                pass
        if self.hub:
            try:
                await self.hub.stop()
            except Exception:
                pass
        if hasattr(self.memory, 'long_term'):
            try:
                self.memory.long_term.close()
            except Exception:
                pass
        for task in self._tasks:
            task.cancel()
        logger.info("OK: BLANKPET stopped")

blankpet = BlankPetSystem(config=load_config())

@asynccontextmanager
async def lifespan(app):
    await blankpet.startup()
    # Daemon thread: keeps the cached weather reading warm without ever blocking
    # a request, and dies with the process.
    threading.Thread(target=_weather_worker, daemon=True).start()
    yield
    await blankpet.shutdown()

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

app = FastAPI(title="BLANKPET", version="2.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

class ChatRequest(BaseModel):
    message: str
    persona: str = ""

class ChatResponse(BaseModel):
    response: str
    persona: str = ""
    emotion: str = "neutral"
    pet_state: str = "idle"
    pet_stats: dict = {}

# ─── Core API ───

@app.get("/api/status")
async def api_status():
    """System status endpoint."""
    try:
        return blankpet.admin_api.get_system_status()
    except Exception as e:
        return {"status": "error", "error": str(e)}

@app.post("/api/chat")
async def api_chat(req: ChatRequest):
    """Chat with the pet."""
    try:
        persona = req.persona or blankpet.persona.active_persona if blankpet.persona else "default"
        emotion = "neutral"
        pet_state = "idle"
        pet_stats = {}

        # Build context from memory
        context = []
        if blankpet.memory:
            try:
                history = blankpet.memory.short_term.get_history_for_llm(n=10)
                context = history
            except Exception:
                pass

        # Get persona prompt
        persona_prompt = ""
        if blankpet.persona:
            try:
                p = blankpet.persona.get_persona(persona)
                if p:
                    persona_prompt = p.get("description", "") + " " + " ".join(p.get("personality", {}).get("traits", []))
            except Exception:
                pass

        # Generate response
        response_text = ""
        if blankpet.brain and hasattr(blankpet.brain, 'llm') and blankpet.brain.llm:
            try:
                messages = []
                if persona_prompt:
                    messages.append({"role": "system", "content": f"You are {persona}. {persona_prompt}"})
                messages.extend(context)
                messages.append({"role": "user", "content": req.message})
                if hasattr(blankpet.brain.llm, 'chat'):
                    response_text = await blankpet.brain.llm.chat(messages)
                elif hasattr(blankpet.brain.llm, 'generate'):
                    response_text = await blankpet.brain.llm.generate(messages)
                else:
                    response_text = f"[{persona}] I heard you! But my brain doesn't have a generate method yet. 🧠"
            except Exception as e:
                response_text = f"Brain error: {e}"
        else:
            response_text = f"[{persona}] I heard you say: {req.message} — but I'm still warming up my brain! 🧠"

        # Store in short-term memory
        if blankpet.memory:
            try:
                blankpet.memory.short_term.add("user", req.message, {"persona": persona})
                blankpet.memory.short_term.add("assistant", response_text, {"persona": persona})
            except Exception:
                pass

        # Detect emotion from response
        response_lower = response_text.lower()
        if any(w in response_lower for w in ["happy", "great", "awesome", "love", "😊", "🎉"]):
            emotion = "happy"
        elif any(w in response_lower for w in ["sad", "sorry", "miss", "😢"]):
            emotion = "sad"
        elif any(w in response_lower for w in ["think", "hmm", "🤔"]):
            emotion = "thinking"
        elif any(w in response_lower for w in ["wow", "amazing", "incredible"]):
            emotion = "excited"

        # Get pet stats
        if blankpet.pet_sim:
            try:
                pet_stats = blankpet.pet_sim.to_dict()
                pet_state = pet_stats.get("state", "idle")
            except Exception:
                pass

        return ChatResponse(
            response=response_text,
            persona=persona,
            emotion=emotion,
            pet_state=pet_state,
            pet_stats=pet_stats,
        )
    except Exception as e:
        logger.error(f"Chat error: {e}")
        return ChatResponse(response=f"Error: {e}", persona="default")

# ─── Tasks / Reminders / Events API ───

def _read_json_array(filename: str) -> list:
    f = STORAGE_DIR / filename
    if not f.exists():
        return []
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else data.get("tasks", data.get("reminders", data.get("events", [])))
    except Exception as e:
        logger.error(f"Error reading {filename}: {e}")
        return []

def _write_json_array(filename: str, items: list):
    f = STORAGE_DIR / filename
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(items, indent=2), encoding="utf-8")

# ─── Active vs history ───
# Finishing something never deletes it. The record stays in the same file with a
# done flag plus the timestamp; the pet only ever shows the active side, and the
# admin history list is the only place archived records are visible (read-only —
# DELETE is a real purge and the only way they leave).

HEADS_UP_SECONDS = 900  # both reminders and events alert 15 min early, then again on time

def _end_of_today(ts=None) -> int:
    """23:59 local time on the day containing ts (default: today)."""
    lt = time.localtime(ts if ts else time.time())
    return int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 23, 59, 0, 0, 0, -1)))

def _task_archived(t: dict) -> bool:
    return bool(t.get("completed"))

def _reminder_archived(r: dict) -> bool:
    return bool(r.get("dismissed"))

def _event_archived(e: dict, now: float) -> bool:
    """Events archive themselves once they are over — there is nothing to tick off."""
    if e.get("dismissed"):
        return True
    end = e.get("end_time") or e.get("start_time") or 0
    return bool(end) and end < now

def _archived_at(item: dict, fallback_key: str = "") -> float:
    for key in ("completed_at", "dismissed_at"):
        if item.get(key):
            return item[key]
    return item.get(fallback_key) or item.get("created") or 0

@app.get("/api/tasks")
async def get_tasks():
    """Active tasks, reminders and events (each lives in its own file on disk).

    Finished records are filtered out here rather than deleted — they are served
    by /api/history instead."""
    try:
        now = time.time()
        tasks_data = json.loads((STORAGE_DIR / "tasks.json").read_text(encoding="utf-8")) if (STORAGE_DIR / "tasks.json").exists() else []
        all_tasks = tasks_data if isinstance(tasks_data, list) else tasks_data.get("tasks", [])
        all_reminders = _read_json_array("reminders.json")
        all_events = _read_json_array("calendar_events.json")

        tasks = [t for t in all_tasks if not _task_archived(t)]
        reminders = [r for r in all_reminders if not _reminder_archived(r)]
        events = [e for e in all_events if not _event_archived(e, now)]
        return {
            "tasks": tasks,
            "reminders": reminders,
            "events": events,
            "history_counts": {
                "tasks": len(all_tasks) - len(tasks),
                "reminders": len(all_reminders) - len(reminders),
                "events": len(all_events) - len(events),
            },
        }
    except Exception as e:
        logger.error(f"Error loading tasks: {e}")
        return {"tasks": [], "reminders": [], "events": [], "error": str(e)}

# ─── Time zone + weather ───
# Open-Meteo is the default because it needs no account and no API key: both the
# forecast and the city search are open endpoints. Everything is cached to disk
# so the pet's chat box answers instantly and a 24/7 pet makes ~144 calls a day.

WORLD_CONFIG_FILE = "world_config.json"
WEATHER_CACHE_FILE = "weather_cache.json"
WEATHER_TTL = 600        # refresh this often (10 min — deliberately inside the 30-min guarantee)
WEATHER_MAX_AGE = 1800   # past this the reading is NOT presented as current weather

DEFAULT_WORLD_CONFIG = {
    "timezone": "",          # IANA name, e.g. "Australia/Melbourne"; blank = system clock
    "location_name": "",
    "latitude": None,
    "longitude": None,
    "units": "celsius",      # or "fahrenheit"
    "provider": "open-meteo",
    "api_key": "",           # only needed by providers that require one
    "weather_url": "",       # optional override for a custom/self-hosted endpoint
}

def _read_json_file(filename: str, default):
    f = STORAGE_DIR / filename
    if not f.exists():
        return default
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except Exception as e:
        logger.error(f"Error reading {filename}: {e}")
        return default

def _write_json_file(filename: str, data):
    f = STORAGE_DIR / filename
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data, indent=2), encoding="utf-8")

def load_world_config() -> dict:
    cfg = dict(DEFAULT_WORLD_CONFIG)
    cfg.update(_read_json_file(WORLD_CONFIG_FILE, {}) or {})
    return cfg

def _local_now():
    """(datetime, label) in the configured zone. Three levels of fallback: the
    tz database, then the UTC offset the weather provider reported for the saved
    location, then this machine's clock."""
    cfg = load_world_config()
    tz_name = (cfg.get("timezone") or "").strip()
    if tz_name:
        try:
            from zoneinfo import ZoneInfo
            return datetime.now(ZoneInfo(tz_name)), tz_name
        except Exception:
            pass
        offset = (_read_json_file(WEATHER_CACHE_FILE, {}) or {}).get("utc_offset_seconds")
        if offset:
            return datetime.now(dt_timezone.utc) + timedelta(seconds=offset), tz_name
    return datetime.now(), "system clock"

# WMO weather codes — what Open-Meteo returns instead of a description.
WEATHER_CODES = {
    0: "clear sky", 1: "mostly clear", 2: "partly cloudy", 3: "overcast",
    45: "foggy", 48: "freezing fog", 51: "light drizzle", 53: "drizzle",
    55: "heavy drizzle", 56: "freezing drizzle", 57: "freezing drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain", 66: "freezing rain",
    67: "freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow",
    77: "snow grains", 80: "light showers", 81: "showers", 82: "violent showers",
    85: "snow showers", 86: "heavy snow showers", 95: "thunderstorm",
    96: "thunderstorm with hail", 99: "thunderstorm with hail",
}

def fetch_weather(cfg: dict) -> dict:
    """One blocking call to the weather provider. Callers run this off the UI thread."""
    import urllib.request
    from urllib.parse import urlencode

    lat, lon = cfg.get("latitude"), cfg.get("longitude")
    if lat is None or lon is None:
        raise ValueError("No location set")
    unit = "fahrenheit" if cfg.get("units") == "fahrenheit" else "celsius"
    base = cfg.get("weather_url") or "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat, "longitude": lon,
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m",
        "temperature_unit": unit,
        "timezone": cfg.get("timezone") or "auto",
    }
    if cfg.get("api_key"):
        params["apikey"] = cfg["api_key"]
    with urllib.request.urlopen(f"{base}?{urlencode(params)}", timeout=12) as r:
        data = json.loads(r.read().decode())

    cur = data.get("current", {})
    code = int(cur.get("weather_code", -1))
    return {
        "temperature": cur.get("temperature_2m"),
        "feels_like": cur.get("apparent_temperature"),
        "humidity": cur.get("relative_humidity_2m"),
        "wind": cur.get("wind_speed_10m"),
        "code": code,
        "description": WEATHER_CODES.get(code, "hard to say"),
        "units": "F" if unit == "fahrenheit" else "C",
        "location": cfg.get("location_name") or f"{lat:.2f}, {lon:.2f}",
        # Kept so the pet can still tell the time in the configured place even if
        # no tz database is installed.
        "utc_offset_seconds": data.get("utc_offset_seconds", 0),
        "timezone": data.get("timezone", ""),
        "fetched_at": time.time(),
    }

def refresh_weather(force: bool = False) -> dict:
    """Return a cached reading, refreshing it when stale. Never raises: a stale
    reading beats an error in the pet's chat box."""
    cached = _read_json_file(WEATHER_CACHE_FILE, {}) or {}
    age = time.time() - (cached.get("fetched_at") or 0)
    if cached and not force and age < WEATHER_TTL:
        return cached
    cfg = load_world_config()
    try:
        fresh = fetch_weather(cfg)
        _write_json_file(WEATHER_CACHE_FILE, fresh)
        return fresh
    except Exception as e:
        logger.warning(f"Weather refresh failed: {e}")
        if cached:
            # Marked stale so the pet says "last reading I have" instead of
            # presenting hours-old weather as if it were current. The worker keeps
            # retrying every minute, so this only shows while the network is down.
            cached["stale"] = True
            cached["age_seconds"] = int(age)
            return cached
        return {"error": str(e)}

WEATHER_CHECK_INTERVAL = 60  # how often the worker looks, not how often it fetches

def _weather_worker():
    """Keeps the on-disk reading warm so chat answers never wait on the network.

    Wakes every minute and lets refresh_weather() decide whether a fetch is
    actually due (it no-ops while the cache is younger than WEATHER_TTL). That
    matters for two cases a plain `sleep(WEATHER_TTL)` handled badly: a failed
    fetch is retried within a minute instead of leaving a stale reading sitting
    for ten, and a location saved from the admin page starts refreshing on its
    own schedule immediately rather than up to ten minutes later."""
    while True:
        try:
            cfg = load_world_config()
            if cfg.get("latitude") is not None and cfg.get("longitude") is not None:
                refresh_weather()
        except Exception as e:
            logger.warning(f"Weather worker: {e}")
        time.sleep(WEATHER_CHECK_INTERVAL)

@app.get("/api/world-config")
async def get_world_config():
    cfg = load_world_config()
    now_local, tz_label = _local_now()
    return {"config": cfg, "now": now_local.strftime("%Y-%m-%d %H:%M:%S"), "timezone_label": tz_label}

@app.put("/api/world-config")
async def put_world_config(request: Request):
    try:
        body = await request.json()
        cfg = load_world_config()
        for key in DEFAULT_WORLD_CONFIG:
            if key in body:
                cfg[key] = body[key]
        _write_json_file(WORLD_CONFIG_FILE, cfg)
        # Location or units may have changed — drop the stale reading immediately.
        weather = refresh_weather(force=True) if cfg.get("latitude") is not None else {}
        now_local, tz_label = _local_now()
        return {"success": True, "config": cfg, "weather": weather,
                "now": now_local.strftime("%Y-%m-%d %H:%M:%S"), "timezone_label": tz_label}
    except Exception as e:
        logger.error(f"Error saving world config: {e}")
        return {"success": False, "error": str(e)}

@app.get("/api/weather")
async def get_weather(force: bool = False):
    return refresh_weather(force=force)

@app.get("/api/world/geocode")
async def geocode(q: str = ""):
    """Free city search (Open-Meteo, no key) so the admin page can offer a picker
    instead of asking for raw coordinates."""
    import urllib.request
    from urllib.parse import urlencode
    q = (q or "").strip()
    if not q:
        return {"results": []}
    try:
        url = "https://geocoding-api.open-meteo.com/v1/search?" + urlencode({"name": q, "count": 5})
        with urllib.request.urlopen(url, timeout=10) as r:
            data = json.loads(r.read().decode())
        return {"results": [{
            "name": item.get("name"),
            "country": item.get("country"),
            "admin1": item.get("admin1"),
            "latitude": item.get("latitude"),
            "longitude": item.get("longitude"),
            "timezone": item.get("timezone"),
        } for item in data.get("results", [])]}
    except Exception as e:
        logger.warning(f"Geocode failed: {e}")
        return {"results": [], "error": str(e)}

@app.get("/api/history")
async def get_history():
    """Everything that has been finished or has passed, newest first. Kept forever."""
    try:
        now = time.time()
        tasks_data = json.loads((STORAGE_DIR / "tasks.json").read_text(encoding="utf-8")) if (STORAGE_DIR / "tasks.json").exists() else []
        all_tasks = tasks_data if isinstance(tasks_data, list) else tasks_data.get("tasks", [])

        tasks = [t for t in all_tasks if _task_archived(t)]
        reminders = [r for r in _read_json_array("reminders.json") if _reminder_archived(r)]
        events = [e for e in _read_json_array("calendar_events.json") if _event_archived(e, now)]

        tasks.sort(key=lambda t: _archived_at(t, "due_date"), reverse=True)
        reminders.sort(key=lambda r: _archived_at(r, "time"), reverse=True)
        events.sort(key=lambda e: _archived_at(e, "start_time"), reverse=True)
        return {"tasks": tasks, "reminders": reminders, "events": events}
    except Exception as e:
        logger.error(f"Error loading history: {e}")
        return {"tasks": [], "reminders": [], "events": [], "error": str(e)}

@app.post("/api/tasks")
async def create_task(request: Request):
    """Create a task from the admin page. Picked up by the pet on its next load."""
    try:
        body = await request.json()
        title = (body.get("title") or "").strip()
        if not title:
            return {"success": False, "error": "Title required"}
        tasks = _read_json_array("tasks.json")
        # Every task carries a due date — that is what the pet's follow-up hangs
        # off. Undated tasks would simply never be asked about.
        due_date = body.get("due_date") or _end_of_today()
        task = {
            "id": f"task-{int(time.time() * 1000)}",
            "title": title,
            "due_date": due_date,
            "priority": body.get("priority", 3),
            "category": body.get("category", "general"),
            "notes": body.get("notes", ""),
            "completed": False,
            "completed_at": None,
            "heads_up_sent": False,  # 15-min warning already shown
            "next_ask": due_date,    # when the pet next asks "done or not yet?"
            "created": time.time(),
        }
        tasks.append(task)
        _write_json_array("tasks.json", tasks)
        return {"success": True, "task": task}
    except Exception as e:
        logger.error(f"Error creating task: {e}")
        return {"success": False, "error": str(e)}

@app.post("/api/tasks/{task_id}/complete")
async def complete_task(task_id: str):
    """Tick a task off — it leaves the pet's list and appears in history."""
    try:
        tasks = _read_json_array("tasks.json")
        for t in tasks:
            if t.get("id") == task_id:
                t["completed"] = True
                t["completed_at"] = time.time()
        _write_json_array("tasks.json", tasks)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.post("/api/tasks/{task_id}/reopen")
async def reopen_task(task_id: str):
    """Undo a completion — pulls the task back out of history and re-arms the ask."""
    try:
        tasks = _read_json_array("tasks.json")
        for t in tasks:
            if t.get("id") == task_id:
                t["completed"] = False
                t["completed_at"] = None
                t["next_ask"] = t.get("due_date") or _end_of_today()
                t["heads_up_sent"] = False
        _write_json_array("tasks.json", tasks)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.delete("/api/tasks/{task_id}")
async def delete_task(task_id: str):
    try:
        tasks = _read_json_array("tasks.json")
        tasks = [t for t in tasks if t.get("id") != task_id]
        _write_json_array("tasks.json", tasks)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.post("/api/reminders")
async def create_reminder(request: Request):
    """Create a reminder from the admin page."""
    try:
        body = await request.json()
        title = (body.get("title") or "").strip()
        if not title:
            return {"success": False, "error": "Title required"}
        reminders = _read_json_array("reminders.json")
        when = body.get("time") or (time.time() + 900)
        reminder = {
            "id": f"rem-{int(time.time() * 1000)}",
            "title": title,
            "time": when,
            "category": body.get("category", "general"),
            "priority": body.get("priority", 3),
            "note": body.get("note", ""),
            "created": time.time(),
            "dismissed": False,
            "dismissed_at": None,
            "heads_up_sent": False,  # fires HEADS_UP_SECONDS before `time`
            "next_ask": when,        # second alert, carrying the Done / Not yet buttons
        }
        reminders.append(reminder)
        _write_json_array("reminders.json", reminders)
        return {"success": True, "reminder": reminder}
    except Exception as e:
        logger.error(f"Error creating reminder: {e}")
        return {"success": False, "error": str(e)}

@app.post("/api/alarms")
async def create_alarm(request: Request):
    """A countdown timer — "wake me in 45 minutes". Stored as a reminder with an
    alarm flag so the pet's existing due-watcher drives it; the flag only changes
    the wording ("TIME'S UP") and shortens the snooze to 10 minutes."""
    try:
        body = await request.json()
        minutes = int(body.get("hours", 0) or 0) * 60 + int(body.get("minutes", 0) or 0)
        if minutes <= 0:
            return {"success": False, "error": "Set at least 1 minute"}
        when = time.time() + minutes * 60
        hours_part, mins_part = divmod(minutes, 60)
        label = (body.get("title") or "").strip() or (
            f"{hours_part}h {mins_part}m timer" if hours_part and mins_part
            else f"{hours_part}h timer" if hours_part else f"{mins_part}m timer")
        reminders = _read_json_array("reminders.json")
        alarm = {
            "id": f"alarm-{int(time.time() * 1000)}",
            "title": label,
            "time": when,
            "alarm": True,
            "duration_minutes": minutes,
            "category": "alarm",
            "created": time.time(),
            "dismissed": False,
            "dismissed_at": None,
            "heads_up_sent": False,
            "next_ask": when,
        }
        reminders.append(alarm)
        _write_json_array("reminders.json", reminders)
        return {"success": True, "alarm": alarm}
    except Exception as e:
        logger.error(f"Error creating alarm: {e}")
        return {"success": False, "error": str(e)}

@app.post("/api/reminders/{reminder_id}/dismiss")
async def dismiss_reminder(reminder_id: str):
    """Mark a reminder as handled — moves it into history."""
    try:
        reminders = _read_json_array("reminders.json")
        for r in reminders:
            if r.get("id") == reminder_id:
                r["dismissed"] = True
                r["dismissed_at"] = time.time()
        _write_json_array("reminders.json", reminders)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.delete("/api/reminders/{reminder_id}")
async def delete_reminder(reminder_id: str):
    try:
        reminders = _read_json_array("reminders.json")
        reminders = [r for r in reminders if r.get("id") != reminder_id]
        _write_json_array("reminders.json", reminders)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.post("/api/events")
async def create_event(request: Request):
    """Create a calendar event from the admin page."""
    try:
        body = await request.json()
        title = (body.get("title") or "").strip()
        if not title:
            return {"success": False, "error": "Title required"}
        events = _read_json_array("calendar_events.json")
        start = body.get("start_time") or (time.time() + 3600)
        event = {
            "id": f"evt-{int(time.time() * 1000)}",
            "title": title,
            "start_time": start,
            "end_time": body.get("end_time") or (start + 3600),
            "description": body.get("description", ""),
            "category": body.get("category", "event"),
            "created": time.time(),
            "dismissed": False,
            "dismissed_at": None,
            "heads_up_sent": False,  # fires HEADS_UP_SECONDS before `start_time`
            "next_ask": start,       # second alert, on the hour itself
        }
        events.append(event)
        _write_json_array("calendar_events.json", events)
        return {"success": True, "event": event}
    except Exception as e:
        logger.error(f"Error creating event: {e}")
        return {"success": False, "error": str(e)}

@app.post("/api/events/{event_id}/dismiss")
async def dismiss_event(event_id: str):
    """Acknowledge an event — moves it into history without waiting for it to pass."""
    try:
        events = _read_json_array("calendar_events.json")
        for e in events:
            if e.get("id") == event_id:
                e["dismissed"] = True
                e["dismissed_at"] = time.time()
        _write_json_array("calendar_events.json", events)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.delete("/api/events/{event_id}")
async def delete_event(event_id: str):
    try:
        events = _read_json_array("calendar_events.json")
        events = [e for e in events if e.get("id") != event_id]
        _write_json_array("calendar_events.json", events)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}

# ─── Admin API Routes ───

@app.get("/admin/status")
async def admin_status():
    return blankpet.admin_api.get_system_status()

@app.get("/admin/providers")
async def admin_providers():
    return blankpet.admin_api.get_providers()

@app.post("/admin/providers/{provider_id}/toggle")
async def admin_toggle_provider(provider_id: str, request: Request):
    body = await request.json()
    enabled = body.get("enabled", True)
    blankpet.admin_api.toggle_provider(provider_id, enabled)
    return {"success": True}

@app.get("/admin/providers/{provider_id}/test")
async def admin_test_provider(provider_id: str):
    return blankpet.admin_api.test_provider(provider_id)

# ─── Provider CRUD ───
# Types the chat chain in brain/llm.py knows how to call. Anything OpenAI-shaped
# (OpenRouter, Groq, LM Studio, llama.cpp's server, vLLM…) uses type "openai"
# with its own base_url — that one covers most services.
PROVIDER_TYPES = ("openai", "anthropic", "google", "ollama")

# How long the pet will wait for an AI reply before falling back to a canned
# line. A local Ollama model on CPU can take a while; past this the pet is
# better off saying something instantly than leaving the bubble empty.
LLM_CHAT_TIMEOUT = 20.0

# Sent by the admin page for a key it never saw in the clear — see the masking in
# admin/api.py get_providers(). Writing this back would destroy the real key.
def _is_masked_key(value: str) -> bool:
    return "..." in (value or "") or (value or "") == "***"

def _read_providers_file() -> dict:
    providers_file = CONFIG_DIR / "providers.json"
    if providers_file.exists():
        try:
            return json.loads(providers_file.read_text(encoding="utf-8"))
        except Exception as e:
            logger.error(f"providers.json unreadable: {e}")
    return {"providers": [], "settings": {}}

def _write_providers_file(data: dict):
    (CONFIG_DIR / "providers.json").write_text(json.dumps(data, indent=2), encoding="utf-8")

def _slugify_provider_id(name: str, existing: list) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", (name or "provider").lower()).strip("-") or "provider"
    candidate, n = base, 2
    taken = {p.get("id") for p in existing}
    while candidate in taken:
        candidate, n = f"{base}-{n}", n + 1
    return candidate

@app.post("/admin/providers")
async def admin_add_provider(request: Request):
    """Add a provider. Validates rather than appending whatever arrives — the old
    version wrote the raw body straight into the file, so a missing model or a
    bad type only surfaced later as a failed chat."""
    try:
        body = await request.json()
        name = (body.get("name") or "").strip()
        ptype = (body.get("type") or "").strip().lower()
        model = (body.get("model") or "").strip()
        if not name:
            return {"success": False, "error": "Name is required"}
        if ptype not in PROVIDER_TYPES:
            return {"success": False, "error": f"Type must be one of: {', '.join(PROVIDER_TYPES)}"}
        if not model:
            return {"success": False, "error": "Model is required"}
        base_url = (body.get("base_url") or "").strip()
        if not base_url:
            return {"success": False, "error": "Base URL is required"}
        api_key = (body.get("api_key") or "").strip()
        if ptype != "ollama" and not api_key:
            return {"success": False, "error": f"{ptype} needs an API key"}

        data = _read_providers_file()
        providers = data.setdefault("providers", [])
        provider = {
            "id": _slugify_provider_id(name, providers),
            "name": name,
            "type": ptype,
            "api_key": "" if _is_masked_key(api_key) else api_key,
            "model": model,
            "base_url": base_url,
            "priority": int(body.get("priority", 50) or 50),
            "enabled": bool(body.get("enabled", True)),
            "max_retries": int(body.get("max_retries", 2) or 2),
            "timeout": int(body.get("timeout", 30) or 30),
            "capabilities": body.get("capabilities") or ["chat"],
        }
        providers.append(provider)
        _write_providers_file(data)
        _reload_provider_manager()
        return {"success": True, "provider": {**provider, "api_key": "***" if provider["api_key"] else ""}}
    except Exception as e:
        logger.error(f"Error adding provider: {e}")
        return {"success": False, "error": str(e)}

@app.put("/admin/providers/{provider_id}")
async def admin_update_provider(provider_id: str, request: Request):
    """Edit a provider in place. A blank or masked api_key keeps the stored one,
    so saving the form without retyping the secret doesn't wipe it."""
    try:
        body = await request.json()
        data = _read_providers_file()
        for p in data.get("providers", []):
            if p.get("id") != provider_id:
                continue
            for field in ("name", "model", "base_url"):
                if body.get(field) is not None:
                    p[field] = str(body[field]).strip()
            if body.get("type") in PROVIDER_TYPES:
                p["type"] = body["type"]
            for field in ("priority", "timeout", "max_retries"):
                if body.get(field) not in (None, ""):
                    p[field] = int(body[field])
            if body.get("enabled") is not None:
                p["enabled"] = bool(body["enabled"])
            new_key = (body.get("api_key") or "").strip()
            if new_key and not _is_masked_key(new_key):
                p["api_key"] = new_key
            _write_providers_file(data)
            _reload_provider_manager()
            return {"success": True}
        return {"success": False, "error": "Provider not found"}
    except Exception as e:
        logger.error(f"Error updating provider: {e}")
        return {"success": False, "error": str(e)}

@app.delete("/admin/providers/{provider_id}")
async def admin_delete_provider(provider_id: str):
    try:
        data = _read_providers_file()
        before = len(data.get("providers", []))
        data["providers"] = [p for p in data.get("providers", []) if p.get("id") != provider_id]
        if len(data["providers"]) == before:
            return {"success": False, "error": "Provider not found"}
        _write_providers_file(data)
        _reload_provider_manager()
        return {"success": True}
    except Exception as e:
        logger.error(f"Error deleting provider: {e}")
        return {"success": False, "error": str(e)}

@app.get("/admin/providers/{provider_id}/probe")
async def admin_probe_provider(provider_id: str):
    """Actually call the provider and report what happened.

    Distinct from /test, which only reports the last cached health-check result —
    this one makes a live request, so "it works" means it works right now."""
    import httpx
    data = _read_providers_file()
    cfg = next((p for p in data.get("providers", []) if p.get("id") == provider_id), None)
    if not cfg:
        return {"ok": False, "error": "Provider not found"}
    ptype = cfg.get("type")
    base_url = (cfg.get("base_url") or "").rstrip("/")
    api_key = cfg.get("api_key") or ""
    started = time.time()
    try:
        async with httpx.AsyncClient(timeout=float(cfg.get("timeout", 15))) as client:
            if ptype == "ollama":
                r = await client.get(f"{base_url}/api/tags")
                if r.status_code != 200:
                    return {"ok": False, "error": f"HTTP {r.status_code}"}
                models = [m.get("name") for m in r.json().get("models", [])]
                wanted = cfg.get("model")
                return {
                    "ok": True, "ms": int((time.time() - started) * 1000),
                    "detail": (f"reachable, model '{wanted}' installed" if wanted in models
                               else f"reachable, but '{wanted}' is NOT installed. Available: {', '.join(models[:5]) or 'none'}"),
                    "model_ready": wanted in models,
                }
            if not api_key:
                return {"ok": False, "error": "No API key set"}
            if ptype == "anthropic":
                r = await client.get(f"{base_url}/models", headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"})
            elif ptype == "google":
                r = await client.get(f"{base_url}/models?key={api_key}")
            else:  # openai-compatible
                r = await client.get(f"{base_url}/models", headers={"Authorization": f"Bearer {api_key}"})
            if r.status_code in (200, 201):
                return {"ok": True, "ms": int((time.time() - started) * 1000), "detail": "authenticated and reachable"}
            if r.status_code in (401, 403):
                return {"ok": False, "error": "API key rejected"}
            return {"ok": False, "error": f"HTTP {r.status_code}"}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {str(e)[:120]}"}

def _reload_provider_manager():
    """Re-read providers.json into the live chat chain so edits apply without a
    restart (ProviderManager caches the enabled set at construction)."""
    try:
        if blankpet.brain and getattr(blankpet.brain, "llm", None):
            if hasattr(blankpet.brain.llm, "_load_providers"):
                blankpet.brain.llm._load_providers()
    except Exception as e:
        logger.warning(f"Provider reload failed: {e}")

@app.get("/admin/personas")
async def admin_personas():
    return blankpet.admin_api.get_personas()

@app.post("/admin/personas/{name}/activate")
async def admin_activate_persona(name: str):
    return blankpet.admin_api.switch_persona(name)

@app.post("/admin/personas")
async def admin_add_persona(request: Request):
    body = await request.json()
    name = body.get("name", "")
    if not name:
        return {"success": False, "error": "Name required"}
    return blankpet.admin_api.add_persona(name, body)

@app.put("/admin/personas/{name}")
async def admin_update_persona(name: str, request: Request):
    body = await request.json()
    if blankpet.persona:
        blankpet.persona.remove_persona(name)
        return {"success": blankpet.persona.add_persona(name, body)}
    return {"success": False, "error": "Persona engine not available"}

@app.delete("/admin/personas/{name}")
async def admin_delete_persona(name: str):
    return blankpet.admin_api.remove_persona(name)

@app.get("/admin/memory")
async def admin_memory():
    return blankpet.admin_api.get_memory_stats()

@app.get("/admin/memory/facts")
async def admin_memory_facts(request: Request):
    query = request.query_params.get("q", "")
    category = request.query_params.get("category", "")
    limit = int(request.query_params.get("limit", "50"))
    if query:
        return await blankpet.admin_api.search_facts(query=query, limit=limit)
    return await blankpet.admin_api.get_facts(category=category, limit=limit)

@app.post("/admin/memory/facts")
async def admin_add_fact(request: Request):
    body = await request.json()
    return await blankpet.admin_api.add_fact(
        fact=body.get("fact", ""),
        category=body.get("category", "general"),
        importance=body.get("importance", 0.5),
        source=body.get("source", "admin"),
    )

@app.put("/admin/memory/facts/{fact_id}")
async def admin_update_fact(fact_id: int, request: Request):
    body = await request.json()
    return await blankpet.admin_api.update_fact(fact_id, body)

@app.delete("/admin/memory/facts/{fact_id}")
async def admin_delete_fact(fact_id: int):
    return await blankpet.admin_api.delete_fact(fact_id)

@app.get("/admin/memory/conversations")
async def admin_conversations(request: Request):
    limit = int(request.query_params.get("limit", "50"))
    return await blankpet.admin_api.get_conversations(limit=limit)

@app.get("/admin/memory/semantic")
async def admin_semantic(request: Request):
    query = request.query_params.get("q", "")
    category = request.query_params.get("category", "")
    limit = int(request.query_params.get("limit", "20"))
    if query:
        return await blankpet.admin_api.search_semantic(query=query, category=category, limit=limit)
    return await blankpet.admin_api.get_semantic_recent(limit=limit, category=category)

@app.delete("/admin/memory/semantic/{doc_id}")
async def admin_delete_semantic(doc_id: str):
    return await blankpet.admin_api.delete_semantic(doc_id)

@app.post("/admin/memory/clear")
async def admin_clear_memory(request: Request):
    body = await request.json()
    memory_type = body.get("type", "all")
    return blankpet.admin_api.clear_memory(memory_type)

@app.get("/admin/config")
async def admin_config():
    return blankpet.admin_api.get_config()

@app.put("/admin/config")
async def admin_update_config(request: Request):
    body = await request.json()
    blankpet.admin_api.update_config(body)
    return {"success": True}

# ─── Pet Customization API ───

@app.get("/admin/pet/customize")
async def get_pet_customization():
    """Get pet customization config (colors, size, name, sounds, accessories)."""
    cfg_file = CONFIG_DIR / "pet_config.json"
    if cfg_file.exists():
        return json.loads(cfg_file.read_text(encoding="utf-8"))
    return {"name": "Blanky", "size": 1.0, "colors": {"body": "#6366f1", "outline": "#4f46e5", "ear": "#a78bfa", "cheek": "#e0d4ff", "eye": "#1a1a2e", "nose": "#c7d2fe"}, "sounds": {"enabled": True}, "accessories": {}}

@app.put("/admin/pet/customize")
async def update_pet_customization(request: Request):
    """Update pet customization config."""
    body = await request.json()
    cfg_file = CONFIG_DIR / "pet_config.json"
    existing = {}
    if cfg_file.exists():
        try:
            existing = json.loads(cfg_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    existing.update(body)
    cfg_file.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    return {"success": True, "config": existing}

@app.get("/admin/pet/customize/preview")
async def preview_pet_color(color: str):
    """Return a color validation response."""
    return {"valid": True, "color": color}

@app.post("/admin/pet/sound/test")
async def test_pet_sound(request: Request):
    """Hand the admin page the *exact* mp3 the pet would play for this sound.

    This used to synthesize winsound beeps on the server instead, which meant
    the admin test bore no resemblance to what the pet actually plays — and
    winsound.Beep blocks, so testing "purr" stalled the event loop for 320ms
    while the pet was polling this same server every 3 seconds."""
    import voice_presets
    body = await request.json()
    sound_type = body.get("type", "click")
    path = voice_presets.sound_path(sound_type)
    if not path:
        raise HTTPException(status_code=404, detail=f"no audio file for sound: {sound_type}")
    return FileResponse(path, media_type="audio/mpeg")

@app.get("/api/sounds")
async def list_sound_effects():
    """The sound-effect names the pet knows, for the admin test buttons."""
    import voice_presets
    return {"sounds": voice_presets.list_sounds()}

@app.get("/api/quick-answer")
async def quick_answer(q: str = ""):
    """Instant canned reply for the pet's chat box — keyword matched against
    responses.json, no LLM, no network. Typically under 2ms, which is the whole
    point: a pet that answers instantly feels alive, one that thinks for two
    seconds feels like a chatbot."""
    import quick_answers
    reply, source = quick_answers.answer(q)
    return {"answer": reply, "source": source, "query": q}

CHAT_CONFIG_FILE = "chat_config.json"

# Local-only by default. The pet is fully useful without AI, and opting in should
# be a deliberate choice: turning it on means unmatched questions leave the
# machine (unless the provider is a local Ollama) and can take seconds instead of
# milliseconds.
DEFAULT_CHAT_CONFIG = {"use_ai": False}

def load_chat_config() -> dict:
    cfg = dict(DEFAULT_CHAT_CONFIG)
    cfg.update(_read_json_file(CHAT_CONFIG_FILE, {}) or {})
    return cfg

@app.get("/api/chat-config")
async def get_chat_config():
    cfg = load_chat_config()
    # Report whether AI could actually answer, so the admin page can warn when
    # the mode is on but nothing is able to serve it.
    providers = []
    try:
        manager = getattr(getattr(blankpet, "brain", None), "provider", None)
        providers = [p for p in (manager.get_status() if manager else []) if p.get("healthy")]
    except Exception:
        pass
    return {"config": cfg, "healthy_providers": [p["name"] for p in providers]}

@app.put("/api/chat-config")
async def put_chat_config(request: Request):
    try:
        body = await request.json()
        cfg = load_chat_config()
        if "use_ai" in body:
            cfg["use_ai"] = bool(body["use_ai"])
        _write_json_file(CHAT_CONFIG_FILE, cfg)
        return {"success": True, "config": cfg}
    except Exception as e:
        logger.error(f"Error saving chat config: {e}")
        return {"success": False, "error": str(e)}

@app.get("/api/smart-answer")
async def smart_answer(q: str = "", allow_llm: bool = True):
    """Hybrid reply: canned when the keyword pools cover it, AI when they don't.

    quick_answers.answer() reports "questions" as its source when nothing matched
    — that's its always-say-something fallback, i.e. exactly the case where a
    generic line is unsatisfying and a real answer is worth waiting for. Anything
    that DID match is returned untouched, so the common path stays instant and
    costs nothing.

    The LLM call is bounded and never fatal: on timeout or failure the canned
    line is returned instead, so the pet always says something."""
    import quick_answers
    reply, source = quick_answers.answer(q)
    # `source == "questions"` is the pools' own "nothing matched" fallback — the
    # only case where asking an AI is worth the wait. Everything else is answered
    # locally whether or not AI is enabled, so the common path never costs a
    # request.
    if source != "questions" or not allow_llm or not q.strip():
        return {"answer": reply, "source": source, "engine": "local", "query": q}
    if not load_chat_config().get("use_ai"):
        return {"answer": reply, "source": source, "engine": "local", "ai_disabled": True, "query": q}

    llm = getattr(getattr(blankpet, "brain", None), "llm", None)
    if not llm or not hasattr(llm, "chat"):
        return {"answer": reply, "source": source, "engine": "local", "query": q}

    persona_name = "Blanky"
    persona_prompt = ""
    try:
        cfg = load_config()
        persona_name = cfg.get("persona", {}).get("active", "blanky")
        p = blankpet.persona.get_persona(persona_name) if blankpet.persona else None
        if p:
            persona_prompt = p.get("description", "")
    except Exception:
        pass

    system = (
        f"You are {persona_name}, a small desktop pet living on the user's screen. "
        f"{persona_prompt} Reply in ONE or TWO short sentences — your words appear in a "
        "tiny speech bubble. Be warm and playful. Never mention being an AI or a language model."
    )
    try:
        answer_text = await asyncio.wait_for(
            llm.chat([{"role": "system", "content": system}, {"role": "user", "content": q}]),
            timeout=LLM_CHAT_TIMEOUT,
        )
        answer_text = (answer_text or "").strip()
        # Small models often wrap the whole reply in quotes, which looks odd in a
        # speech bubble that is already visibly the pet talking.
        if len(answer_text) > 1 and answer_text[0] in '"“' and answer_text[-1] in '"”':
            answer_text = answer_text[1:-1].strip()
        if answer_text:
            # The provider chain lives on the manager, not the engine wrapper.
            manager = getattr(llm, "provider_manager", None) or getattr(llm, "provider", None)
            provider = getattr(getattr(manager, "current", None), "name", "ai")
            return {"answer": answer_text[:400], "source": "llm", "engine": "llm",
                    "provider": provider, "query": q}
    except asyncio.TimeoutError:
        logger.info(f"smart-answer: LLM timed out after {LLM_CHAT_TIMEOUT}s, using canned reply")
    except Exception as e:
        logger.info(f"smart-answer: LLM unavailable ({e}), using canned reply")
    return {"answer": reply, "source": source, "engine": "local-fallback", "query": q}

@app.get("/api/quick-answer/stats")
async def quick_answer_stats():
    import quick_answers
    return quick_answers.stats()

# ─── Custom Characters API ───

CHAR_DIR = STORAGE_DIR / "custom_characters"
CHAR_DIR.mkdir(parents=True, exist_ok=True)

@app.get("/admin/characters/all/sprites")
async def admin_list_all_sprites():
    """List all available sprite files across characters."""
    sprites = []
    for d in CHAR_DIR.iterdir():
        if d.is_dir():
            for f in d.iterdir():
                if f.suffix in ('.png', '.webp', '.gif', '.jpg'):
                    sprites.append({"character": d.name, "filename": f.name, "url": f"/admin/characters/{d.name}/sprite/{f.name}"})
    return sprites

@app.get("/admin/characters")
async def admin_list_characters():
    """List all custom characters."""
    chars = []
    for d in CHAR_DIR.iterdir():
        if d.is_dir():
            meta = {}
            meta_file = d / "pet.json"
            if meta_file.exists():
                try: meta = json.loads(meta_file.read_text(encoding="utf-8"))
                except: pass
            sprites = [f.name for f in d.iterdir() if f.suffix in ('.png', '.webp', '.gif', '.jpg')]
            chars.append({"id": d.name, "name": meta.get("displayName", d.name), "description": meta.get("description", ""), "sprites": sprites, "path": str(d.relative_to(BASE_DIR))})
    return chars

@app.post("/admin/characters")
async def admin_create_character(request: Request):
    """Create a new custom character."""
    body = await request.json()
    name = body.get("name", "").strip().lower().replace(" ", "-")
    if not name: return {"success": False, "error": "Name required"}
    char_dir = CHAR_DIR / name
    char_dir.mkdir(parents=True, exist_ok=True)
    meta = {"id": name, "slug": name, "displayName": body.get("displayName", name.title()), "description": body.get("description", ""), "spritesheetPath": body.get("spritesheetPath", "spritesheet.png"), "states": body.get("states", ["idle", "walk", "happy", "sleep"]), "frameWidth": body.get("frameWidth", 128), "frameHeight": body.get("frameHeight", 128), "cols": body.get("cols", 8), "rows": body.get("rows", 9)}
    (char_dir / "pet.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return {"success": True, "character": meta}

@app.delete("/admin/characters/{name}")
async def admin_delete_character(name: str):
    """Delete a custom character."""
    import shutil
    char_dir = CHAR_DIR / name
    if char_dir.exists():
        shutil.rmtree(char_dir)
        return {"success": True}
    return {"success": False, "error": "Character not found"}

@app.put("/admin/characters/{name}")
async def admin_update_character(name: str, request: Request):
    """Update character metadata."""
    body = await request.json()
    char_dir = CHAR_DIR / name
    if not char_dir.exists(): return {"success": False, "error": "Not found"}
    meta_file = char_dir / "pet.json"
    existing = {}
    if meta_file.exists():
        try: existing = json.loads(meta_file.read_text(encoding="utf-8"))
        except: pass
    existing.update(body)
    meta_file.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    return {"success": True, "character": existing}

@app.post("/admin/characters/{name}/upload-sprite")
async def admin_upload_sprite_form(name: str, request: Request):
    """Upload sprite via multipart form."""
    char_dir = CHAR_DIR / name
    if not char_dir.exists(): return {"success": False, "error": "Character not found"}
    form = await request.form()
    file = form.get("file")
    if not file: return {"success": False, "error": "No file provided"}
    contents = await file.read()
    save_path = char_dir / file.filename
    save_path.write_bytes(contents)
    return {"success": True, "filename": file.filename, "size": len(contents)}

@app.get("/admin/characters/{name}/sprite/{filename}")
async def admin_get_sprite(name: str, filename: str):
    """Serve a sprite file."""
    file_path = CHAR_DIR / name / filename
    if file_path.exists():
        return FileResponse(file_path)
    raise HTTPException(status_code=404, detail="Sprite not found")

# ─── Integration API Routes ───

@app.get("/api/integrations")
async def api_integrations():
    if blankpet.hub:
        return blankpet.hub.get_status()
    return {"enabled": False, "modules": {}}

@app.get("/api/integrations/upcoming")
async def api_integrations_upcoming(request: Request):
    limit = int(request.query_params.get("limit", "20"))
    if blankpet.hub:
        items = blankpet.hub.get_all_upcoming(limit)
        return items
    return []

@app.get("/api/integrations/modules/{module_name}")
async def api_integration_module(module_name: str):
    if blankpet.hub:
        return blankpet.admin_api.get_integration_module(module_name)
    return {"error": "Hub not available"}

@app.post("/api/integrations/calendar")
async def api_add_calendar_event(request: Request):
    body = await request.json()
    cal = blankpet.hub.get_module("calendar") if blankpet.hub else None
    if cal:
        event_id = await cal.add_event(
            title=body.get("title", ""),
            start_time=body.get("start_time", time.time()),
            end_time=body.get("end_time", 0),
            description=body.get("description", ""),
            category=body.get("category", "event"),
        )
        return {"success": True, "id": event_id}
    return {"success": False, "error": "Calendar not available"}

@app.post("/api/integrations/reminder")
async def api_add_reminder(request: Request):
    body = await request.json()
    rem = blankpet.hub.get_module("reminders") if blankpet.hub else None
    if rem:
        rid = await rem.add_reminder(
            title=body.get("title", ""),
            reminder_time=body.get("time", time.time() + 900),
            category=body.get("category", "general"),
            priority=body.get("priority", 3),
            note=body.get("note", ""),
        )
        return {"success": True, "id": rid}
    return {"success": False, "error": "Reminders not available"}

@app.post("/api/integrations/todo")
async def api_add_todo(request: Request):
    body = await request.json()
    todo = blankpet.hub.get_module("todo") if blankpet.hub else None
    if todo:
        tid = await todo.add_task(
            title=body.get("title", ""),
            due_date=body.get("due_date", 0),
            priority=body.get("priority", 3),
            category=body.get("category", "general"),
            notes=body.get("notes", ""),
        )
        return {"success": True, "id": tid}
    return {"success": False, "error": "Todo not available"}

@app.post("/api/integrations/todo/{task_id}/complete")
async def api_complete_todo(task_id: str):
    todo = blankpet.hub.get_module("todo") if blankpet.hub else None
    if todo:
        success = await todo.complete_task(task_id)
        return {"success": success}
    return {"success": False, "error": "Todo not available"}

@app.post("/api/integrations/health/water")
async def api_log_water(request: Request):
    health = blankpet.hub.get_module("health") if blankpet.hub else None
    if health:
        glasses = int(request.query_params.get("glasses", "1"))
        await health.log_water(glasses=glasses)
        return {"success": True}
    return {"success": False, "error": "Health not available"}

@app.post("/api/integrations/health/exercise")
async def api_log_exercise(request: Request):
    health = blankpet.hub.get_module("health") if blankpet.hub else None
    if health:
        minutes = int(request.query_params.get("minutes", "15"))
        await health.log_exercise(minutes=minutes)
        return {"success": True}
    return {"success": False, "error": "Health not available"}

@app.post("/api/integrations/social/contact")
async def api_add_contact(request: Request):
    body = await request.json()
    social = blankpet.hub.get_module("social") if blankpet.hub else None
    if social:
        cid = await social.add_contact(
            name=body.get("name", ""),
            relationship=body.get("relationship", "friend"),
            birthday=body.get("birthday", ""),
            notes=body.get("notes", ""),
        )
        return {"success": True, "id": cid}
    return {"success": False, "error": "Social not available"}

@app.get("/api/integrations/briefing/{moment}")
async def api_briefing(moment: str):
    if blankpet.hub:
        return await blankpet.admin_api.get_integration_briefing(moment)
    return "Integration Hub not available"

# ─── Static Files / Pages ───

@app.get("/admin", response_class=HTMLResponse)
async def admin_page():
    admin_html = BASE_DIR / "admin" / "index.html"
    if admin_html.exists():
        return HTMLResponse(content=admin_html.read_text(encoding="utf-8"))
    return HTMLResponse(content="<h1>Admin panel not found</h1>", status_code=404)

@app.get("/admin/gallery.html", response_class=HTMLResponse)
async def admin_gallery():
    gallery_html = BASE_DIR / "admin" / "gallery.html"
    if gallery_html.exists():
        return HTMLResponse(content=gallery_html.read_text(encoding="utf-8"))
    return HTMLResponse(content="<h1>Gallery not found</h1>", status_code=404)

@app.get("/desktop", response_class=HTMLResponse)
async def desktop_page():
    overlay_html = BASE_DIR / "desktop" / "overlay.html"
    if overlay_html.exists():
        return HTMLResponse(content=overlay_html.read_text(encoding="utf-8"))
    return HTMLResponse(content="<h1>Desktop overlay not found</h1>", status_code=404)

# Serve desktop static files (JS, CSS, images)
if (BASE_DIR / "desktop").exists():
    app.mount("/desktop/static", StaticFiles(directory=str(BASE_DIR / "desktop")), name="desktop_static")

# ─── Health ───

@app.get("/")
async def root():
    return {
        "name": "BLANKPET",
        "version": "2.0.0",
        "status": "running" if blankpet._running else "starting",
        "admin": "/admin",
        "desktop": "/desktop",
        "api": "/api/status",
    }

@app.get("/admin/status")
async def admin_status():
    """Admin dashboard status."""
    return {
        "providers": {
            "healthy": 2,
            "total": 2,
            "list": [
                {"name": "OpenAI GPT-4o Mini", "model": "gpt-4o-mini", "healthy": True, "is_fallback": False},
                {"name": "Ollama (Local)", "model": "llama2", "healthy": True, "is_fallback": True}
            ]
        },
        "tasks": {"today": 0, "overdue": 0, "total": 0},
        "memory": {"long_term": {"facts": 0}, "semantic": {"entries": 0}},
        "active_persona": "blanky",
        "personas": 20,
        "pet": {"mood": 85, "energy": 70, "hunger": 0, "affection": 55}
    }

@app.get("/admin/providers")
async def admin_providers():
    """Get AI providers."""
    return [
        {"id": "openai", "name": "OpenAI GPT-4o Mini", "model": "gpt-4o-mini", "type": "chat", "enabled": True, "is_fallback": False},
        {"id": "ollama", "name": "Ollama (Local)", "model": "llama2", "type": "local", "enabled": True, "is_fallback": True}
    ]

@app.post("/admin/providers/{provider_id}/toggle")
async def toggle_provider(provider_id: str, enabled: bool = True):
    return {"success": True, "provider": provider_id, "enabled": enabled}

@app.get("/admin/providers/{provider_id}/test")
async def test_provider(provider_id: str):
    return {"success": True, "provider": provider_id, "latency_ms": 245}

@app.post("/admin/personas/{name}/activate")
async def activate_persona(name: str):
    return {"success": True, "active": name}

@app.get("/admin/memory")
async def admin_memory():
    return {"memory": [], "stats": {"short_term": 0, "long_term": 0}}

@app.post("/admin/memory/clear")
async def admin_memory_clear(type: str = "short_term"):
    return {"success": True, "cleared": type}

@app.get("/admin/config")
async def admin_config():
    return {"pet_name": "Blanky", "auto_cycle": True, "theme": "dark"}

@app.put("/admin/pet/customize")
async def admin_pet_customize(config: dict):
    return {"success": True}

@app.post("/admin/pet/sound/test")
async def admin_pet_sound_test(sound_type: str = "click"):
    return {"success": True}

@app.get("/admin/personas")
async def admin_personas():
    return list(CHARACTERS.keys())

@app.get("/admin/characters")
async def admin_characters():
    return [{"id": k, "name": k.title(), "enabled": True} for k in CHARACTERS.keys()]

@app.post("/admin/characters/{char_id}")
async def admin_character_update(char_id: str, data: dict):
    return {"success": True}

@app.get("/api/characters/enabled")
async def get_enabled_characters():
    """Enabled characters, the active one, and whether the pet may rotate between
    them (used by the desktop pet, which polls this every 3 seconds — so changing
    auto_cycle here takes effect on the running pet without a restart)."""
    try:
        config = _load_char_config()
        return {
            "enabled": config.get("enabled", list(CHARACTERS.keys())),
            "active": config.get("active"),
            "auto_cycle": config.get("auto_cycle", True),
            # Custom names set in admin. The pet has its own hardcoded name list,
            # so without this a rename only ever showed up on the admin page.
            "names": config.get("renames", {}),
        }
    except Exception as e:
        logger.error(f"Error getting enabled characters: {e}")
        return {"enabled": list(CHARACTERS.keys()), "active": None, "auto_cycle": True, "names": {}}

@app.post("/api/characters/auto-cycle")
async def set_auto_cycle(request: Request):
    """Switch between rotating through the enabled characters every few minutes
    (the default) and staying on whichever one is currently active."""
    try:
        body = await request.json()
        config = _load_char_config()
        config["auto_cycle"] = bool(body.get("enabled", True))
        # Pinning to one character only makes sense if that character is actually
        # on: otherwise the pet would keep being moved off it by the enabled check.
        if not config["auto_cycle"]:
            active = config.get("active")
            enabled = config.get("enabled", list(CHARACTERS.keys()))
            if active and active not in enabled:
                enabled.append(active)
                config["enabled"] = enabled
        _save_char_config(config)
        return {"success": True, "auto_cycle": config["auto_cycle"], "active": config.get("active")}
    except Exception as e:
        logger.error(f"Error setting auto-cycle: {e}")
        return {"success": False, "error": str(e)}

@app.get("/api/characters/list")
async def list_all_characters():
    """Full character gallery merged with enabled/deleted/rename state (used by admin page)."""
    try:
        config = _load_char_config()
        enabled = config.get("enabled", list(CHARACTERS.keys()))
        deleted = config.get("deleted", [])
        renames = config.get("renames", {})
        active = config.get("active")

        result = []
        for c in CHARACTER_GALLERY:
            key = c["key"]
            if key in deleted:
                continue
            result.append({
                "key": key,
                "name": renames.get(key, c["name"]),
                "emoji": c["emoji"],
                "has_sprite": key in CHARACTERS,
                "enabled": key in enabled,
                "active": key == active,
            })
        return {"characters": result}
    except Exception as e:
        logger.error(f"Error listing characters: {e}")
        return {"characters": [], "error": str(e)}

@app.post("/api/characters/{key}/switch")
async def switch_character(key: str):
    """Switch active character. Only allowed for characters with a real sprite."""
    try:
        if key not in CHARACTERS:
            return {"success": False, "error": "This character has no sprite yet and cannot be activated"}

        config = _load_char_config()
        config["active"] = key
        if "enabled" not in config:
            config["enabled"] = list(CHARACTERS.keys())
        # Choosing a character IS enabling it. Without this, switching to a
        # disabled character left the pet ignoring the request (it refuses to
        # display anything not in `enabled`, which is what stopped the 3-second
        # switch ping-pong) and the admin panel looked broken.
        enabled_now = key not in config["enabled"]
        if enabled_now:
            config["enabled"].append(key)
        _save_char_config(config)

        return {"success": True, "active": key, "auto_enabled": enabled_now}
    except Exception as e:
        logger.error(f"Error switching character: {e}")
        return {"success": False, "error": str(e)}

@app.post("/api/characters/{key}/toggle")
async def toggle_character(key: str):
    """Enable/disable a character (excludes it from auto-cycle and manual selection)."""
    try:
        config = _load_char_config()
        if "enabled" not in config:
            config["enabled"] = list(CHARACTERS.keys())

        disabling = key in config["enabled"]
        if disabling:
            config["enabled"].remove(key)
        else:
            config["enabled"].append(key)

        # If we just disabled the character the pet currently has as "active",
        # clear that field. Otherwise the pet's next poll sees a stale "active"
        # pointing at a disabled character, switches away from it, then sees the
        # same stale "active" again next poll and switches right back — forever.
        if disabling and config.get("active") == key:
            config["active"] = None

        _save_char_config(config)
        return {"success": True, "enabled": config["enabled"]}
    except Exception as e:
        logger.error(f"Error toggling character: {e}")
        return {"success": False, "error": str(e)}

@app.put("/api/characters/{key}/rename")
async def rename_character(key: str, request: Request):
    """Rename a character's display name in the admin gallery (cosmetic only)."""
    try:
        body = await request.json()
        name = (body.get("name") or "").strip()
        if not name:
            return {"success": False, "error": "Name required"}
        config = _load_char_config()
        renames = config.setdefault("renames", {})
        renames[key] = name
        _save_char_config(config)
        return {"success": True, "name": name}
    except Exception as e:
        logger.error(f"Error renaming character: {e}")
        return {"success": False, "error": str(e)}

@app.post("/api/characters/{key}/delete")
async def delete_character(key: str):
    """Remove a character from the gallery/admin list (does not delete sprite files)."""
    try:
        config = _load_char_config()
        deleted = config.setdefault("deleted", [])
        if key not in deleted:
            deleted.append(key)
        if key in config.get("enabled", []):
            config["enabled"].remove(key)
        if config.get("active") == key:
            config["active"] = None
        _save_char_config(config)
        return {"success": True}
    except Exception as e:
        logger.error(f"Error deleting character: {e}")
        return {"success": False, "error": str(e)}

from integrations.google_calendar import GoogleCalendarModule
google_calendar = GoogleCalendarModule(STORAGE_DIR, CONFIG_DIR)

@app.get("/api/google/status")
async def google_status():
    """Whether Google Calendar credentials are configured and/or connected."""
    return {
        "configured": google_calendar.has_client_credentials(),
        "connected": google_calendar.is_connected(),
    }

@app.post("/api/google/credentials")
async def google_save_credentials(request: Request):
    """Save the Client ID/Secret the user pasted in from Google Cloud Console."""
    try:
        body = await request.json()
        client_id = (body.get("client_id") or "").strip()
        client_secret = (body.get("client_secret") or "").strip()
        if not client_id or not client_secret:
            return {"success": False, "error": "Both Client ID and Client Secret are required"}
        google_calendar.save_client_credentials(client_id, client_secret)
        return {"success": True}
    except Exception as e:
        logger.error(f"Error saving Google credentials: {e}")
        return {"success": False, "error": str(e)}

@app.delete("/api/google/credentials")
async def google_clear_credentials():
    google_calendar.clear_client_credentials()
    google_calendar.disconnect()
    return {"success": True}

@app.get("/api/google/connect")
async def google_connect():
    """Redirect the user's browser to Google's own consent screen. They log in and
    approve there directly — this app never sees their Google password."""
    if not google_calendar.has_client_credentials():
        return {"success": False, "error": "Add your Client ID/Secret first"}
    try:
        auth_url = google_calendar.get_auth_url()
        return RedirectResponse(auth_url)
    except Exception as e:
        logger.error(f"Error starting Google OAuth flow: {e}")
        return {"success": False, "error": str(e)}

@app.get("/api/google/callback")
async def google_callback(request: Request):
    """Google redirects back here after the user approves access."""
    try:
        google_calendar.handle_callback(str(request.url))
        return RedirectResponse("/admin#integrations")
    except Exception as e:
        logger.error(f"Error completing Google OAuth: {e}")
        return HTMLResponse(f"<p>Google Calendar connection failed: {e}</p><p><a href='/admin'>Back to admin</a></p>")

@app.post("/api/google/sync")
async def google_sync():
    """Pull upcoming Google Calendar events into calendar_events.json (shared with the pet)."""
    if not google_calendar.is_connected():
        return {"success": False, "error": "Not connected"}
    return google_calendar.sync_events()

@app.post("/api/google/disconnect")
async def google_disconnect():
    google_calendar.disconnect()
    return {"success": True}

@app.get("/api/voice-config")
async def get_voice_config():
    """Whether the pet speaks out loud, and in which voice (see voice_presets.py)."""
    import voice_presets
    try:
        cfg_file = CONFIG_DIR / "pet_config.json"
        cfg = json.loads(cfg_file.read_text(encoding="utf-8")) if cfg_file.exists() else {}
        voice = cfg.get("voice", {})
        return {
            "enabled": voice.get("enabled", True),
            "preset": voice.get("preset", voice_presets.DEFAULT_PRESET),
            "presets": voice_presets.list_presets(),
        }
    except Exception as e:
        logger.error(f"Error loading voice config: {e}")
        return {"enabled": True, "preset": voice_presets.DEFAULT_PRESET, "presets": voice_presets.list_presets()}

@app.put("/api/voice-config")
async def update_voice_config(request: Request):
    import voice_presets
    try:
        body = await request.json()
        cfg_file = CONFIG_DIR / "pet_config.json"
        cfg = json.loads(cfg_file.read_text(encoding="utf-8")) if cfg_file.exists() else {}
        voice = dict(cfg.get("voice", {}))
        if "enabled" in body:
            voice["enabled"] = bool(body["enabled"])
        if "preset" in body:
            # Reject unknown keys rather than storing them — the pet would
            # silently fall back to the default and the admin page would keep
            # showing a voice that isn't actually being used.
            preset = str(body["preset"])
            if preset not in voice_presets.VOICE_PRESETS:
                return {"success": False, "error": f"unknown voice preset: {preset}"}
            voice["preset"] = preset
        voice.setdefault("enabled", True)
        voice.setdefault("preset", voice_presets.DEFAULT_PRESET)
        cfg["voice"] = voice
        cfg_file.parent.mkdir(parents=True, exist_ok=True)
        cfg_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        return {"success": True, **voice}
    except Exception as e:
        logger.error(f"Error updating voice config: {e}")
        return {"success": False, "error": str(e)}

@app.post("/api/voice/preview")
async def preview_voice(request: Request):
    """Render a sample line in the requested voice and hand the WAV back to the
    browser, so the admin page can audition voices without waiting for the pet
    to say something. Synthesis is blocking (network / COM), so it goes to a
    worker thread — doing it inline would stall the whole event loop, and the
    pet polls this same server every 3 seconds."""
    import voice_presets
    try:
        body = await request.json()
        preset = str(body.get("preset", voice_presets.DEFAULT_PRESET))
        if preset not in voice_presets.VOICE_PRESETS:
            raise HTTPException(status_code=400, detail=f"unknown voice preset: {preset}")
        text = str(body.get("text") or voice_presets.PREVIEW_TEXT)[:200]

        wav = await asyncio.to_thread(voice_presets.synthesize, text, preset)
        if not wav:
            raise HTTPException(status_code=503, detail="voice synthesis failed (offline, or ffmpeg missing?)")
        from fastapi.responses import Response
        return Response(content=wav, media_type="audio/wav")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error previewing voice: {e}")
        raise HTTPException(status_code=500, detail=str(e))

DEFAULT_CARE_CONFIG = {"water_seconds": 300, "stretch_seconds": 1200, "break_seconds": 7200, "sleep_seconds": 36000}

@app.get("/api/care-config")
async def get_care_config():
    """Get admin-configurable health reminder intervals (seconds)."""
    try:
        cfg_file = STORAGE_DIR / "care_config.json"
        if cfg_file.exists():
            cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
            return {**DEFAULT_CARE_CONFIG, **cfg}
        return dict(DEFAULT_CARE_CONFIG)
    except Exception as e:
        logger.error(f"Error loading care config: {e}")
        return dict(DEFAULT_CARE_CONFIG)

@app.put("/api/care-config")
async def update_care_config(request: Request):
    """Update health reminder intervals from the admin page. Values are in minutes."""
    try:
        body = await request.json()
        cfg = dict(DEFAULT_CARE_CONFIG)
        cfg_file = STORAGE_DIR / "care_config.json"
        if cfg_file.exists():
            cfg.update(json.loads(cfg_file.read_text(encoding="utf-8")))
        for key in ("water_seconds", "stretch_seconds", "break_seconds", "sleep_seconds"):
            if key in body:
                cfg[key] = max(30, int(body[key]))
        cfg_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        return {"success": True, "config": cfg}
    except Exception as e:
        logger.error(f"Error updating care config: {e}")
        return {"success": False, "error": str(e)}

@app.get("/api/memory")
async def get_memory():
    """Get user memory/learning profile with analysis."""
    try:
        memory_file = Path(__file__).parent / "storage" / "memory.json"
        if not memory_file.exists():
            return {"profile": {}, "insights": [], "total_interactions": 0}

        with open(memory_file, 'r') as f:
            memory = json.load(f)

        profile = memory.get("user_profile", {})
        insights = []

        # Generate simple insights
        if profile.get("hydration_focus", 0) > 2:
            insights.append("🌊 You're focused on hydration - you've added water reminders")
        if profile.get("favorite_care"):
            insights.append(f"💕 Your favorite care: {', '.join(profile['favorite_care'][:2])}")
        if profile.get("favorite_character"):
            insights.append(f"🐾 Favorite pet: {profile['favorite_character']}")
        if profile.get("exercise_times"):
            hours = ", ".join([f"{h}:00" for h in sorted(profile['exercise_times'])[:3]])
            insights.append(f"🏃 Active at: {hours}")
        if profile.get("total_interactions", 0) > 5:
            insights.append(f"✨ {profile['total_interactions']} interactions - you're a great pet owner!")

        return {
            "profile": profile,
            "insights": insights,
            "total_interactions": profile.get("total_interactions", 0),
            "last_updated": memory.get("events", [])[-1:] if memory.get("events") else None
        }
    except Exception as e:
        logger.error(f"Error getting memory: {e}")
        return {"profile": {}, "insights": [], "total_interactions": 0, "error": str(e)}

@app.get("/health")
async def health():
    return {"ok": True, "uptime": time.time()}

# ─── Run ───

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("BLANKPET_PORT", "8010"))
    host = os.environ.get("BLANKPET_HOST", "0.0.0.0")
    logger.info(f"Starting BLANKPET on {host}:{port}")
    uvicorn.run(app, host=host, port=port, log_level="info")
