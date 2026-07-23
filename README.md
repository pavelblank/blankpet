# ✦ BLANKPET — Your Portable AI Companion

**Never build your AI from scratch again.** Copy BLANKPET anywhere — it remembers everything, adapts to you, and works offline.

> **Vision:** A truly portable, self-contained AI pet system that knows you deeply, works with any AI provider (with automatic failover to local models), and brings together MCP, RAG, memory, and multi-character personalities in one package.

---

## 🎯 Core Features

| Feature | Description |
|---------|-------------|
| 🧠 **Multi-Provider AI** | OpenAI, Anthropic, Google Gemini, OpenRouter — with **automatic failover** to local Ollama |
| 💾 **Triple Memory** | Short-term (conversation buffer) + Long-term (SQLite facts) + Semantic (ChromaDB RAG) |
| 🎭 **Multi-Character** | Switch between different AI personas — each with unique personality, voice, and behavior |
| 🔌 **MCP Built-in** | Full Model Context Protocol server + client — connect to any MCP-compatible tool |
| 📚 **RAG Engine** | Vector-based semantic search for grounded, no-hallucination answers |
| 🧑‍🎓 **Learns About You** | Extracts facts, preferences, habits from conversation — builds a user profile over time |
| 🖥️ **Desktop Pet** | Interactive SVG-based pet with sprite animations, speech bubbles, drag interaction |
| ⚙️ **Admin Dashboard** | Full web UI for managing providers, personas, memory, and configuration |
| 📦 **100% Portable** | One folder. Copy anywhere. Everything self-contained with SQLite + ChromaDB |

---

## 🏗️ Architecture

```
BLANKPET/
├── main.py                 ← Entry point — FastAPI server
├── start.bat / start.sh    ← One-click launchers
├── requirements.txt        ← Python dependencies
│
├── brain/                  ← AI Engine
│   ├── llm.py              ← Multi-provider LLM with auto-failover chain
│   ├── mcp_server.py       ← MCP server (exposes tools to AI agents)
│   └── mcp_client.py       ← MCP client (connect to external MCPs)
│
├── memory/                 ← Persistent Memory
│   ├── short_term.py       ← Conversation buffer (auto-summarizes)
│   ├── long_term.py        ← SQLite — facts, patterns, sessions
│   ├── semantic.py         ← ChromaDB — vector search / RAG
│   └── profile.py          ← User profile & preference learning
│
├── persona/                ← Multi-Character System
│   ├── engine.py           ← Persona switching & context injection
│   └── config/personas/    ← YAML character definitions
│
├── mcp/                    ← MCP Tool Integration
│   ├── server.py           ← Tool definitions (filesystem, code, search)
│   └── __init__.py
│
├── learn/                  ← Learning Engine
│   ├── facts.py            ← Fact extraction from conversations
│   └── profile.py          ← User behavior profiling
│
├── desktop/                ← Desktop Overlay
│   ├── overlay.html        ← SVG pet with speech bubbles
│   └── renderer.js         ← Animation engine & interaction
│
├── admin/                  ← Admin Interface
│   ├── index.html          ← Full dashboard UI
│   └── api.py              ← Admin API backend
│
├── config/
│   ├── config.json         ← Main configuration
│   ├── providers.json      ← Multi-API provider chain
│   └── personas/           ← YAML character files
│
└── storage/                ← Runtime data (auto-created)
    ├── memory.db           ← SQLite database
    ├── chroma/             ← ChromaDB vector store
    └── blankpet.log        ← Activity log
```

---

## 🚀 Quick Start

### Windows
```batch
start.bat
```

### Mac / Linux
```bash
chmod +x start.sh
./start.sh
```

### Manual
```bash
cd BLANKPET
pip install -r requirements.txt
python main.py
```

Then open:
- **🐱 Pet Desktop:** http://127.0.0.1:8010/desktop
- **⚙️ Admin Panel:** http://127.0.0.1:8010/admin
- **📡 API:** http://127.0.0.1:8010/api/status

---

## 🔧 Configuration

### AI Providers (`config/providers.json`)

The failover chain works automatically:

1. **OpenAI GPT-4o Mini** (priority 1) — requires `OPENAI_API_KEY`
2. **Anthropic Claude** (priority 3) — requires `ANTHROPIC_API_KEY`
3. **Google Gemini** (priority 4) — requires `GOOGLE_API_KEY`
4. **OpenRouter** (priority 5) — requires `OPENROUTER_API_KEY`
5. **Ollama Local** (priority 99, fallback) — uses local models

