# Neusix AI Platform — Architecture Diagrams

## 1. High-Level System Architecture

```mermaid
graph TB
    subgraph Clients["Client Applications"]
        AHAM["AHAM<br/>(Enterprise Knowledge)"]
        PP["PeoplePulse<br/>(HRMS)"]
        FUTURE["Future AI Apps"]
        UI["React Frontend<br/>:5173"]
    end

    subgraph Gateway["API & Access Layer"]
        NGINX["Nginx / Ingress<br/>:80"]
        AUTH["Auth Middleware<br/>(JWT + RBAC)"]
        CORS["CORS + Correlation ID"]
        RATE["Rate Limiting"]
    end

    subgraph API["FastAPI API Servers (HPA: 2-6 replicas)"]
        CHAT_API["Chat API<br/>/api/v1/chat/*"]
        AGENT_API["Agent API<br/>/api/v1/agents/*"]
        DOC_API["Document API<br/>/api/v1/documents/*"]
        KB_API["Knowledge API<br/>/api/v1/knowledge-bases/*"]
        HEALTH["Health API<br/>/api/v1/health/*"]
    end

    subgraph Intelligence["Agent Intelligence Engine"]
        INTENT["Intent Detector<br/>(9 intent types)"]
        RESOLVER["Agent Resolver<br/>(capability matching)"]
        CTX["Context Builder<br/>(token-budget aware)"]
    end

    subgraph Agents["AI Agents"]
        GEN["General Agent"]
        KB_AGENT["Knowledge Agent<br/>(RAG + Citations)"]
        ATT["Attachment Agent<br/>(Document Q&A)"]
    end

    subgraph LLMLayer["LLM Gateway"]
        GW["LLM Gateway<br/>(provider routing + fallback)"]
        OLLAMA_P["Ollama Provider"]
        ECHO["Echo Provider<br/>(fallback)"]
    end

    subgraph DocPipeline["Document Processing Pipeline"]
        PARSER["Parser Registry<br/>(PDF/DOCX/XLSX/PPTX/TXT)"]
        NORM["Content Normalizer"]
        CHUNKER["Document Chunker<br/>(recursive/fixed/heading)"]
        EMBEDDER["Embedding Service<br/>(nomic-embed-text)"]
    end

    subgraph Workers["Celery Workers"]
        PW["Parser Worker<br/>(2 replicas × 3 concurrency)"]
        EW["Embedding Worker<br/>(2 replicas × 2 concurrency)"]
        IW["Indexing Worker"]
    end

    subgraph Infrastructure["Infrastructure"]
        PG[("PostgreSQL 16<br/>9 schemas, 30+ tables")]
        QDRANT[("Qdrant<br/>Vector Database")]
        RMQ["RabbitMQ<br/>Message Broker"]
        REDIS["Redis<br/>Cache + Results"]
        STORAGE["Local Storage<br/>(extensible to S3/GCS)"]
        OLLAMA["Ollama<br/>llama3.2 + nomic-embed-text"]
    end

    Clients --> NGINX
    NGINX --> AUTH --> API
    
    CHAT_API --> INTENT --> RESOLVER --> Agents
    Agents --> CTX --> GW
    GW --> OLLAMA_P --> OLLAMA
    GW -.-> ECHO
    
    DOC_API --> PARSER --> NORM
    KB_API --> CHUNKER --> EMBEDDER --> QDRANT
    
    DOC_API --> RMQ --> Workers
    PW --> PARSER
    EW --> EMBEDDER
    IW --> QDRANT
    
    API --> PG
    API --> REDIS
    Workers --> PG
    KB_AGENT --> QDRANT
    ATT --> STORAGE
    DOC_API --> STORAGE

    style Clients fill:#e3f2fd,stroke:#1565c0
    style Gateway fill:#fff3e0,stroke:#e65100
    style API fill:#e8f5e9,stroke:#2e7d32
    style Intelligence fill:#f3e5f5,stroke:#7b1fa2
    style Agents fill:#fce4ec,stroke:#c62828
    style LLMLayer fill:#fff8e1,stroke:#f9a825
    style DocPipeline fill:#e0f7fa,stroke:#00838f
    style Workers fill:#fbe9e7,stroke:#bf360c
    style Infrastructure fill:#f5f5f5,stroke:#616161
```

## 2. Container Deployment Architecture

