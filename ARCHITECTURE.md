# Architecture — Conversational AI Platform

## Overview

A reusable, multi-tenant AI application development platform providing conversational AI, agent intelligence, document processing, knowledge retrieval, workflow execution, and tool integration.

## Design Principles

1. **Platform-first** — build AI infrastructure once, consumed by multiple products (AHAM, PeoplePulse, etc.)
2. **Multi-tenant isolation** — every resource scoped by product_id + tenant_id
3. **Provider-independent** — abstract interfaces for LLM, embedding, storage, vector DB, message bus
4. **Async-first** — FastAPI + asyncpg, background workers via Celery + RabbitMQ
5. **Clean architecture** — core logic independent of infrastructure; repository + service layers

## Package Structure

```
ai_platform_core/       — Reusable domain logic (no infrastructure deps)
  interfaces/            — Abstract contracts (StorageClient, VectorStore, LLMProvider, etc.)
  agents/                — BaseAgent, agent implementations
  intelligence/          — Intent detection, resolver, planner, context, memory, evaluator
  llm/                   — LLM gateway, provider adapters (Ollama, etc.)
  embeddings/            — Embedding providers, batching
  knowledge/             — Ingestion, parsing, chunking, retrieval, reranking
  workflows/             — Engine, definitions, executors, state
  tools/                 — Registry, executor, MCP client

ai_platform_runtime/     — Infrastructure, API, workers (depends on core)
  api/                   — FastAPI routes, middleware, dependencies
  services/              — Business service layer
  repositories/          — PostgreSQL data access (asyncpg, no ORM)
  workers/               — Celery workers per queue
  infrastructure/        — Provider implementations (Postgres, Qdrant, RabbitMQ, Redis, Storage)
  migrations/            — Flyway SQL migrations
  config/                — Application settings

frontend/                — React + TypeScript + Vite + Tailwind
```

## Data Flow — General Chat (Mode 1)

```
User → API → AuthContext → ConversationService
  → ChatService → build context (history)
  → LLMGateway → OllamaProvider
  → stream SSE response → save message → update stats
```

## Data Flow — Knowledge Q&A (Mode 3)

```
Upload: User → API → StorageClient → RabbitMQ → Workers pipeline
  → Parse → Normalize → Chunk → Embed → Qdrant (indexed)

Query: User → IntentDetection → KnowledgeAgent
  → query embedding → Qdrant search → Rerank
  → ContextBuilder → LLM → Answer with citations
```

## Database Schemas

| Schema | Purpose |
|---|---|
| platform | Products, tenants, identity mappings, roles |
| chat | Conversations, messages, summaries |
| agents | Agent definitions, versions, tools, knowledge |
| documents | Documents, jobs, sections, chunks |
| knowledge | Knowledge bases, embeddings, vector collections |
| workflows | Workflow definitions, runs, steps, events |
| tools | Tool registry, permissions, execution logs, MCP servers |
| usage | Model usage, token tracking |
| audit | Audit events, transactional outbox |

## Security Model

- Identity resolved from JWT token (never from request body)
- Tenant isolation enforced at repository layer
- Document access validated against PostgreSQL before vector retrieval
- Role-based permissions per product
- Tool execution requires authorization check
- Write operations may require user confirmation

## Technology Stack

- **Backend**: Python 3.12+, FastAPI, Pydantic v2, asyncpg
- **Database**: PostgreSQL 16+ with Flyway migrations
- **Vector DB**: Qdrant
- **Message Broker**: RabbitMQ + Celery
- **Cache**: Redis
- **LLM**: Ollama (initial), extensible provider interface
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Zustand, React Query
- **Deployment**: Docker Compose (dev), Kubernetes (prod)
