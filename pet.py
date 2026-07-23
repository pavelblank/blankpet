"""
BLANKPET — Advanced Floating Desktop Pet
==========================================
Click pet: opens menu. Right-click: full menu.
Change persona, chat, add tasks/reminders/events, open admin, stop pet.
14 unique character looks — each a completely different animal!
"""
import sys, os, threading, time, json, math, random, urllib.request, webbrowser
from pathlib import Path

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
    "monkey": "monkey", "piggy": "pig",
    "ducky": "duck", "pony": "horse",
    "slinky": "snake", "goaty": "goat",
    "oxi": "ox", "ratty": "rat",
    "rooster": "rooster", "mecha": "copet-mecha",
    "neo": "copet-neo", "nia": "copet-nia",
    "djfuzz": "dj-fuzz", "goku": "goku",
    "nova": "rabbit", "ember": "dragon",
    "blanky": "orange-cat", "luna": "orange-cat",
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

def play_sound(sound_type):
    """Play a sound effect. Non-blocking, runs in background thread."""
    def _play():
        try:
            cfg = _load_sound_config()
            if not cfg.get("sounds", {}).get("enabled", True): return
            if not _HAS_SOUND: return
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
            elif sound_type == "crunch":
                for f in [400, 300, 500, 350]:
                    winsound.Beep(f, 40)
            elif sound_type == "snore":
                winsound.Beep(200, 200)
                winsound.Beep(150, 300)
            elif sound_type == "happy":
                for f in [500, 600, 800]:
                    winsound.Beep(f, 80)
            elif sound_type == "sad":
                for f in [400, 300, 200]:
                    winsound.Beep(f, 150)
            else:
                winsound.Beep(500, 100)
        except: pass
    threading.Thread(target=_play, daemon=True).start()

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
def execute_command(action, value):
    now = int(time.time())
    cmds = {
        "task": lambda: api_call("/api/integrations/todo", "POST", {"title": value, "priority": 3, "category": "general"}),
        "reminder": lambda: api_call("/api/integrations/reminder", "POST", {"title": value, "time": now + 900, "priority": 3, "category": "general"}),
        "event": lambda: api_call("/api/integrations/calendar", "POST", {"title": value, "start_time": now + 3600, "category": "event"}),
        "water": lambda: api_call("/api/integrations/health/water?glasses=1", "POST"),
        "exercise": lambda: api_call("/api/integrations/health/exercise?minutes=15", "POST"),
    }
    if action in cmds:
        r = cmds[action]()
        return f"{action.title()} done!" if r.get("success") else "Failed"
    if action == "show_tasks":
        r = api_call("/api/integrations/modules/todo")
        tasks = [t for t in r.get("tasks", []) if not t.get("completed")]
        return f"{len(tasks)} tasks: " + ", ".join(t["title"] for t in tasks[:3]) if tasks else "No tasks!"
    if action == "show_reminders":
        r = api_call("/api/integrations/upcoming?limit=10")
        items = r if isinstance(r, list) else []
        return f"{len(items)} reminders: " + ", ".join(i.get("title", "") for i in items[:3]) if items else "No reminders!"
    if action == "show_events":
        r = api_call("/api/integrations/modules/calendar")
        events = r.get("events", [])
        return f"{len(events)} events: " + ", ".join(e["title"] for e in events[:3]) if events else "No events!"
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
}

