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
import os, sys, json, time, logging, asyncio, argparse, subprocess
from pathlib import Path
from contextlib import asynccontextmanager

BASE_DIR = Path(__file__).resolve().parent
CONFIG_DIR = BASE_DIR / "config"
STORAGE_DIR = BASE_DIR / "storage"
os.chdir(str(BASE_DIR))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler(BASE_DIR / "storage" / "blankpet.log", "a")],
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
        active = self.config.get("persona", {}).get("active", "default")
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
    yield
    await blankpet.shutdown()

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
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

@app.post("/admin/providers")
async def admin_add_provider(request: Request):
    body = await request.json()
    providers_file = CONFIG_DIR / "providers.json"
    try:
        data = json.loads(providers_file.read_text(encoding="utf-8")) if providers_file.exists() else {"providers": []}
        data["providers"].append(body)
        providers_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}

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
    """Play a test sound effect."""
    body = await request.json()
    sound_type = body.get("type", "click")
    try:
        import winsound
        if sound_type == "click":
            winsound.Beep(800, 100)
        elif sound_type == "purr":
            for f in [300, 350, 300, 250]:
                winsound.Beep(f, 80)
        elif sound_type == "bark":
            winsound.Beep(600, 50)
            winsound.Beep(800, 100)
        elif sound_type == "chirp":
            for f in [1000, 1200, 1400, 1200]:
                winsound.Beep(f, 60)
        else:
            winsound.Beep(500, 100)
        return {"success": True, "sound": sound_type}
    except ImportError:
        return {"success": False, "error": "winsound not available"}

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
