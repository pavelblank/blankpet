# BLANKPET Architecture — Full System Design

> **Version:** v1.0 (Design Phase)
> **Status:** Research & Design — not building yet

---

## Table of Contents

1. [System Philosophy](#1-system-philosophy)
2. [High-Level Architecture](#2-high-level-architecture)
3. [Component Deep Dive](#3-component-deep-dive)
   - [3.1 Orchestrator](#31-orchestrator)
   - [3.2 MCP Brain Server](#32-mcp-brain-server)
   - [3.3 Memory & RAG System](#33-memory--rag-system)
   - [3.4 API Gateway / Multi-Provider Router](#34-api-gateway--multi-provider-router)
   - [3.5 Persona / Character Manager](#35-persona--character-manager)
   - [3.6 Admin Dashboard](#36-admin-dashboard)
   - [3.7 Portable Storage Layer](#37-portable-storage-layer)
4. [Data Flow](#4-data-flow)
5. [MCP Protocol Map](#5-mcp-protocol-map)
6. [Multi-Device Sync Strategy](#6-multi-device-sync-strategy)
7. [Security Model](#7-security-model)
8. [Comparison with Existing Systems](#8-comparison-with-existing-systems)
9. [Why NOT Use Existing Projects As-Is](#9-why-not-use-existing-projects-as-is)
10. [Development Roadmap](#10-development-roadmap)

---

## 1. System Philosophy

### What Makes BLANKPET Different?

| Aspect | Typical AI Assistant | BLANKPET |
|--------|---------------------|----------|
| **Portability** | Installed per machine, per IDE | One folder, move anywhere |
| **Memory** | Session-only or cloud-dependent | Persistent local memory + RAG + graph |
| **API reliance** | Single provider, single point of failure | Multi-API auto-failover → local Ollama |
| **Character** | One personality (chatbot) | Multi-character, switchable personas |
| **Hallucination** | Common (trained on internet) | Grounded: RAG-first, verified tools |
| **Admin control** | Vendor dashboard or none | Full admin panel, open config |
| **MCP native** | Optional add-on | Built-in MCP server from day one |

### Core Beliefs

1. **Your AI should be yours** — not tied to a cloud provider, not locked to a machine
2. **Memory is identity** — without persistent memory, your AI never truly knows you
3. **Resilience is mandatory** — if one API goes down, your Pet keeps working
4. **Grounded AI is the only useful AI** — answers must come from your data, not internet noise
5. **Modular > Monolithic** — every component should be swappable via MCP

---

## 2. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        USER INTERFACES                               │
│  ┌──────────┐  ┌──────────────┐  ┌──────────────┐  ┌────────────┐  │
│  │  CLI/term │  │  Chat UI     │  │  VS Code     │  │  API/SDK   │  │
│  │  (stdin)  │  │  (web 8080)  │  │  Extension   │  │  (REST)    │  │
│  └─────┬────┘  └──────┬───────┘  └──────┬───────┘  └─────┬──────┘  │
└────────┼───────────────┼─────────────────┼────────────────┼─────────┘
         │               │                 │                │
         ▼               ▼                 ▼                ▼
┌────────────────────────────────────────────────────────────────────┐
│                       LAYER 1: ORCHESTRATOR                         │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    Agent Loop (State Machine)                  │  │
│  │                                                               │  │
│  │  Perceive → Think → Select Tools → Execute → Reflect → Learn │  │
│  │     ↑                                        ↓                │  │
│  │     └────────────────────────────────────────┘                │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                           │                                        │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Components:                                                  │  │
│  │  • Persona Manager — loads active character profile          │  │
│  │  • Tool Executor — routes tool calls to MCP server           │  │
│  │  • Memory Router — decides: short-term / RAG / graph / fact  │  │
│  │  • API Gateway — routes LLM calls through provider chain     │  │
│  └──────────────────────────────────────────────────────────────┘  │
└───────────────────────────┬────────────────────────────────────────┘
                            │
                            ▼ MCP Protocol (JSON-RPC 2.0)
┌────────────────────────────────────────────────────────────────────┐
│                   LAYER 2: MCP BRAIN SERVER                         │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Tools Registry                          Resources Registry │  │
│  │  ┌────────────────────┐                 ┌─────────────────┐ │  │
│  │  │ memory.write       │                 │ memory://facts   │ │  │
│  │  │ memory.search      │                 │ memory://docs    │ │  │
│  │  │ file.read          │                 │ rag://projects   │ │  │
│  │  │ file.write         │                 │ system://status  │ │  │
│  │  │ terminal.run       │                 │ config://pet     │ │  │
│  │  │ rag.query          │                 └─────────────────┘ │  │
│  │  │ rag.ingest         │                                      │  │
│  │  │ graph.query        │                                      │  │
│  │  └────────────────────┘                                      │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                           │                                        │
└───────────────────────────┬────────────────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────────────────┐
│                     LAYER 3: STORAGE & MEMORY                        │
│                                                                     │
│  ┌────────────┐  ┌─────────────┐  ┌────────────┐  ┌─────────────┐ │
│  │ SQLite DB  │  │ ChromaDB    │  │ LightRAG   │  │ File System  │ │
│  │ • Facts    │  │ • Vectors   │  │ • Graph    │  │ • Documents  │ │
│  │ • Config   │  │ • Embeddings│  │ • Entities │  │ • Projects   │ │
│  │ • Profiles │  │ • Semantic  │  │ • Relations│  │ • Uploads    │ │
│  │ • History  │  │   Search    │  │ • Multi-hop│  │              │ │
│  └────────────┘  └─────────────┘  └────────────┘  └─────────────┘ │
└────────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────────────────┐
│                   LAYER 4: LLM / INFRASTRUCTURE                      │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                 API GATEWAY (Provider Router)                   │  │
│  │                                                               │  │
│  │  Primary → Secondary → Tertiary → Free Tier → Local Ollama    │  │
│  │  (Anthropic) (OpenAI)  (Gemini)   (OpenRouter) (Ollama)       │  │
│  │                                                               │  │
│  │  - Sequential fallback on failure/rate-limit                  │  │
│  │  - Circuit breaker (30s cooldown on failed provider)          │  │
│  │  - Health check every 60s                                     │  │
│  │  - API key rotation                                           │  │
│  └──────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────┘
```

---

## 3. Component Deep Dive

### 3.1 Orchestrator

**What it does:** The Orchestrator is the brain of the Pet — it runs the agent loop and coordinates all other components.

**Architecture Pattern:** State Machine (NOT open-ended autonomous loop)

```
State: IDLE
  ↓ user sends message
State: PERCEIVE
  → Understand intent, extract entities, classify query type
  ↓
State: RETRIEVE
  → Memory Router decides what to pull:
    • Short-term: recent conversation context
    • Long-term: relevant facts from SQLite
    • Semantic: RAG search in ChromaDB
    • Graph: entity relationships from LightRAG
  ↓
State: THINK
  → API Gateway sends prompt (with context) to LLM
  → LLM decides: reply directly or use tools
  ↓
State: ACT
  → If tools needed: call MCP server, get results
  → If reply: generate grounded response
  ↓
State: LEARN
  → Extract facts from interaction
  → Update memory store
  → Update user profile embeddings
  ↓
State: REFLECT (periodic / background)
  → Summarize recent interactions
  → Build knowledge graph connections
  → Prune old / irrelevant memories
  ↓
State: IDLE (awaiting next input)
```

**State Machine Benefits:**
- Predictable behavior — no infinite loops
- Easy to debug — each state is observable
- Hard to hallucinate — each step is grounded in retrieved data
- Easy to extend — add new states without breaking existing flow

**Implementation Options:**
| Option | Pro | Con |
|--------|-----|-----|
| **LangGraph** | Industry standard, powerful | Heavy, Python-only |
| **Mastra** | TypeScript-native, simpler | Newer, smaller ecosystem |
| **Custom state machine** | Full control, lightweight | More to build |
| **Dify** | Visual workflow builder | Server-based, less portable |

---

### 3.2 MCP Brain Server

**What it does:** Exposes all Pet capabilities as MCP tools + resources so that any MCP-compatible client (Claude Desktop, Cursor, VS Code extensions, custom UI) can interact with the Pet's brain.

**Transport:** `stdio` (local) + `SSE` (remote/multi-device)

**Inherits from your existing `local-MCP/server.py`** pattern — that's already proven.

**Tool Categories:**

| Category | Tools |
|----------|-------|
| **Memory** | `memory.write`, `memory.read`, `memory.search`, `memory.list`, `memory.forget` |
| **RAG** | `rag.query`, `rag.ingest`, `rag.reindex`, `rag.context` |
| **Knowledge Graph** | `graph.query`, `graph.add_entity`, `graph.add_relation`, `graph.explore` |
| **File System** | `file.read`, `file.write`, `file.list`, `file.search` |
| **System** | `system.status`, `system.config`, `system.update`, `system.sync` |
| **Persona** | `persona.list`, `persona.load`, `persona.create`, `persona.switch` |
| **Tools** | `terminal.run`, `web.search`, `web.scrape`, `code.analyze` |

**Resource Types:**

| Resource URI | Description |
|-------------|-------------|
| `memory://facts/{id}` | Individual facts about the user |
| `memory://profile` | Current user profile summary |
| `rag://docs/{query}` | Relevant documents for a query |
| `persona://{name}` | Character profile definition |
| `system://status` | System health and configuration |
| `config://providers` | Current provider chain status |

**Server Structure** (following your existing pattern from `local-MCP/server.py`):
```python
# Pseudocode — not building yet
mcp = FastMCP("BLANKPET")
mcp.add_tool(memory_write)
mcp.add_tool(memory_search)
mcp.add_tool(rag_query)
mcp.add_resource_resource("memory://facts", reader=read_facts)
mcp.run(transport="stdio")
```

---

### 3.3 Memory & RAG System

**Three-tier hybrid memory:**

```
TIER 1: WORKING MEMORY (Short-term)
┌─────────────────────────────────────────────┐
│ • Recent conversation turns (last 50 msgs)  │
│ • Current task context                      │
│ • Active persona state                      │
│ Storage: In-memory dict (volatile)          │
└─────────────────────────────────────────────┘

TIER 2: FACTUAL MEMORY (Long-term)
┌─────────────────────────────────────────────┐
│ • Facts about the user (name, preferences,  │
│   projects, goals, habits)                  │
│ • Structured: (subject, predicate, object)  │
│ • Auto-extracted from conversations         │
│ Storage: SQLite with embeddings             │
│ Framework: mem0 / Cognee                    │
└─────────────────────────────────────────────┘

TIER 3: SEMANTIC MEMORY (Knowledge)
┌─────────────────────────────────────────────┐
│ • Documents, notes, code, research          │
│ • Vector search for semantic retrieval      │
│ • Knowledge graph for multi-hop reasoning   │
│ Storage: ChromaDB (vectors) + LightRAG      │
└─────────────────────────────────────────────┘
```

**Learning Pipeline:**
```
User says: "I'm working on a React project called FinDash"

1. Extract entities: [Project: FinDash, Tech: React]
2. Store in SQLite: (User, works_on, FinDash) + (FinDash, uses, React)
3. Create embedding vector for semantic search
4. Update graph: connect User → FinDash → React
5. Next time user asks "what am I working on?" → retrieve this
```

**Implementation Options:**

| Component | Option A | Option B | Option C |
|-----------|----------|----------|----------|
| **Fact Memory** | SQLite + custom | mem0 (MaaS) | Cognee |
| **Vector Store** | ChromaDB ✓ | LanceDB | Qdrant |
| **Graph RAG** | LightRAG (lightweight) | MS GraphRAG (heavy) | Neo4j (separate DB) |
| **Embeddings** | Local (sentence-transformers) | API (OpenAI, etc.) | Ollama embeddings |

**Recommendation:** ChromaDB + LightRAG + SQLite — all local, all portable, zero external services needed.

---

### 3.4 API Gateway / Multi-Provider Router

**Architecture:** Sequential fallback chain with circuit breaking.

```
LLM Request
    │
    ▼
┌─────────────────┐
│ Provider #1      │ ← e.g., Claude API (Anthropic)
│  ├─ Success ──▶ Return response
│  └─ Fail ──────▶
│     (timeout/429/5xx)
└─────────────────┘
         │
         ▼
┌─────────────────┐
│ Provider #2      │ ← e.g., GPT-4 (OpenAI)
│  ├─ Success ──▶ Return response
│  └─ Fail ──────▶
└─────────────────┘
         │
         ▼
┌─────────────────┐
│ Provider #3      │ ← e.g., Gemini (Google)
│  ├─ Success ──▶ Return response
│  └─ Fail ──────▶
└─────────────────┘
         │
         ▼
┌─────────────────┐
│ Free Tier        │ ← e.g., OpenRouter (free models)
│  ├─ Success ──▶ Return response
│  └─ Fail ──────▶
└─────────────────┘
         │
         ▼
┌─────────────────┐
│ Ollama (Local)   │ ← Always available, no internet needed
│  └─ Return response (may be slower/less capable)
└─────────────────┘
```

**Circuit Breaker Pattern:**
```
Provider fails with 5xx or timeout
  → Mark as "degraded" for 30 seconds
  → Skip this provider during cooldown
  → After 30s, mark as "probing" — try 1 request
  → If success → back to "healthy"
  → If fail → back to "degraded" for longer (exponential backoff)
```

**Provider Config Schema** (inspired by your existing `AIEngines` + `providers.json`):
```json
{
  "providers": [
    {
      "id": "primary",
      "name": "Claude Sonnet",
      "provider": "anthropic",
      "model": "claude-sonnet-4-20250514",
      "api_key_env": "ANTHROPIC_API_KEY",
      "base_url": "https://api.anthropic.com/v1",
      "enabled": true,
      "timeout_ms": 30000,
      "max_retries": 2,
      "circuit_breaker": {
        "failure_threshold": 3,
        "cooldown_seconds": 30,
        "half_open_requests": 1
      }
    },
    {
      "id": "secondary",
      "name": "GPT-4o",
      "provider": "openai",
      "model": "gpt-4o",
      "api_key_env": "OPENAI_API_KEY",
      "base_url": "https://api.openai.com/v1",
      "enabled": true
    },
    {
      "id": "fallback",
      "name": "Local Ollama",
      "provider": "ollama",
      "model": "qwen2.5:7b",
      "base_url": "http://localhost:11434/v1",
      "enabled": true,
      "is_ollama": true
    }
  ],
  "router": {
    "strategy": "sequential_failover",
    "health_check_interval_seconds": 60,
    "prefer_fastest": false,
    "parallel_hedging": false
  }
}
```

**Why NOT use LiteLLM directly?**
- LiteLLM is great but adds complexity (separate proxy process)
- For a portable system, we want the routing logic embedded in the Pet, not a separate service
- We can start simple with sequential failover, then add LiteLLM later if needed
- Your existing `AIEngines` pattern is already essentially this — we just mature it

---

### 3.5 Persona / Character Manager

**What it does:** Allows the Pet to have multiple personalities/characters that the user can switch between.

**Persona Definition (YAML):**
```yaml
name: "Mentor"
description: "Career advisor and life coach"
system_prompt: |
  You are a wise mentor. You help Pavel think through problems,
  ask thoughtful questions, and guide without giving direct answers.
  You draw on knowledge of his goals, past challenges, and growth.
memory_namespace: "persona_mentor"
tools_allowed:
  - memory.read
  - rag.query
  - file.read
temperature: 0.7
style:
  tone: "warm but direct"
  formality: "conversational"
  greeting: "Good to see you, Pavel. What's on your mind?"
```

```yaml
name: "Code Buddy"
description: "Pair programming partner"
system_prompt: |
  You are an expert software engineer. You help Pavel write better code.
  You review his code, suggest improvements, and pair-program with him.
  You Never write all the code for him — you teach and guide.
memory_namespace: "persona_code"
tools_allowed:
  - memory.read
  - rag.query
  - file.read
  - file.write
  - terminal.run
  - code.analyze
temperature: 0.3
style:
  tone: "technical but friendly"
  formality: "professional"
  greeting: "Ready to code. What are we building?"
```

```yaml
name: "Research Assistant"
description: "Academic research partner"
system_prompt: |
  You are a meticulous research assistant. You help Pavel with academic
  research — finding papers, extracting insights, building literature reviews.
  You ALWAYS cite sources. You NEVER make up facts.
memory_namespace: "persona_research"
tools_allowed:
  - memory.read
  - rag.query
  - file.read
  - web.search
  - graph.query
temperature: 0.2
style:
  tone: "precise and scholarly"
  formality: "formal"
  greeting: "Ready to research. What's our question?"
```

**How it works:**
1. User selects a persona (via admin dashboard or chat command: `/switch mentor`)
2. Persona Manager loads that YAML profile
3. Orchestrator sets the system prompt and memory namespace
4. All interactions within that persona are scoped to its memory namespace
5. User can switch personas at any time — memory per persona persists

---

### 3.6 Admin Dashboard

**What it does:** Web UI to manage every aspect of the Pet.

**Technology:** Flask (like your NotebookLM) or FastAPI + modern JS frontend

**Pages:**

| Page | Features |
|------|----------|
| **Dashboard** | System status, provider health, memory stats, quick actions |
| **Chat** | Full conversation interface with persona switcher |
| **Personas** | Create/edit/delete character profiles |
| **Memory** | Browse/search/edit facts, memories, RAG documents |
| **Providers** | Add/order/test API providers, view failover history |
| **Files** | Upload/manage documents for RAG ingestion |
| **Settings** | Global config, export/import, backup, sync |
| **Logs** | System logs, tool calls, API errors, cost tracking |

---

### 3.7 Portable Storage Layer

**This is what makes it portable.** Everything lives in `BLANKPET/data/`:

```
BLANKPET/data/
├── config/                    ← Configuration files
│   ├── pet.yaml               ← Main pet config
│   ├── providers.json          ← API provider chain
│   └── personas/              ← Character profiles
│       ├── mentor.yaml
│       ├── code-buddy.yaml
│       └── researcher.yaml
├── memory/
│   ├── facts.db               ← SQLite (factual memory)
│   ├── vectors/               ← ChromaDB (vector store)
│   ├── graph/                 ← LightRAG (knowledge graph)
│   └── conversations/         ← Chat history logs
├── documents/                 ← Uploaded docs for RAG
│   ├── notes/
│   ├── projects/
│   └── references/
├── backups/                   ← Auto-backups
└── logs/                      ← All system logs
```

**Portability in practice:**
1. Copy `BLANKPET/` folder to new machine
2. Install Ollama (one-time)
3. Run `start.bat`
4. Your Pet is back, with all memories and configs intact

---

## 4. Data Flow

### User asks a question (simplified):

```
1. User: "What was that React project I started last month?"
         │
2. Orchestrator (PERCEIVE):
   → Intent: recall_project
   → Entities: [project:React, timeframe:last_month]
         │
3. Orchestrator (RETRIEVE):
   → Memory Router checks:
   → SQLite: "SELECT * FROM facts WHERE subject='React'"
   → ChromaDB: "similarity_search('React project last month')"
   → LightRAG: "find entities related to React"
         │
4. Orchestrator (THINK):
   → Builds prompt with:
     • System prompt (current persona)
     • Retrieved facts + documents
     • Conversation context
   → API Gateway picks best available provider
   → LLM generates response grounded in retrieved data
         │
5. Orchestrator (LEARN):
   → "User asked about React project" → update memory
   → "Project is called WeatherDash" → store new fact
         │
6. User: Response shown
```

---

## 5. MCP Protocol Map

```
┌─────────────────────────────────────────────────────────┐
│                    MCP CLIENT (Any)                       │
│                                                         │
│  Claude Desktop  │  Cursor  │  Custom UI  │  CLI        │
│  ──────────────────────────────────────────────────     │
│  Connects via stdio or SSE to MCP Brain Server          │
└────────────────────────┬────────────────────────────────┘
                         │ JSON-RPC 2.0
                         ▼
┌─────────────────────────────────────────────────────────┐
│              MCP BRAIN SERVER (BLANKPET)                  │
│                                                         │
│  tools/list     → Returns all available tools            │
│  tools/call     → Execute a tool (memory, rag, file...)  │
│  resources/list → Returns memory:// rag:// system://     │
│  resources/read → Read a resource                        │
│  prompts/list   → Available prompt templates             │
│  prompts/get    → Load a persona as a prompt template    │
└─────────────────────────────────────────────────────────┘
```

---

## 6. Multi-Device Sync Strategy

**Goal:** Same Pet, same memory, on multiple machines.

**Approach (in order of complexity):**

| Strategy | Complexity | How It Works |
|----------|-----------|--------------|
| **Folder Sync** | ⭐ | Use Syncthing / Dropbox / iCloud to sync `BLANKPET/data/` folder between devices |
| **MCP Remote** | ⭐⭐ | Run BLANKPET on a home server, connect via SSE transport from any device |
| **CRDT Sync** | ⭐⭐⭐ | Use Yjs/Loro CRDT libraries for real-time conflict-free sync of memory |

**Phase 1:** Folder sync (Syncthing) — most portable, zero infrastructure
**Phase 2:** MCP remote — for lightweight clients
**Phase 3:** CRDT sync — for real-time multi-device

---

## 7. Security Model

| Threat | Mitigation |
|--------|-----------|
| **API key theft** | Keys stored in env vars or masked in config; never exposed to frontend |
| **MCP injection** | All tool inputs validated; no shell injection via tool args |
| **File access abuse** | File tools restricted to `BLANKPET/data/` directory |
| **Data privacy** | No telemetry, no cloud, no external calls (except to configured APIs) |
| **Persona prompt injection** | Persona YAML validated; system prompt sanitized |
| **LLM hallucination** | RAG-grounded answers; "Not found in sources" fallback; explicit system prompt ban on using training data |

---

## 8. Comparison with Existing Systems

| Feature | BLANKPET | Your local-MCP | Your NotebookLM | Open WebUI | Dify |
|---------|----------|----------------|-----------------|------------|------|
| **Portable folder** | ✅ Native | ❌ | ❌ | ❌ | ❌ |
| **Persistent memory** | ✅ RAG + graph + facts | ✅ Partial | ✅ RAG only | ❌ Basic | ✅ Advanced |
| **MCP server** | ✅ Built-in | ✅ Exists | ❌ | ❌ | ✅ Two-way |
| **Multi-API failover** | ✅ Advanced | ❌ Basic | ✅ Basic | ✅ Basic | ✅ Advanced |
| **Multi-character** | ✅ Native | ❌ | ❌ | ❌ | ✅ Workflow-based |
| **Admin UI** | ✅ Full dashboard | ❌ | ✅ Basic | ✅ Good | ✅ Excellent |
| **Learning** | ✅ Auto-extract facts | ❌ | ❌ | ❌ | ❌ Manual |
| **Offline support** | ✅ Ollama fallback | ✅ | ✅ | ✅ | ✅ |
| **Tool calling** | ✅ MCP tools | ✅ Via MCP | ❌ | ✅ Python functions | ✅ Workflow |
| **Your code/style** | ✅ Uses your patterns | ⭐ Your code | ⭐ Your code | ❌ External | ❌ External |

---

## 9. Why NOT Use Existing Projects As-Is

| Project | What's Good | What's Missing for Our Vision |
|---------|-------------|-------------------------------|
| **Local-MCP (yours)** | ✅ Great MCP server pattern | ❌ No persistent memory, no admin UI, single-purpose |
| **NotebookLM (yours)** | ✅ Great RAG + multi-provider + admin UI | ❌ No MCP, no memory system, no personas, chat-only |
| **Open WebUI** | ✅ Beautiful UI, plugins | ❌ No persistent user memory, no multi-character, Python plugins not portable |
| **Dify** | ✅ Full platform, visual workflows | ❌ Heavy (Docker), server-based, not portable as a folder |
| **LibreChat** | ✅ Multi-provider, MCP, secure | ❌ No built-in RAG/memory, requires MongoDB, heavy |
| **AnythingLLM** | ✅ Desktop-first, all-in-one | ❌ No MCP, no multi-character, proprietary memory layer |

**Our edge:** We combine ALL the features you need into ONE portable, coherent system that inherits your existing code patterns.

---

## 10. Development Roadmap

### Phase 0: Research (NOW)
- [ ] Analyze more GitHub projects (you add links, I study them)
- [ ] Finalize architecture decisions
- [ ] Choose tech stack (Python vs TypeScript, framework choices)
- [x] ~~Create BLANKPET folder~~ ✅ Done

### Phase 1: Core Engine
- [ ] Portable folder structure with all configs
- [ ] MCP Brain Server (inherit from `local-MCP/server.py`)
- [ ] Single-character chat (CLI first)
- [ ] Local Ollama support
- [ ] Basic memory (session + file-based)

### Phase 2: Memory & RAG
- [ ] SQLite factual memory with auto-extraction
- [ ] ChromaDB vector store for documents
- [ ] LightRAG knowledge graph
- [ ] RAG ingestion pipeline (from NotebookLM)
- [ ] Memory reflection/summarization agent

### Phase 3: Multi-API Gateway
- [ ] Multi-provider failover chain
- [ ] Circuit breaker + health checks
- [ ] Provider configuration UI
- [ ] Cost tracking + logging

### Phase 4: Admin Dashboard
- [ ] Flask/FastAPI web UI
- [ ] Chat interface with persona switcher
- [ ] Memory browser/editor
- [ ] Provider management page
- [ ] File upload for RAG
- [ ] Settings + export

### Phase 5: Multi-Character
- [ ] Persona YAML system
- [ ] Namespace-scoped memory per persona
- [ ] Character switcher in UI
- [ ] Persona creation wizard

### Phase 6: Polish & Portability
- [ ] One-command setup (`setup.bat`)
- [ ] Multi-device sync (Syncthing guide)
- [ ] MCP remote mode
- [ ] Backup/restore system
- [ ] Windows/Mac/Linux support

---

> **Status:** Phase 0 — Research. Ready for your GitHub project suggestions to study more architectures before we build.
