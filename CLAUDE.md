# CLAUDE.md — Neusix AI Platform

This file helps AI assistants (Claude, Copilot, etc.) understand the system architecture, codebase conventions, and how to work effectively with this project.

## What This Project Is

A **reusable, multi-tenant Conversational AI and Agent Intelligence Platform**. It is NOT a chatbot — it's a platform that multiple business applications (AHAM, PeoplePulse, etc.) integrate with to get AI capabilities without rebuilding AI infrastructure.

## Tech Stack

- **Backend**: Python 3.12, FastAPI, Pydantic v2, asyncpg (NO SQLAlchemy)
- **Database**: PostgreSQL 16 with Flyway migrations (NOT Alembic)
- **Vector DB**: Qdrant (via official Python client)
- **LLM**: Ollama (llama3.2) via provider-independent interface
- **Embeddings**: Ollama (nomic-embed-text, 768 dimensions)
- **Message Broker**: RabbitMQ + Celery
- **Cache**: Redis
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Zustand, React Query
- **Deployment**: Docker Compose (dev), Kubernetes (prod)

## Project Layout

```
ai_platform_core/           ← Reusable domain logic, NO infrastructure deps
  interfaces/               ← Abstract contracts (StorageClient, VectorStore, LLMProvider, etc.)
  agents/                   ← BaseAgent + concrete agents (General, Knowledge, Attachment)
  intelligence/             ← Intent detection, agent resolver, context builder
  llm/providers/            ← Ollama, Echo providers
  embeddings/providers/     ← Ollama embedding
  knowledge/                ← Parsing, normalization, chunking

ai_platform_runtime/        ← Infrastructure, API, workers — depends on core
  api/routes/               ← FastAPI route handlers (conversations, agents, documents, knowledge)
  api/middleware/            ← Auth (JWT), correlation ID, structured logging
  api/dependencies/         ← Database pool management
  services/                 ← Business logic (ChatService, AgentRegistry, DocumentService, KnowledgeService)
  repositories/             ← PostgreSQL access via asyncpg (raw SQL, NO ORM)
  workers/                  ← Celery tasks for async document processing
  infrastructure/           ← Qdrant adapter, Redis, RabbitMQ, local storage
  migrations/sql/           ← Flyway SQL migrations (V001-V011)
  config/                   ← Pydantic settings

frontend/src/               ← React SPA
  features/playground/      ← Chat UI with SSE streaming
  features/agents/          ← Agent management
  features/knowledge/       ← Knowledge base management
  features/monitoring/      ← Health dashboard
  services/api.ts           ← API client with SSE streaming generator
  stores/                   ← Zustand stores (chat-store, theme-store)
```

## Key Architecture Decisions

### 1. Core vs Runtime Separation
`ai_platform_core` has ZERO infrastructure dependencies. It defines interfaces and business logic. `ai_platform_runtime` implements those interfaces with specific providers (Postgres, Qdrant, Ollama). This allows swapping providers without touching core logic.

### 2. No ORM
All database access uses raw SQL via asyncpg. Repositories return `dict[str, Any]`. UUID parameters must be cast with `uuid.UUID()` before passing to asyncpg queries.

### 3. Identity from Token, Never Request Body
`AuthContext` is resolved from JWT in middleware. In debug mode, it auto-resolves dev UUIDs from the database. Never trust `tenant_id` or `product_id` from request bodies.

### 4. Multi-Tenant Isolation
Every database query filters by `tenant_id`. Qdrant searches include `tenant_id` in payload filters. No data leaks between tenants.

### 5. Provider-Independent Interfaces
LLM, Embedding, Storage, VectorStore, MessageBus — all abstract. Adding a new provider (OpenAI, Vertex AI, S3, etc.) means implementing the interface, not changing business logic.

### 6. SSE Streaming Protocol
Chat responses stream via Server-Sent Events:
```
data: {"type": "meta", "intent": "general_chat", "agent_type": "general"}  ← First event
data: {"content": "Hello", "done": false}                                   ← Content chunks
data: {"content": "", "done": true, "prompt_tokens": 66, ...}              ← Final event
data: [DONE]                                                                ← Stream end
```

## Database Schemas (9 schemas, 30+ tables)