```mermaid
graph TB
    subgraph Docker["Docker Compose / Kubernetes Cluster"]
        subgraph FrontendTier["Frontend Tier"]
            FE1["frontend:80<br/>Nginx + React SPA<br/>256MB"]
        end

        subgraph APITier["API Tier (HPA: 2-6)"]
            API1["api-1:8000<br/>4 uvicorn workers<br/>1GB"]
            API2["api-2:8000<br/>4 uvicorn workers<br/>1GB"]
        end

        subgraph WorkerTier["Worker Tier (Independent Scaling)"]
            PW1["parser-worker-1<br/>Q: document.extract<br/>concurrency: 3"]
            PW2["parser-worker-2<br/>Q: document.extract<br/>concurrency: 3"]
            EW1["embedding-worker-1<br/>Q: document.embedding<br/>concurrency: 2"]
            EW2["embedding-worker-2<br/>Q: document.embedding<br/>concurrency: 2"]
            IW1["indexing-worker<br/>Q: document.index<br/>concurrency: 4"]
        end

        subgraph DataTier["Data Tier"]
            PG[("PostgreSQL 16<br/>200 max connections<br/>2GB / 2 CPU")]
            QDRANT[("Qdrant<br/>Vector DB<br/>2GB / 2 CPU")]
            REDIS[("Redis 7<br/>512MB LRU cache")]
            RMQ["RabbitMQ 3.13<br/>Management UI :15672<br/>1GB"]
        end

        subgraph LLMTier["LLM Tier"]
            OLLAMA["Ollama<br/>llama3.2 (3.2B)<br/>nomic-embed-text<br/>4GB / 4 CPU"]
        end

        subgraph StorageTier["Storage"]
            VOL["Persistent Volume<br/>/data/storage"]
        end
    end

    FE1 -->|"/api/*"| API1
    FE1 -->|"/api/*"| API2
    API1 --> PG
    API2 --> PG
    API1 --> REDIS
    API2 --> REDIS
    API1 --> RMQ
    API1 --> OLLAMA
    API2 --> OLLAMA
    API1 --> QDRANT
    RMQ --> PW1
    RMQ --> PW2
    RMQ --> EW1
    RMQ --> EW2
    RMQ --> IW1
    EW1 --> OLLAMA
    EW2 --> OLLAMA
    IW1 --> QDRANT
    PW1 --> VOL
    PW2 --> VOL
    API1 --> VOL

    style FrontendTier fill:#e3f2fd
    style APITier fill:#e8f5e9
    style WorkerTier fill:#fbe9e7
    style DataTier fill:#f5f5f5
    style LLMTier fill:#fff8e1
    style StorageTier fill:#efebe9
```

## 3. Chat Message Flow (SSE Streaming)

```mermaid
sequenceDiagram
    participant U as User (Browser)
    participant FE as React Frontend
    participant API as FastAPI
    participant ID as Intent Detector
    participant AR as Agent Resolver
    participant AG as Agent (General/KB/Attachment)
    participant CB as Context Builder
    participant LLM as Ollama (llama3.2)
    participant DB as PostgreSQL

    U->>FE: Type message + Enter
    FE->>API: POST /chat/conversations/{id}/messages (stream=true)
    
    par Parallel
        API->>DB: Verify conversation ownership
        API->>DB: Fetch message history (last 20)
    end
    
    API->>DB: Save user message
    API->>ID: Detect intent (keyword → heuristic → LLM)
    ID-->>API: {intent: "general_chat", confidence: 0.85}
    
    API->>AR: Resolve agent (intent + capabilities + product)
    AR-->>API: {agent: "system:general", type: "general"}
    
    API-->>FE: SSE: {"type": "meta", "intent": "general_chat", "agent_type": "general"}
    
    API->>AG: agent.stream(context)
    AG->>CB: Build context (system_prompt + history + attachments + KB)
    CB-->>AG: Assembled messages (within 16K token budget)
    
    AG->>LLM: POST /api/chat (stream=true)
    
    loop Token by Token
        LLM-->>AG: {"content": "word"}
        AG-->>API: LLMStreamChunk
        API-->>FE: SSE: {"content": "word", "done": false}
        FE-->>U: Render token in real-time
    end
    
    LLM-->>AG: Final chunk (prompt_tokens, completion_tokens)
    AG-->>API: Done
    API->>DB: Save assistant message + token counts
    API->>DB: Update conversation stats
    API-->>FE: SSE: {"done": true, "prompt_tokens": 66, "completion_tokens": 42}
    API-->>FE: SSE: [DONE]
```

