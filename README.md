# Neusix AI Platform

A reusable, multi-tenant Conversational AI and Agent Intelligence Platform for building AI-powered enterprise applications.

Designed as a common AI foundation that can be integrated with multiple products (AHAM, PeoplePulse, and future applications) without duplicating AI infrastructure.

## What's Implemented

### Phase 1: Platform Foundation
- FastAPI backend with async PostgreSQL (asyncpg, no ORM)
- 9 database schemas, 30+ tables via Flyway migrations
- Core interfaces: StorageClient, VectorStore, MessageBus, LLMProvider, EmbeddingProvider
- Authentication context (JWT + dev mode)
- Correlation ID + structured JSON logging middleware
- Local filesystem storage adapter
- Docker Compose with health checks for all services

### Phase 2: Conversational Engine
- Conversation CRUD APIs with tenant isolation
- Real-time SSE streaming (token-by-token)
- LLM Gateway with Ollama provider (llama3.2)
- Echo fallback provider (works without Ollama)
- Per-message and per-conversation token tracking
- React Chat Playground with markdown + code syntax highlighting

### Phase 3: Agent Intelligence
- Intent Detection Engine (keyword rules + context heuristics + LLM fallback)
- 9 intent types: general_chat, attachment_qa, knowledge_search, follow_up, etc.
- Agent Resolver — routes to best agent by intent, capabilities, product/tenant
- Context Builder — assembles LLM messages within token budget from multiple sources
- 3 built-in agents: GeneralAgent, KnowledgeAgent, AttachmentAgent
- Agent CRUD APIs with versioning + test endpoint
- UI shows intent badge, agent type badge, model, and token count per response

### Phase 4: Document Intelligence
- Document upload API with file validation
- 5 parsers: PDF (PyMuPDF), DOCX, XLSX, PPTX, TXT/MD/CSV
- Content normalization (whitespace, encoding, structure)
- Encrypted PDF detection with clear error messaging
- Parsed sections stored in PostgreSQL
- Temporary Attachment Q&A — upload a file, ask questions, AI answers from file content
- File upload UI with status indicators (uploading/ready/error)

### Phase 5: Knowledge Engine
- Qdrant vector store adapter (create/delete collections, upsert, query, payload filtering)
- Ollama embedding provider (nomic-embed-text, 768 dimensions)
- 3 chunking strategies: recursive, fixed-size, heading-based with configurable overlap
- Knowledge Base CRUD APIs
- Full indexing pipeline: upload → parse → normalize → chunk → embed → Qdrant upsert
- Vector similarity search with tenant-isolated filtering and relevance scoring
- Knowledge Base UI — create KBs, upload documents, search with score display

### Phase 8: Production Deployment
- Celery workers for async document processing (parser-worker, embedding-worker)
- RabbitMQ queue routing (document.extract, document.embedding, document.index)
- Production Docker Compose (docker-compose.prod.yml) with resource limits
- Kubernetes manifests with HPA (2-6 API replicas based on CPU/memory)
- Separate worker deployments for independent scaling
- Production frontend via Nginx (static build + API proxy + SSE support)
- Ollama integrated into Docker Compose (no manual setup)

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, FastAPI, Pydantic v2, asyncpg |
| Database | PostgreSQL 16 + Flyway migrations |
| Vector DB | Qdrant |
| Message Broker | RabbitMQ + Celery |
| Cache | Redis |
| LLM | Ollama (llama3.2) — extensible provider interface |
| Embeddings | Ollama (nomic-embed-text, 768d) |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Zustand, React Query |
| Deployment | Docker Compose, Kubernetes, Nginx |

## Quick Start

### Prerequisites
- Docker & Docker Compose

### One Command Start

```bash
cp .env.example .env
docker compose up -d --build
```

### Services

| Service | URL |
|---------|-----|
| Frontend | http://localhost:5173 |
| API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |
| RabbitMQ Management | http://localhost:15672 (guest/guest) |
| Qdrant Dashboard | http://localhost:6333/dashboard |

### Pull Ollama Models (first time only)

```bash
docker exec neusix-ai-platform-ollama-1 ollama pull llama3.2
docker exec neusix-ai-platform-ollama-1 ollama pull nomic-embed-text
```

## API Endpoints

