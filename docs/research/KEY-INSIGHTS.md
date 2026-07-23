# Key Research Insights — BLANKPET Design

## 🏆 Top Architectural Decisions We've Made

### 1. Hybrid Memory is Non-Negotiable
**Flat vector search alone is dead.** Modern AI assistants need:
- **Working memory** (recent context) — session-based
- **Factual memory** (user facts, preferences) — SQLite + mem0 pattern
- **Semantic memory** (documents, knowledge) — ChromaDB vectors
- **Relational memory** (connections between concepts) — LightRAG graph

Without all four, the AI will either forget you, hallucinate, or fail on multi-hop questions.

### 2. MCP is the Backbone
The Model Context Protocol is not optional — it's the standard that lets your Pet connect to any tool, any data source, and any MCP-compatible UI (Claude Desktop, Cursor, etc.). Your existing `local-MCP/server.py` is already a great template.

### 3. State Machine > Autonomous Loop
Do NOT build a "self-driving" agent that loops autonomously. Every successful personal AI (LangGraph, Dify, Mastra) uses **deterministic state machines** with:
- Clear states (Perceive → Retrieve → Think → Act → Learn)
- No infinite loops (every state has a timeout)
- Observable transitions (debug what went wrong)

### 4. Multi-API Failover is Configuration, Not Code
Your existing NotebookLM already does this! The pattern is proven:
- Define providers as JSON/YAML
- Route sequentially with health checks
- Final fallback is always local Ollama
- Circuit breaker prevents hammering dead providers

### 5. Portable Means File-Based
Everything in one folder. SQLite (no server), ChromaDB (runs in-process), LightRAG (file-based graph). No Docker, no MongoDB, no external services required.

### 6. Grounded AI is a System Prompt + Architecture, Not Just a Prompt
It's not enough to say "don't hallucinate." You need:
- RAG-first architecture (retrieve before generating)
- "Not found in sources" as a hard-coded fallback
- Source citations in every answer
- Tool call verification before execution

---

## 🚫 Anti-Patterns We're Avoiding

| Anti-Pattern | Why We Avoid It |
|-------------|-----------------|
| **Single-provider lock-in** | Your Pet stops working when that API goes down |
| **Cloud-only memory** | Your Pet forgets everything if you lose internet |
| **Flat vector store for everything** | Can't answer "what was that project I started last month?" |
| **Autonomous agent loops** | Infinite loops, runaway costs, unpredictable behavior |
| **Docker dependency** | Makes portability impossible |
| **No admin interface** | You can't see what your Pet knows or adjust settings |
| **One-character fits all** | Different tasks need different personalities |

---

## 🧩 Tech Stack Recommendation (Phase 1)

| Component | Choice | Why |
|-----------|--------|-----|
| **Language** | Python | You already have all your tools in Python |
| **MCP Framework** | FastMCP (`mcp` package) | Already proven in `local-MCP/server.py` |
| **Web Framework** | Flask or FastAPI | Flask is proven (NotebookLM), FastAPI is faster |
| **Vector DB** | ChromaDB | Proven in NotebookLM, portable, no server |
| **Graph RAG** | LightRAG | Lightweight, local, file-based |
| **Fact Memory** | SQLite + custom extractor | Portable, no external service |
| **LLM Router** | Custom (based on your AIEngines pattern) | Lightweight, embedded, config-driven |
| **Frontend** | Simple HTML/JS (like NotebookLM) or Svelte | Keep it light, no build step needed initially |
| **Config** | YAML + Pydantic (from FinancialPET) | Already proven, validated, type-safe |

---

## 📊 What We Still Need to Decide

| Decision | Options | Research Needed |
|----------|---------|-----------------|
| **Orchestrator framework** | Custom state machine vs LangGraph vs Mastra | Need to test with tool calling patterns |
| **Memory framework** | Custom SQLite vs mem0 vs Cognee | Which has best local-first support? |
| **Frontend framework** | Plain HTML+JS vs Svelte vs React | Consider bundle size + build step |
| **Sync strategy** | Syncthing folder sync vs MCP remote vs CRDT | Start simple, escalate later |
| **Embeddings model** | Local (sentence-transformers) vs API | Quality vs portability tradeoff |