| Schema | Tables | Purpose |
|--------|--------|---------|
| platform | products, tenants, user_identity_mappings, role_permissions | Multi-product, multi-tenant identity |
| chat | conversations, messages, conversation_summaries | Chat state |
| agents | ai_agents, ai_agent_versions, ai_agent_tools, ai_agent_knowledge | Agent registry |
| documents | documents, document_jobs, document_sections, document_chunks | Document processing |
| knowledge | knowledge_bases, knowledge_documents, embedding_configs, vector_collections | RAG/KB |
| workflows | ai_workflows, ai_workflow_versions, ai_workflow_steps, ai_workflow_runs | Workflow engine (Phase 7) |
| tools | tool_registry, tool_permissions, tool_execution_logs, mcp_servers | Tool/MCP (Phase 6) |
| usage | model_usage, token_usage | Token tracking |
| audit | audit_events, outbox_events | Audit trail |

## Message Flow (how a chat message works)

1. User sends message → `POST /api/v1/chat/conversations/{id}/messages`
2. **Parallel**: verify conversation ownership + fetch history
3. Save user message to `chat.messages`
4. Fetch attachment context (if documents uploaded to this conversation)
5. **Intent Detection**: keyword match → heuristic → LLM classify
6. **Agent Resolution**: map intent to agent (General/Knowledge/Attachment)
7. Send SSE `meta` event with intent + agent info
8. **Context Builder**: assemble system_prompt + KB/attachment content + history within 16K token budget
9. **Agent streams** via LLM provider → SSE content chunks to browser
10. Save assistant message with token counts
11. Send SSE `done` event with token usage
12. Send `[DONE]`

## How to Add a New Feature

### Adding a new API endpoint
1. Create route in `ai_platform_runtime/api/routes/`
2. Create Pydantic schemas in the same file
3. Create service in `ai_platform_runtime/services/`
4. Create repository in `ai_platform_runtime/repositories/` (if DB access needed)
5. Register router in `ai_platform_runtime/main.py`

### Adding a new LLM provider
1. Implement `LLMProvider` interface from `ai_platform_core/interfaces/llm_provider.py`
2. Place in `ai_platform_core/llm/providers/`
3. Register in `LLMGateway._initialize_providers()`

### Adding a new document parser
1. Implement `DocumentParser` from `ai_platform_core/knowledge/parsing/base_parser.py`
2. Place in `ai_platform_core/knowledge/parsing/`
3. Register in `ParserRegistry._register_defaults()`

### Adding a new agent type
1. Extend `BaseAgent` from `ai_platform_core/agents/base_agent.py`
2. Place in `ai_platform_core/agents/`
3. Add to `_AGENT_CLASSES` in `ai_platform_runtime/services/agent_registry.py`
4. Add intent mapping in `ai_platform_core/intelligence/resolver/agent_resolver.py`

## Running the Platform

```bash
# Development (all 9 containers)
cp .env.example .env
docker compose up -d --build

# Pull LLM models (first time)
docker exec neusix-ai-platform-ollama-1 ollama pull llama3.2
docker exec neusix-ai-platform-ollama-1 ollama pull nomic-embed-text

# Run tests
pip install -e ".[dev]"
pytest tests/ -v    # 48 tests

# Production
docker compose -f docker-compose.prod.yml up -d --build
```

## Environment Variables (key ones)

| Variable | Default | Purpose |
|----------|---------|---------|
| APP_DEBUG | false | Enables dev auth bypass + console logging |
| DB_HOST | postgres | PostgreSQL hostname |
| LLM_OLLAMA_BASE_URL | http://ollama:11434 | Ollama API endpoint |
| LLM_DEFAULT_MODEL | llama3.2 | Default chat model |
| EMBEDDING_DEFAULT_MODEL | nomic-embed-text | Default embedding model |
| EMBEDDING_DIMENSIONS | 768 | Vector dimensions |
| QDRANT_HOST | qdrant | Qdrant hostname |

## What's NOT Implemented (Out of Scope)

- Phase 6: Tools & MCP integration
- Phase 7: Workflow engine
- OCR (Tesseract) — interface exists, no implementation yet
- Conversation summarization — schema exists, not wired
- Reranking — interface exists, not wired
- Cloud storage adapters (S3, GCS, Azure) — interface exists, only local implemented
- Production auth (real JWT issuer) — dev mode bypass only
- Prometheus/Grafana monitoring — docker-compose.prod.yml has commented configs
