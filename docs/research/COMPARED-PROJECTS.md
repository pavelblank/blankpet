# Compared GitHub Projects — BLANKPET Architecture Research

> **Purpose:** Understand what each existing project does well, what we can borrow, and what gaps BLANKPET fills.

---

## Projects Analyzed

| Project | Stars | Language | Type | Key Strength |
|---------|-------|----------|------|-------------|
| [Open WebUI](https://github.com/open-webui/open-webui) | 70k+ | Python + Svelte | Chat UI + Plugins | Best community plugin system |
| [LibreChat](https://github.com/danny-avila/LibreChat) | 20k+ | Node.js + React | Chat Interface | Multi-provider + MCP support |
| [Dify](https://github.com/langgenius/dify) | 60k+ | Python + Vue | LLMOps Platform | Visual workflow builder + two-way MCP |
| [AnythingLLM](https://github.com/Mintplex-Labs/anything-llm) | 30k+ | Node.js + React | Desktop AI | Best local-first desktop experience |
| [Letta / MemGPT](https://github.com/letta-ai/letta) | 12k+ | Python | Memory Layer | Self-improving long-term memory |
| [Open Interpreter](https://github.com/openinterpreter/open-interpreter) | 58k+ | Python, Rust | Computer Control | Hardened sandbox for code execution |
| [Mastra](https://github.com/mastra-ai/mastra) | 4k+ | TypeScript | Agent Framework | TypeScript-native, clean API |
| [LangGraph](https://github.com/langchain-ai/langgraph) | 10k+ | Python/TS | State Machine Graph | Most powerful agent state machine |
| [Cognee](https://github.com/topoteretes/cognee) | 2k+ | Python | Cognitive Memory | Graph-native memory layer |
| [mem0](https://github.com/mem0ai/mem0) | 25k+ | Python | Memory-as-Service | Auto-updating persistent profiles |
| [LightRAG](https://github.com/HKUDS/LightRAG) | 10k+ | Python | Graph RAG | Lightweight GraphRAG implementation |
| [LiteLLM](https://github.com/BerriAI/litellm) | 15k+ | Python | API Gateway | Multi-provider proxy with failover |
| [ChromaDB](https://github.com/chroma-core/chroma) | 16k+ | Python | Vector DB | Embedded, works in-process, portable |

---

## Feature Matrix

| Feature | O-WebUI | LibreChat | Dify | AnyLLM | Letta | O-Interp | Our Vision |
|---------|---------|-----------|------|--------|-------|----------|------------|
| **Portable folder** | ❌ | ❌ | ❌ | ⚠️ Partial* | ❌ | ❌ | ✅ **Key feature** |
| **MCP Server** | ❌ | ✅ Client | ✅ Two-way | ✅ | ❌ | ✅ ACP | ✅ Built-in |
| **MCP Client** | ❌ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ |
| **Persistent Memory** | ❌ Basic | ❌ Basic | ✅ Annotations | ✅ Workspaces | ✅ **Best** | ❌ Session | ✅ **Hybrid 3-tier** |
| **Auto-learning** | ❌ | ❌ | ❌ | ❌ | ✅ Self-improving | ❌ | ✅ Fact extraction |
| **RAG** | ✅ | ❌ API | ✅ Pipeline | ✅ Native | ❌ | ❌ | ✅ Chroma + Graph |
| **Knowledge Graph** | ❌ | ❌ | ✅ | ❌ | ❌ | ❌ | ✅ LightRAG |
| **Multi-Provider** | ✅ Deep | ✅ **Best** | ✅ Enterprise | ✅ Extensive | ❌ | ✅ | ✅ With circuit breaker |
| **Ollama Fallback** | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ **Last resort** |
| **Multi-Character** | ❌ | ❌ | ✅ Workflow | ❌ | ❌ | ❌ | ✅ **Persona YAML** |
| **Admin Dashboard** | ✅ | ✅ | ✅ LLMOps | ✅ | ❌ CLI | ❌ CLI | ✅ Full |
| **Grounded AI** | ❌ No guarantee | ❌ | ⚠️ Configurable | ✅ RAG-only | ❌ | ❌ | ✅ **Hard rule** |
| **Portability** | ❌ Server | ❌ +MongoDB | ❌ +Docker | ✅ Desktop | ⚠️ Python | ⚠️ Python | ✅ **One folder** |

> \* AnythingLLM is desktop-native but requires Node.js + vector DB setup, not truly "copy and run"

---

## Key Learnings From Each Project

### From Your Existing `local-MCP/server.py`
- ✅ MCP FastMCP pattern is clean and proven
- ✅ Tool-based architecture with clear separation
- ✅ Config-driven setup (`config.json`)
- ✅ Health check endpoints
- ✅ Multi-system orchestration pattern

### From Your Existing `NotebookLM`
- ✅ Multi-provider fallback chain (12 providers!)
- ✅ ChromaDB RAG with grounded answers
- ✅ Admin UI for provider management
- ✅ Security (API key masking, path traversal protection)
- ✅ Great onboarding (one-click install)

### From Your Existing `FinancialPET/config.py`
- ✅ Pydantic-validated configuration
- ✅ AI engine fallback chain pattern (`primary → secondary → local`)
- ✅ Provider routing with env-var-based key management
- ✅ Opt-in dangerous tool safety pattern

### From Open WebUI
- Community plugin system is powerful
- Svelte + Python architecture is clean
- Model-as-plugin concept

### From LibreChat
- MCP client with robust authentication
- Multi-provider routing pattern (their routing is the most battle-tested)
- Configuration-driven tool exposure

### From Dify
- Two-way MCP (consume AND expose tools)
- Visual workflow builder for complex agent behavior
- Knowledge base management with multiple retrieval strategies

### From Letta/MemGPT
- Memory hierarchy (working → archival → recall)
- Self-improving memory state
- Virtual memory management for AI

### From mem0
- Auto-extraction of user facts from conversations
- Cross-session continuity
- Memory update with contradiction resolution

### From LightRAG
- Lightweight GraphRAG (10x less tokens than MS GraphRAG)
- Local search (entity neighborhood) + global search (community summaries)
- Works on personal hardware

---

## What BLANKPET Borrows From Each

| From | Concept Borrowed |
|------|-----------------|
| `local-MCP/server.py` | MCP server pattern, tool registration, FastMCP |
| `NotebookLM` | Multi-provider chain, ChromaDB RAG, admin UI, grounded prompting |
| `FinancialPET/config.py` | Provider chain config, env-var keys, Pydantic validation |
| **Letta/MemGPT** | Self-improving memory with hierarchical recall |
| **mem0** | Auto fact extraction + persistent user profiles |
| **LightRAG** | Lightweight graph RAG for multi-hop reasoning |
| **Dify** | Two-way MCP, persona-as-workflow concept |
| **LibreChat** | Secure MCP client, robust provider routing |
| **AnythingLLM** | Desktop-first, all-in-one experience ethos |
