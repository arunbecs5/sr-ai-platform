-- V006: Knowledge schema — knowledge bases, documents, embeddings, collections

CREATE TABLE knowledge.knowledge_bases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES platform.tenants(id),
    product_id UUID NOT NULL REFERENCES platform.products(id),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    collection_name VARCHAR(255) NOT NULL,
    embedding_model VARCHAR(100) NOT NULL,
    embedding_dimensions INT NOT NULL,
    chunk_strategy VARCHAR(50) NOT NULL DEFAULT 'recursive',
    chunk_size INT NOT NULL DEFAULT 512,
    chunk_overlap INT NOT NULL DEFAULT 50,
    status VARCHAR(50) NOT NULL DEFAULT 'active',
    document_count INT NOT NULL DEFAULT 0,
    total_chunks INT NOT NULL DEFAULT 0,
    settings JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_kb_tenant ON knowledge.knowledge_bases(tenant_id);
CREATE INDEX idx_kb_product ON knowledge.knowledge_bases(product_id);
CREATE INDEX idx_kb_collection ON knowledge.knowledge_bases(collection_name);

CREATE TABLE knowledge.knowledge_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    knowledge_base_id UUID NOT NULL REFERENCES knowledge.knowledge_bases(id) ON DELETE CASCADE,
    document_id UUID NOT NULL REFERENCES documents.documents(id),
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    chunk_count INT NOT NULL DEFAULT 0,
    indexed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(knowledge_base_id, document_id)
);

CREATE INDEX idx_kb_docs_kb ON knowledge.knowledge_documents(knowledge_base_id);

CREATE TABLE knowledge.embedding_configs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_id UUID NOT NULL REFERENCES platform.products(id),
    name VARCHAR(100) NOT NULL,
    provider VARCHAR(50) NOT NULL,
    model VARCHAR(100) NOT NULL,
    dimensions INT NOT NULL,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    settings JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE knowledge.vector_collections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    knowledge_base_id UUID NOT NULL REFERENCES knowledge.knowledge_bases(id),
    collection_name VARCHAR(255) NOT NULL UNIQUE,
    vector_size INT NOT NULL,
    distance_metric VARCHAR(20) NOT NULL DEFAULT 'Cosine',
    point_count BIGINT NOT NULL DEFAULT 0,
    status VARCHAR(50) NOT NULL DEFAULT 'active',
    settings JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
