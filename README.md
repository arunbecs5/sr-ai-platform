# Neusix AI Platform

A reusable, multi-tenant AI application development platform for building intelligent conversational applications.

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Ollama running locally (for LLM inference)
- Node.js 20+ (for frontend development)

### Development Setup

```bash
# 1. Clone and configure
cp .env.example .env

# 2. Start infrastructure + API
docker compose up --build

# 3. Services available at:
#    API:          http://localhost:8000
#    API Docs:     http://localhost:8000/docs
#    Frontend:     http://localhost:5173
#    RabbitMQ UI:  http://localhost:15672
#    Qdrant:       http://localhost:6333/dashboard
```

### Without Docker (local development)

```bash
# Backend
pip install -e ".[dev]"
export PYTHONPATH=.
export APP_DEBUG=true
export DB_HOST=localhost
uvicorn ai_platform_runtime.main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev

# Run tests
pytest tests/ -v
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | /api/v1/health | Liveness check |
| GET | /api/v1/health/ready | Readiness check |
| POST | /api/v1/chat/conversations | Create conversation |
| GET | /api/v1/chat/conversations | List conversations |
| GET | /api/v1/chat/conversations/{id} | Get conversation |
| DELETE | /api/v1/chat/conversations/{id} | Delete conversation |
| POST | /api/v1/chat/conversations/{id}/messages | Send message (SSE stream) |
| GET | /api/v1/chat/conversations/{id}/messages | List messages |

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full system design.

## Project Structure

```
ai_platform_core/       — Reusable domain logic and interfaces
ai_platform_runtime/     — FastAPI app, services, repositories, workers
frontend/                — React + TypeScript + Vite
tests/                   — Unit, integration, load, security tests
deployment/              — Docker, Kubernetes manifests
```

## Development Phases

- [x] Phase 1: Platform Foundation
- [x] Phase 2: Conversational Engine
- [ ] Phase 3: Agent Intelligence
- [ ] Phase 4: Document Intelligence
- [ ] Phase 5: Knowledge Engine
- [ ] Phase 6: Tools and MCP
- [ ] Phase 7: Workflow Intelligence
- [ ] Phase 8: Production Readiness