## 4. Document Upload & Attachment Q&A Flow

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Frontend
    participant API as FastAPI
    participant ST as Local Storage
    participant PR as Parser Registry
    participant NM as Normalizer
    participant DB as PostgreSQL
    participant LLM as Ollama

    U->>FE: Click paperclip → Select PDF
    FE->>API: POST /documents/upload (multipart)
    
    API->>API: Validate file (type, size, MIME)
    API->>ST: Store file (tenant/documents/uuid.pdf)
    API->>DB: Create document record (status: uploaded)
    API->>DB: Create processing job (status: queued)
    
    Note over API: Synchronous for attachments
    
    API->>ST: Read file bytes
    API->>PR: Parse (auto-select: PDFParser)
    PR->>PR: Extract text, headings, tables per page
    PR-->>API: ParsedDocument (sections[])
    
    API->>NM: Normalize (whitespace, encoding, structure)
    NM-->>API: Cleaned sections
    
    API->>DB: Save document_sections
    API->>DB: Update status → "ready"
    API-->>FE: 202 {status: "ready", sections: 5}
    FE-->>U: Green "Ready" badge
    
    Note over U: User asks a question about the file
    
    U->>FE: "What was the Q3 revenue?"
    FE->>API: POST /chat/conversations/{id}/messages
    API->>DB: Fetch attachment sections for conversation
    API->>API: Intent: attachment_qa (has_attachments=true)
    API->>API: Agent: AttachmentAgent
    API->>API: Inject file content into LLM context
    API->>LLM: Stream with document content
    LLM-->>FE: "According to the report, Q3 revenue was $2.8M"
```

## 5. Knowledge Base Indexing & RAG Search Flow

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI
    participant ST as Storage
    participant PR as Parser
    participant CH as Chunker
    participant EM as Embedding (nomic-embed-text)
    participant QD as Qdrant
    participant DB as PostgreSQL
    participant LLM as Ollama (llama3.2)

    Note over U,DB: Document Indexing Pipeline
    
    U->>API: POST /knowledge-bases/{id}/documents
    API->>ST: Store file
    API->>PR: Parse document
    PR-->>API: ParsedDocument
    API->>CH: Chunk (recursive, 512 tokens, 50 overlap)
    CH-->>API: Chunk[] (5 chunks)
    
    loop Each batch of chunks
        API->>EM: POST /api/embed (batch of texts)
        EM-->>API: float[768][] embeddings
    end
    
    API->>QD: Upsert points with payloads
    Note over QD: Payload: tenant_id, kb_id,<br/>doc_id, content, page_number
    API->>DB: Save chunks + vector IDs
    API->>DB: Update KB stats (doc_count, chunk_count)
    
    Note over U,LLM: RAG Search Flow
    
    U->>API: POST /knowledge-bases/{id}/search {query: "leave policy"}
    API->>EM: Embed query → float[768]
    API->>QD: query_points(vector, filter: tenant_id + kb_id, top_k: 5)
    QD-->>API: Ranked results with scores
    API-->>U: [{score: 0.75, content: "...", document: "policy.txt"}]
    
    Note over U,LLM: Knowledge Q&A (Chat Mode)
    
    U->>API: "How many leave days do I get?" (in KB conversation)
    API->>API: Intent: knowledge_search → KnowledgeAgent
    API->>EM: Embed query
    API->>QD: Vector search (top 5)
    QD-->>API: Retrieved chunks with scores
    API->>API: Context Builder: system_prompt + KB chunks + history + user msg
    API->>LLM: Generate with grounded context
    LLM-->>U: "Employees get 24 days paid leave per year..." [with citations]
```

## 6. Database Schema Architecture