Edit the file to add your API keys:

```json
{
  "providers": [
    {
      "id": "openai-gpt4o-mini",
      "name": "OpenAI GPT-4o Mini",
      "api_key": "sk-your-key-here"
    }
  ]
}
```

## 🎭 Personas

Personas are defined as YAML files in `config/personas/`. Each has:
- Personality traits & mood range
- Voice style (formality, humor, empathy)
- Catchphrases & behavior patterns
- Sprite/color scheme

Switch personas programmatically or via the Admin panel.

---

## 🔌 MCP Integration

BLANKPET exposes its capabilities as **MCP tools** that any MCP-compatible client can call:

```python
# Connect from Claude Desktop, Cursor, etc.
mcpServers:
  blankpet:
    command: python
    args: ["-m", "blankpet.mcp_server"]
```

Available MCP tools:
- `blankpet_chat` — Chat with your pet
- `memory_search` — Search memories
- `memory_remember` — Store a fact
- `persona_switch` — Change character
- `system_status` — Check health

---

## 📊 Admin Dashboard

The admin panel at `/admin` gives you:
- **Dashboard** — Live system health, provider status, active persona
- **AI Providers** — Add/remove/toggle providers, test connections
- **Personas** — Browse and switch between characters
- **Memory** — View stats, clear memory types
- **Settings** — Configure pet name, temperature, tokens

---

## 💡 Design Principles

### Inspired By
| Project | Pattern Used |
|---------|-------------|
| **Pet Mochi** | Simulation-first (works offline), SQLite memory, sandbox |
| **OpenPets** | MCP integration, plugin architecture |
| **CoPet** | Event-driven, Tauri patterns |
| **MiniCPM-Desk-Pet** | Persona system, local-first |
| **OpenAI Hatch-Pet** | Sprite state machine |
| **Comnyang** | Desktop overlay interaction |

### Key Design Decisions
1. **Local-first** — All memory is local (SQLite + ChromaDB). No cloud dependency.
2. **Graceful degradation** — Works fully offline with Ollama fallback
3. **Portable** — Single folder, all data in `storage/`, copy anywhere
4. **Extensible** — Add personas via YAML, add providers via JSON, add tools via MCP

---

## 🗺️ Roadmap

| Phase | Features |
|-------|----------|
| ✅ **v1.0** | Core system: Brain, Memory, Persona, MCP, Admin, Desktop, Learning |
| 🔜 **v1.5** | Memory browser UI, conversation search, export/import |
| 🔜 **v2.0** | Plugin system, voice interaction, visual pet customization |
| 🔜 **v3.0** | Multi-device sync, mobile companion, real-time collaboration |

---

## 📁 Project File Tree

```
BLANKPET/
├── __init__.py
├── main.py                   # Server entry point
├── start.bat                 # Windows launcher
├── start.sh                  # Unix/Mac launcher
├── requirements.txt          # Dependencies
├── README.md                 # You are here
├── config/
│   ├── config.json           # Main settings
│   ├── providers.json        # API providers (add keys here)
│   └── personas/
│       ├── default.yaml      # Default companion persona
│       └── ...               # Add more characters here
├── brain/
│   ├── __init__.py
│   ├── llm.py                # Multi-provider LLM engine
│   ├── mcp_server.py         # MCP tool server
│   └── mcp_client.py         # MCP client connector
├── memory/
│   ├── __init__.py
│   ├── short_term.py         # Conversation buffer
│   ├── long_term.py          # SQLite persistent memory
│   ├── semantic.py           # ChromaDB RAG engine
│   └── profile.py            # User profile learning
├── persona/
│   ├── __init__.py
│   └── engine.py             # Multi-character system
├── learn/
│   ├── __init__.py
│   ├── facts.py              # Fact extraction
│   └── profile.py            # User behavior profiling
├── mcp/
│   ├── __init__.py
│   └── server.py             # MCP tool definitions
├── desktop/
│   ├── overlay.html          # Desktop pet UI
│   └── renderer.js           # Animation engine
├── admin/
│   ├── __init__.py
│   ├── index.html            # Admin dashboard UI
│   └── api.py                # Admin backend API
└── storage/                  # Auto-created at runtime
    ├── memory.db
    ├── chroma/
    └── blankpet.log
```

---

## 📝 License

MIT — Free to use, modify, and share.

---

> **BLANKPET** — One pet to rule them all. ✦