def get_random_message(mood):
    """Pick a random message category weighted by pet mood."""
    if mood == "sleepy":
        categories = ["greetings", "jokes", "idle_facts", "tips", "motivational"]
        weights = [2, 3, 4, 1, 2]
    elif mood == "excited":
        categories = ["news", "sports", "tech", "jokes", "motivational", "questions"]
        weights = [3, 3, 3, 2, 2, 2]
    elif mood == "happy":
        categories = ["jokes", "news", "tech", "tips", "motivational", "idle_facts"]
        weights = [3, 2, 2, 2, 3, 2]
    elif mood == "love":
        categories = ["greetings", "questions", "motivational", "tips", "reminders"]
        weights = [3, 3, 3, 1, 2]
    elif mood == "sad":
        categories = ["motivational", "jokes", "idle_facts", "greetings"]
        weights = [4, 3, 2, 2]
    else:  # neutral
        categories = ["greetings", "news", "tech", "sports", "reminders", "tips", "jokes", "questions", "idle_facts", "motivational"]
        weights = [2, 2, 2, 1, 2, 2, 2, 2, 2, 2]
    cat = random.choices(categories, weights=weights, k=1)[0]
    if HAS_RESPONSES:
        try:
            selector = get_response_selector()
            return selector._get_random_from_category(cat) or random.choice(AUTO_MESSAGES[cat])
        except:
            return random.choice(AUTO_MESSAGES[cat])
    return random.choice(AUTO_MESSAGES[cat])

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
    "piggy":    {"body": "#F48FB1", "outline": "#D81B60", "ear": "#FCE4EC", "shape": "pig", "cheek": "#FCE4EC", "belly": "#FCE4EC", "nose": "#E91E63"},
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
    {"key": "piggy",       "name": "Piggy",       "emoji": "🐷"},
    {"key": "ducky",       "name": "Ducky",       "emoji": "🦆"},
    {"key": "pony",        "name": "Pony",        "emoji": "🐴"},
    {"key": "slinky",      "name": "Slinky",      "emoji": "🐍"},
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
        # Pick new activity — more frequent transitions for livelier pet
        if now - self.activity_timer > self.activity_duration:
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
                speed = random.uniform(2, 5)  # Reduced from 6-14
                self.vel_x = speed * random.choice([-1, 1])
                self.vel_y = random.uniform(-1, 1)  # Reduced from -4 to 4
                self.facing = 1 if self.vel_x > 0 else -1
        elif self.activity == "spinning":
            self.walking = True
            self.dance_angle += 0.1
            self.vel_x = 6 * math.cos(self.dance_angle)  # Reduced from 14
            self.vel_y = 4 * math.sin(self.dance_angle)  # Reduced from 10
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
    root.geometry(f"{W}x{H}+{sw-W-50}+{sh-H-100}")

    # ─── Visibility Guardian ───
    # Periodically ensures pet window is ALWAYS visible & on top
    def keep_visible():
        """Pet guardian: never let the window hide or go off-screen."""
        try:
            # Force window to stay on top (some apps override -topmost)
            root.attributes("-topmost", True)
            root.lift()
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

    current_pet = load_last_pet()
    char_cache = [CHARACTERS[current_pet]]; char_name = [current_pet]
    save_current_pet(current_pet)

    def refresh_char():
        c, n = get_active_character()
        char_cache[0] = c; char_name[0] = n

    def draw():
        # DELETE all EXCEPT bubble (let show_bubble() manage bubble timing)
        for item in canvas.find_all():
            if "bubble" not in canvas.gettags(item):
                canvas.delete(item)
        # Movement update
        if pet.walking:
            pet.pos_x += pet.vel_x
            pet.pos_y += pet.vel_y
            # STRICT bounds to keep sprite fully visible (96x104 scaled sprite)
            # Sprite half-width=48, half-height=52
            # Horizontal: sprite must be within canvas 0-220
            # cx ranges from 110-62 to 110+62 = 48 to 172
            # So pos_x ranges from -62 to 62
            if pet.pos_x > 60: pet.pos_x = 60; pet.vel_x = -abs(pet.vel_x) * 0.5; pet.facing = -1
            if pet.pos_x < -60: pet.pos_x = -60; pet.vel_x = abs(pet.vel_x) * 0.5; pet.facing = 1
            # Vertical: cy = 180 + pos_y - jump_y
            # Must keep 52 <= cy <= 248
            # When jump_y=0: -128 <= pos_y <= 68
            # When jump_y up to 20: -108 <= pos_y <= 68
            if pet.pos_y > 65: pet.pos_y = 65; pet.vel_y = -abs(pet.vel_y) * 0.5
            if pet.pos_y < -100: pet.pos_y = -100; pet.vel_y = abs(pet.vel_y) * 0.5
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
                sprite_ok = render_pet_sprite(canvas, cx, cy, sprite_name, mood, is_blink, is_sleep, auto, pet.activity or "idle", int(pet.tick % 8))
                if sprite_ok:
                    sprite_rendered = True
                # DEBUG: Log when sprite fails
                else:
                    with open("debug.log", "a") as f:
                        f.write(f"[SPRITE FAIL] char={sprite_name}, frame={int(pet.tick % 8)}, activity={pet.activity}\n")
            except Exception as e:
                # DEBUG: Log exceptions
                with open("debug.log", "a") as f:
                    f.write(f"[SPRITE ERROR] {e}\n")
                pass
        # Canvas fallback — only if sprite wasn't available
        drawn = sprite_rendered  # Mark as drawn if sprite succeeded
        if not sprite_rendered:
            try:
                draw_character(canvas, cx, cy, char_cache[0], mood, is_blink, is_sleep, auto)
                drawn = True
            except Exception as e:
                with open("debug.log", "a") as f:
                    f.write(f"[CANVAS FAIL] {e}\n")
                pass

        # GUARANTEED SAFETY NET - if NOTHING was drawn, draw a simple circle
        if not drawn and not sprite_rendered:
            with open("debug.log", "a") as f:
                f.write(f"[FALLBACK DRAW] Using guaranteed fallback\n")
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
    def show_bubble(text, dur=None, sound=None):
        if sound: play_sound(sound)
        canvas.delete("bubble")
        # Calculate bubble dimensions for large messages
        words = text.split(); lines, line = [], ""
        max_chars_per_line = 40  # Increased for wider window
        for w in words:
            if len(line + " " + w) > max_chars_per_line:
                lines.append(line.strip()); line = w
            else:
                line = line + " " + w if line else w
        if line: lines.append(line.strip())
        num_lines = len(lines)  # No hard line limit, expand as needed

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

        canvas.create_rectangle(12, by, W-12, by+bh, fill="white", outline="#ddd", tags="bubble", width=2)
        canvas.create_polygon(W//2-5, by+bh, W//2+5, by+bh, W//2, by+bh+12, fill="white", tags="bubble")
        canvas.create_text(W//2, by+bh//2, text="\n".join(lines), fill="#1a1a2e", font=("Segoe UI", 11, "bold"), tags="bubble", width=W-40)
        if bubble_t[0]: root.after_cancel(bubble_t[0])
        bubble_t[0] = root.after(dur, lambda: canvas.delete("bubble"))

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
        pet.state = "thinking"
        play_sound("click")
        def run():
            result = execute_command(action, value)
            root.after(0, lambda: show_bubble(result))  # Auto-duration based on length
            root.after(0, lambda: setattr(pet, "state", "happy"))
            root.after(11000, lambda: setattr(pet, "state", pet.compute_state()))
        threading.Thread(target=run, daemon=True).start()

    # Chat - PERSISTENT WINDOW (stays open)
    chat_win = [None]
    chat_text = [None]
    def toggle_chat():
        if chat_win[0] and chat_win[0].winfo_exists():
            chat_win[0].destroy(); chat_win[0] = None; chat_text[0] = None
            return
        # Create persistent chat window (positioned to the right of pet or center if not enough space)
        cw = tk.Toplevel(root)
        cw.overrideredirect(True)
        cw.attributes("-topmost", True)
        # Position: try right side first, fallback to left or center
        pet_x = root.winfo_x()
        pet_y = root.winfo_y()
        screen_w = root.winfo_screenwidth()
        chat_w, chat_h = 400, 300
        # If pet is on right half of screen, position chat to the left
        if pet_x > screen_w // 2:
            chat_x = max(10, pet_x - chat_w - 20)
        else:
            # Position to the right (280 is current pet window width)
            chat_x = min(pet_x + 280 + 20, screen_w - chat_w - 10)
        # Clamp Y to screen bounds
        chat_y = max(10, min(pet_y, root.winfo_screenheight() - chat_h - 10))
        cw.geometry(f"{chat_w}x{chat_h}+{int(chat_x)}+{int(chat_y)}")
        cw.configure(bg="#1a1a24")

        # Title
        title = tk.Label(cw, text="Chat with Pet", bg="#2a2a3a", fg="white", font=("Segoe UI", 10, "bold"), pady=8)
        title.pack(fill="x")

        # Conversation display (canvas for comic-style bubbles)
        canvas_frame = tk.Frame(cw, bg="#1a1a24")
        canvas_frame.pack(fill="both", expand=True, padx=8, pady=8)

        # Scrollable canvas for messages
        canvas_scroll = tk.Canvas(canvas_frame, bg="#1a1a24", highlightthickness=0)
        scrollbar = tk.Scrollbar(canvas_frame, orient="vertical", command=canvas_scroll.yview)
        scrollable_frame = tk.Frame(canvas_scroll, bg="#1a1a24")
        scrollable_frame.bind("<Configure>", lambda e: canvas_scroll.configure(scrollregion=canvas_scroll.bbox("all")))
        canvas_scroll.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas_scroll.configure(yscrollcommand=scrollbar.set)
        canvas_scroll.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        chat_text[0] = scrollable_frame

        # Input and send button
        input_frame = tk.Frame(cw, bg="#1a1a24")
        input_frame.pack(fill="x", padx=8, pady=8)
        entry = tk.Entry(input_frame, font=("Segoe UI", 11), bg="#22222e", fg="white", insertbackground="white", bd=1, relief="solid")
        entry.pack(side="left", fill="both", expand=True, padx=(0, 8))

        def add_message(who, msg):
            """Add message as comic-style speech bubble."""
            is_user = (who == "You")

            # Create message bubble frame
            bubble = tk.Frame(scrollable_frame, bg="#1a1a24")
            bubble.pack(fill="x", pady=6)

            # Message text with word wrap
            max_width = 35
            words = msg.split()
            lines = []
            current = ""
            for word in words:
                if len(current) + len(word) + 1 <= max_width:
                    current += (" " if current else "") + word
                else:
                    if current: lines.append(current)
                    current = word
            if current: lines.append(current)
            wrapped_text = "\n".join(lines)

            if is_user:
                # User message - RIGHT side (blue bubble)
                label = tk.Label(bubble, text=wrapped_text, bg="#6366f1", fg="white",
                                font=("Segoe UI", 9), padx=10, pady=6, wraplength=250, justify="left")
                label.pack(anchor="e", padx=(0, 12))
            else:
                # Pet message - LEFT side (green bubble)
                label = tk.Label(bubble, text=wrapped_text, bg="#22c55e", fg="black",
                                font=("Segoe UI", 9), padx=10, pady=6, wraplength=250, justify="left")
                label.pack(anchor="w", padx=(12, 0))

            # Auto-scroll to bottom
            canvas_scroll.yview_moveto(1)

        def send(e=None):
            msg = entry.get().strip()
            if not msg: return
            entry.delete(0, "end")

            # Show user message immediately
            add_message("You", msg)
            pet.state = "thinking"
            last_chat_time[0] = time.time()

            # Get response instantly (cached)
            try:
                lower = msg.lower()
                if "task" in lower: response = execute_command("task", msg.split(" ", 2)[-1] if len(msg.split()) > 2 else msg)
                elif "remind" in lower: response = execute_command("reminder", msg.split(" ", 2)[-1] if len(msg.split()) > 2 else msg)
                elif "event" in lower: response = execute_command("event", msg.split(" ", 2)[-1] if len(msg.split()) > 2 else msg)
                elif "water" in lower: response = execute_command("water", "")
                elif "exercise" in lower: response = execute_command("exercise", "")
                elif "briefing" in lower or "morning" in lower: response = execute_command("briefing", "morning")
                elif "help" in lower: response = execute_command("help", "")
                else: response = execute_command("chat", msg)
            except Exception as ex:
                response = f"Oops: {str(ex)[:40]}"

            # Show pet response immediately
            root.after(100, lambda r=response: add_message("Pet", r))
            root.after(0, lambda: show_bubble(response))
            root.after(0, lambda: setattr(pet, "state", "happy"))
            root.after(2000, lambda: setattr(pet, "state", pet.compute_state()))

        close_btn = tk.Button(input_frame, text="✕ Close", bg="#6b7280", fg="white", font=("Segoe UI", 9),
                             command=lambda: (cw.destroy(), chat_win.__setitem__(0, None)), bd=0, relief="flat", padx=8, pady=4)
        close_btn.pack(side="right", padx=(4, 0))

        send_btn = tk.Button(input_frame, text="Send", bg="#6366f1", fg="white", font=("Segoe UI", 9, "bold"),
                            command=send, bd=0, relief="flat", padx=12, pady=4)
        send_btn.pack(side="right", padx=(0, 4))

        entry.bind("<Return>", send)
        entry.bind("<Escape>", lambda e: (cw.destroy(), chat_win.__setitem__(0, None)))
        entry.focus_set()
        chat_win[0] = cw

    def do_action(action):
        last_chat_time[0] = time.time()  # don't interrupt after action
        pet.state = "thinking"

        # INSTANT actions (no API calls needed) - execute immediately
        instant_actions = {"greet", "feed", "play", "rest", "help", "open_admin"}

        if action in instant_actions:
            # Fast path - no threading needed
            try:
                if action == "feed": result = "Nom nom!"; pet.boost("feed")
                elif action == "play": result = "Yay! Playing!"; pet.boost("play")
                elif action == "rest": result = "Nap time..."; pet.state = "sleep"
                elif action == "help": result = execute_command("help", "")
                elif action == "greet": result = execute_command("greet", "")
                elif action == "open_admin":
                    try: webbrowser.open("http://127.0.0.1:8010/admin")
                    except: pass
                    result = "Admin opened!"
                else: result = "Unknown"
            except: result = "Error"
            # Show result IMMEDIATELY (no thread delay)
            show_bubble(result)
            root.after(0, lambda: setattr(pet, "state", "happy"))
            root.after(2000, lambda: setattr(pet, "state", pet.compute_state()))
            return

        # SLOW actions (API calls) - use threading to avoid blocking UI
        def run():
            try:
                if action == "water": result = execute_command("water", "")
                elif action == "exercise": result = execute_command("exercise", "")
                elif action == "show_tasks": result = execute_command("show_tasks", "")
                elif action == "show_reminders": result = execute_command("show_reminders", "")
                elif action == "show_events": result = execute_command("show_events", "")
                elif action == "briefing": result = execute_command("briefing", "morning")
                elif action == "status": result = execute_command("status", "")
                elif action.startswith("persona_"):
                    key = action.replace("persona_", "")
                    if key not in CHARACTERS:
                        result = f"Unknown persona: {key}"
                    else:
                        char_cache[0] = CHARACTERS[key]; char_name[0] = key; last_persona[0] = key
                        save_current_pet(key)  # Save pet choice
                        last_persona_switch[0] = time.time()
                        # Reset sprite cache to force immediate reload
                        if HAS_SPRITES:
                            try:
                                handler = get_pet_sprite_handler()
                                handler.last_character = None
                            except: pass
                        root.after(0, refresh_char)  # Immediate refresh on next frame
                        try:
                            r = api_call(f"/admin/personas/{key}/activate", "POST")
                        except: pass
                        result = f"Switched to {CHARACTERS[key].get('shape', key).title()} {key.title()}!"
                elif action == "delete_task":
                    r = api_call("/api/integrations/modules/todo")
                    tasks = [t for t in r.get("tasks", []) if not t.get("completed")]
                    if tasks: api_call(f"/api/integrations/todo/{tasks[0]['id']}/complete", "POST"); result = f"Done: {tasks[0]['title']}"
                    else: result = "No tasks!"
                else: result = "Unknown"
            except: result = "Server offline"
            root.after(0, lambda: show_bubble(result))  # Auto-duration based on length
            root.after(0, lambda: setattr(pet, "state", "happy"))
            root.after(2000, lambda: setattr(pet, "state", pet.compute_state()))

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
        plan_m.add_separator()
        plan_m.add_command(label="Show Tasks", command=lambda: do_action("show_tasks"))
        plan_m.add_command(label="Show Reminders", command=lambda: do_action("show_reminders"))
        plan_m.add_command(label="Show Events", command=lambda: do_action("show_events"))
        menu.add_cascade(label="Tasks & Reminders", menu=plan_m)
        menu.add_separator()
        # Care submenu
        care_m = tk.Menu(menu, tearoff=0, bg="#1a1a24", fg="white", activebackground="#6366f1", font=("Segoe UI", 10))
        care_m.add_command(label="Drink Water", command=lambda: do_action("water"))
        care_m.add_command(label="Exercise", command=lambda: do_action("exercise"))
        care_m.add_separator()
        care_m.add_command(label="Feed", command=lambda: do_action("feed"))
        care_m.add_command(label="Play", command=lambda: do_action("play"))
        care_m.add_command(label="Rest", command=lambda: do_action("rest"))
        care_m.add_separator()
        care_m.add_command(label="Morning Briefing", command=lambda: do_action("briefing"))
        menu.add_cascade(label="Care", menu=care_m)
        menu.add_separator()
        # Persona submenu
        pm = tk.Menu(menu, tearoff=0, bg="#1a1a24", fg="white", activebackground="#6366f1", font=("Segoe UI", 10))
        for p in PERSONAS:
            pm.add_command(label=f"{p['emoji']} {p['name']}", command=lambda k=p["key"]: do_action(f"persona_{k}"))
        menu.add_cascade(label="Persona", menu=pm)
        menu.add_separator()
        menu.add_command(label="Open Admin", command=lambda: do_action("open_admin"))
        menu.add_separator()
        menu.add_command(label="Stop Pet", command=lambda: (root.destroy(), os._exit(0)))
        return menu

    # Mouse
    drag = {"x": 0, "y": 0, "moved": False}
    def on_press(e): drag["x"] = e.x; drag["y"] = e.y; drag["moved"] = False
    def on_drag(e):
        if abs(e.x - drag["x"]) > 5 or abs(e.y - drag["y"]) > 5:
            drag["moved"] = True
            root.geometry(f"+{root.winfo_x() + e.x - drag['x']}+{root.winfo_y() + e.y - drag['y']}")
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

    # Close menu on Escape key
    root.bind("<Escape>", lambda e: close_menu())

    # Hover info (show in title bar)
    def show_tooltip(e):
        if hasattr(canvas, 'pet_info'):
            info = canvas.pet_info
            title = f"BLANKPET - {info['name']} ({info['mood'].title()}) | Energy: {int(info['energy'])}/100 | Hunger: {int(info['hunger'])}/100"
            root.title(title)

    def hide_tooltip(e):
        root.title("BLANKPET")

    canvas.bind("<Button-1>", on_press)
    canvas.bind("<B1-Motion>", on_drag)
    canvas.bind("<ButtonRelease-1>", on_release)
    canvas.bind("<Button-3>", on_right)
    canvas.bind("<Motion>", show_tooltip)
    canvas.bind("<Leave>", hide_tooltip)
    root.protocol("WM_DELETE_WINDOW", lambda: (root.destroy(), os._exit(0)))

    # No X button — stop via right-click menu only

    # Poll server every 3 seconds for admin changes (persona switch, etc.)
    last_poll = [time.time()]
    last_persona = [char_name[0]]
    last_persona_switch = [0.0]  # skip poll_admin for 5s after local switch
    # Autonomous speech timer — pet talks every 30-120 seconds
    last_speech = [time.time()]
    speech_interval = [random.randint(30, 90)]  # next speech interval in seconds
    last_chat_time = [0.0]  # track when user last chatted so we don't interrupt
    # Auto-character cycle timer — changes character every 3-6 minutes
    cycle_time = [time.time()]
    cycle_interval = [random.randint(180, 360)]  # 3-6 minutes between character changes
    poll_startup_time = [time.time()]  # Track startup for first 10 seconds

    def poll_admin():
        # Skip first 10 seconds (startup phase - no messages)
        if time.time() - poll_startup_time[0] < 10:
            try:
                c, n = get_active_character()
                if n != last_persona[0]:
                    char_cache[0] = c; char_name[0] = n; last_persona[0] = n
                    save_current_pet(n)
            except: pass
            last_poll[0] = time.time()
            root.after(1000, poll_admin)
            return

        # Skip if user just switched persona locally (2s cooldown)
        if time.time() - last_persona_switch[0] < 2:
            last_poll[0] = time.time()
            root.after(1000, poll_admin)  # Check again soon
            return
        try:
            c, n = get_active_character()
            # ONLY show message if persona actually changed AFTER startup
            if n != last_persona[0]:
                char_cache[0] = c; char_name[0] = n; last_persona[0] = n
                save_current_pet(n)  # Save switched pet
                # Reset sprite cache to force reload
                if HAS_SPRITES:
                    try:
                        handler = get_pet_sprite_handler()
                        handler.last_character = None  # Force sprite reload
                    except: pass
                root.after(0, lambda: show_bubble(f"Switched to {n.title()}!"))  # Auto-duration
                root.after(0, lambda: setattr(pet, "state", "happy"))
                root.after(2000, lambda: setattr(pet, "state", pet.compute_state()))
        except: pass
        last_poll[0] = time.time()
        root.after(1000, poll_admin)  # Poll every 1 second

    def animate():
        try:
            pet.tick += 1  # Increment animation frame counter
            pet.decay(); pet.autonomous_tick(); blink_loop(); draw()
            # Auto-character cycling — change every 3-5 minutes (if enabled!)
            now = time.time()
            auto_cycle = _PET_SETTINGS.get("auto_cycle_characters", True)
            if auto_cycle and now - cycle_time[0] > cycle_interval[0]:
                cycle_time[0] = now
                cycle_interval[0] = random.randint(180, 360)  # 3-6 minutes
                # Pick a different random character (not the current one)
                keys = list(CHARACTERS.keys())
                current = char_name[0] if char_name[0] in keys else "blanky"
                choices = [k for k in keys if k != current]
                if choices:
                    new_char = random.choice(choices)
                    char_cache[0] = CHARACTERS[new_char]
                    char_name[0] = new_char
                    save_current_pet(new_char)
                    # Reset sprite handler so it picks up the new character
                    if HAS_SPRITES:
                        try:
                            handler = get_pet_sprite_handler()
                            handler.last_character = None
                        except: pass
        except:
            pass  # Never let animate() crash — keeps pet running!
        # Move window and speech (wrapped so animation NEVER stops)
        try:
            if pet.vel_x != 0 or pet.vel_y != 0:
                x, y = root.winfo_x(), root.winfo_y()
                new_x = x + pet.vel_x
                new_y = y + pet.vel_y
                new_x = max(0, min(sw - W, new_x))
                new_y = max(0, min(sh - H, new_y))
                if new_x <= 0 or new_x >= sw - W:
                    pet.vel_x = (-pet.vel_x * 0.3) if abs(pet.vel_x) > 1 else 0
                if new_y <= 0 or new_y >= sh - H:
                    pet.vel_y = (-pet.vel_y * 0.3) if abs(pet.vel_y) > 1 else 0
                root.geometry(f"{W}x{H}+{int(new_x)}+{int(new_y)}")
            # Autonomous speech
            now = time.time()
            if now - last_speech[0] > speech_interval[0] and now - last_chat_time[0] > 15:
                if pet.needs_message:
                    msg = pet.needs_message
                    pet.needs_message = None
                else:
                    mood = pet.compute_emotion()
                    msg = get_random_message(mood)
                last_speech[0] = now
                speech_interval[0] = random.randint(30, 90)
                root.after(0, lambda m=msg: show_bubble(m))
        except:
            pass
        root.after(250, animate)  # Always re-schedule — pet NEVER dies!

    refresh_char()
    pet.state = pet.compute_state()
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
    main()