```mermaid
erDiagram
    PRODUCTS ||--o{ TENANTS : has
    PRODUCTS ||--o{ ROLE_PERMISSIONS : defines
    TENANTS ||--o{ USER_IDENTITY_MAPPINGS : contains
    TENANTS ||--o{ CONVERSATIONS : owns
    TENANTS ||--o{ DOCUMENTS : owns
    TENANTS ||--o{ KNOWLEDGE_BASES : owns
    
    CONVERSATIONS ||--o{ MESSAGES : contains
    CONVERSATIONS ||--o{ CONVERSATION_SUMMARIES : has
    CONVERSATIONS ||--o{ DOCUMENTS : attachments
    
    AI_AGENTS ||--o{ AI_AGENT_VERSIONS : versioned
    AI_AGENT_VERSIONS ||--o{ AI_AGENT_TOOLS : uses
    AI_AGENT_VERSIONS ||--o{ AI_AGENT_KNOWLEDGE : references
    
    DOCUMENTS ||--o{ DOCUMENT_JOBS : processing
    DOCUMENTS ||--o{ DOCUMENT_SECTIONS : parsed_into
    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : chunked_into
    
    KNOWLEDGE_BASES ||--o{ KNOWLEDGE_DOCUMENTS : indexes
    KNOWLEDGE_BASES ||--o{ VECTOR_COLLECTIONS : stores_in
    
    WORKFLOWS ||--o{ WORKFLOW_VERSIONS : versioned
    WORKFLOW_VERSIONS ||--o{ WORKFLOW_STEPS : contains
    WORKFLOWS ||--o{ WORKFLOW_RUNS : executes
    
    TOOL_REGISTRY ||--o{ TOOL_PERMISSIONS : authorized_by
    TOOL_REGISTRY ||--o{ TOOL_EXECUTION_LOGS : logged

    PRODUCTS {
        uuid id PK
        varchar code UK
        varchar name
        jsonb settings
    }
    TENANTS {
        uuid id PK
        uuid product_id FK
        varchar code
        varchar name
    }
    CONVERSATIONS {
        uuid id PK
        uuid tenant_id FK
        varchar user_id
        varchar mode
        int message_count
        bigint total_prompt_tokens
    }
    MESSAGES {
        uuid id PK
        uuid conversation_id FK
        varchar role
        text content
        int prompt_tokens
        int completion_tokens
    }
    DOCUMENTS {
        uuid id PK
        uuid tenant_id FK
        varchar original_filename
        varchar status
        varchar storage_key
        varchar doc_type
    }
    KNOWLEDGE_BASES {
        uuid id PK
        uuid tenant_id FK
        varchar collection_name
        varchar embedding_model
        int document_count
        int total_chunks
    }
    AI_AGENTS {
        uuid id PK
        uuid product_id FK
        varchar code
        varchar agent_type
        boolean is_system
    }
```

## 7. Scaling Strategy for 300+ Users

```mermaid
graph LR
    subgraph Load["300+ Concurrent Users"]
        U1["~250 browsing/idle"]
        U2["~30 active chat"]
        U3["~20 uploading docs"]
    end

    subgraph API_Scale["API Layer"]
        A1["API Pod 1<br/>4 workers"]
        A2["API Pod 2<br/>4 workers"]
        A3["API Pod 3<br/>4 workers"]
        HPA["HPA: 2→6 pods<br/>CPU > 70%"]
    end

    subgraph Worker_Scale["Worker Layer"]
        PW["Parser Workers ×2<br/>6 concurrent parses"]
        EW["Embedding Workers ×2<br/>4 concurrent embeds"]
        IW["Indexing Worker ×1<br/>4 concurrent upserts"]
    end

    subgraph LLM_Scale["LLM Layer — BOTTLENECK"]
        OL["Ollama<br/>~5 concurrent inferences<br/>⚠️ Scale with GPU"]
    end

    subgraph Data_Scale["Data Layer"]
        PG["PostgreSQL<br/>200 connections<br/>Read replicas"]
        QD["Qdrant<br/>Millions of vectors<br/>Cluster mode"]
        RQ["RabbitMQ<br/>Durable queues"]
    end

    U2 --> API_Scale
    U3 --> API_Scale
    API_Scale --> LLM_Scale
    API_Scale --> Worker_Scale
    Worker_Scale --> LLM_Scale
    API_Scale --> Data_Scale
    Worker_Scale --> Data_Scale

    style LLM_Scale fill:#fff3e0,stroke:#e65100,stroke-width:3px
    style Load fill:#e3f2fd
```

### Scaling Recommendations

| Component | Current | 300+ Users | Action |
|-----------|---------|------------|--------|
| API | 1 pod, 4 workers | 3-6 pods, 4 workers each | HPA on CPU/memory |
| PostgreSQL | Single, 20 connections | Managed DB, 200 connections, read replicas | Move to Cloud SQL / RDS |
| Qdrant | Single node | Cluster mode (3 nodes) | Qdrant Cloud or self-managed cluster |
| RabbitMQ | Single node | 3-node cluster | Managed or clustered |
| Redis | Single node | Sentinel (3 nodes) | ElastiCache / Memorystore |
| **Ollama** | **Single, CPU** | **GPU instance or hosted API** | **Switch to vLLM + GPU or OpenAI/Anthropic API** |
| Parser Workers | 2 pods | 4-6 pods | Scale by queue depth (KEDA) |
| Embedding Workers | 2 pods | 2-4 pods | Scale by queue depth |
| Storage | Local filesystem | S3 / GCS / Azure Blob | Implement cloud storage adapter |