### Chat
| Method | Path | Description |
|--------|------|-------------|
| POST | /api/v1/chat/conversations | Create conversation |
| GET | /api/v1/chat/conversations | List conversations |
| GET | /api/v1/chat/conversations/{id} | Get conversation |
| DELETE | /api/v1/chat/conversations/{id} | Delete conversation |
| POST | /api/v1/chat/conversations/{id}/messages | Send message (SSE stream) |
| GET | /api/v1/chat/conversations/{id}/messages | List messages |

### Agents
| Method | Path | Description |
|--------|------|-------------|
| POST | /api/v1/agents | Create agent |
| GET | /api/v1/agents | List agents |
| GET | /api/v1/agents/{id} | Get agent |
| PUT | /api/v1/agents/{id} | Update agent |
| POST | /api/v1/agents/{id}/test | Test agent |

### Documents
| Method | Path | Description |
|--------|------|-------------|
| POST | /api/v1/documents/upload | Upload document |
| GET | /api/v1/documents/{id} | Get document |
| GET | /api/v1/documents/{id}/sections | Get parsed sections |
| DELETE | /api/v1/documents/{id} | Delete document |

### Knowledge Bases
| Method | Path | Description |
|--------|------|-------------|
| POST | /api/v1/knowledge-bases | Create knowledge base |
| GET | /api/v1/knowledge-bases | List knowledge bases |
| POST | /api/v1/knowledge-bases/{id}/documents | Add document to KB |
| POST | /api/v1/knowledge-bases/{id}/search | Search KB (vector) |
| DELETE | /api/v1/knowledge-bases/{id} | Delete knowledge base |

## Container Architecture

```
9 containers — single docker compose up

neusix-ai-platform-api             → FastAPI (4 uvicorn workers)
neusix-ai-platform-frontend        → React + Vite (dev) / Nginx (prod)
neusix-ai-platform-parser-worker   → Celery — document parsing queue
neusix-ai-platform-embedding-worker→ Celery — embedding generation queue
neusix-ai-platform-ollama          → LLM + embedding model server
neusix-ai-platform-postgres        → PostgreSQL 16
neusix-ai-platform-qdrant          → Vector database
neusix-ai-platform-rabbitmq        → Message broker
neusix-ai-platform-redis           → Cache + Celery backend
```

## Project Structure

```
ai_platform_core/           — Reusable domain logic (no infrastructure deps)
  interfaces/               — Abstract contracts (Storage, VectorStore, LLM, Embedding)
  agents/                   — BaseAgent + General, Knowledge, Attachment agents
  intelligence/             — Intent detection, agent resolver, context builder
  llm/providers/            — Ollama + Echo providers
  embeddings/providers/     — Ollama embedding provider
  knowledge/                — Parsing, normalization, chunking, retrieval

ai_platform_runtime/        — Infrastructure and API layer
  api/routes/               — FastAPI route handlers
  api/middleware/            — Auth, correlation, logging
  services/                 — Business services (chat, agents, documents, knowledge)
  repositories/             — PostgreSQL data access
  workers/                  — Celery app + async tasks
  infrastructure/           — Qdrant, Redis, RabbitMQ, Storage adapters
  migrations/sql/           — Flyway migrations (V001-V011)

frontend/src/               — React + TypeScript + Tailwind
  features/playground/      — Chat UI with SSE streaming
  features/agents/          — Agent management
  features/knowledge/       — Knowledge base management
  features/monitoring/      — Platform health dashboard

deployment/
  docker/                   — Dockerfiles (API, Worker, Frontend)
  kubernetes/               — K8s manifests (API, Workers, Ingress, HPA)

tests/unit/                 — 48 unit tests
```

## Development Phases

- [x] Phase 1: Platform Foundation
- [x] Phase 2: Conversational Engine
- [x] Phase 3: Agent Intelligence
- [x] Phase 4: Document Intelligence
- [x] Phase 5: Knowledge Engine
- [ ] Phase 6: Tools and MCP (out of scope)
- [ ] Phase 7: Workflow Intelligence (out of scope)
- [x] Phase 8: Production Deployment

## Running Tests

```bash
pip install -e ".[dev]"
pytest tests/ -v
```

48 tests covering: interfaces, storage, agents, intent detection, agent resolver, context builder, settings.
