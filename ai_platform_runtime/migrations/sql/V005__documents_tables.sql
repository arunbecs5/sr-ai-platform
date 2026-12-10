-- V005: Documents schema — documents, jobs, sections, chunks

CREATE TABLE documents.documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES platform.tenants(id),
    product_id UUID NOT NULL REFERENCES platform.products(id),
    user_id VARCHAR(255) NOT NULL,
    conversation_id UUID,
    knowledge_base_id UUID,
    filename VARCHAR(500) NOT NULL,
    original_filename VARCHAR(500) NOT NULL,
    content_type VARCHAR(100) NOT NULL,
    file_size BIGINT NOT NULL,
    storage_key VARCHAR(1000) NOT NULL,
    file_hash VARCHAR(128),
    page_count INT,
    doc_type VARCHAR(50) NOT NULL DEFAULT 'attachment',
    status VARCHAR(50) NOT NULL DEFAULT 'uploaded',
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_documents_tenant ON documents.documents(tenant_id);
CREATE INDEX idx_documents_conversation ON documents.documents(conversation_id);
CREATE INDEX idx_documents_kb ON documents.documents(knowledge_base_id);
CREATE INDEX idx_documents_status ON documents.documents(status);
CREATE INDEX idx_documents_user ON documents.documents(tenant_id, user_id);

CREATE TABLE documents.document_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    product_id UUID NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    document_id UUID NOT NULL REFERENCES documents.documents(id) ON DELETE CASCADE,
    conversation_id UUID,
    job_type VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'uploaded',
    current_stage VARCHAR(50),
    priority INT NOT NULL DEFAULT 0,
    retry_count INT NOT NULL DEFAULT 0,
    max_retries INT NOT NULL DEFAULT 3,
    error_details JSONB,
    worker_id VARCHAR(255),
    checkpoints JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_doc_jobs_document ON documents.document_jobs(document_id);
CREATE INDEX idx_doc_jobs_status ON documents.document_jobs(status);
CREATE INDEX idx_doc_jobs_tenant ON documents.document_jobs(tenant_id);
CREATE INDEX idx_doc_jobs_priority ON documents.document_jobs(priority DESC, created_at ASC);

CREATE TABLE documents.document_job_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID NOT NULL REFERENCES documents.document_jobs(id) ON DELETE CASCADE,
    stage VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL,
    message TEXT,
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_job_events_job ON documents.document_job_events(job_id, created_at);

CREATE TABLE documents.document_sections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES documents.documents(id) ON DELETE CASCADE,
    section_index INT NOT NULL,
    title VARCHAR(500),
    content TEXT NOT NULL,
    page_number INT,
    section_type VARCHAR(50) NOT NULL DEFAULT 'text',
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_doc_sections_document ON documents.document_sections(document_id, section_index);

CREATE TABLE documents.document_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES documents.documents(id) ON DELETE CASCADE,
    section_id UUID REFERENCES documents.document_sections(id),
    chunk_index INT NOT NULL,
    content TEXT NOT NULL,
    token_count INT NOT NULL DEFAULT 0,
    page_number INT,
    embedding_model VARCHAR(100),
    embedding_dimensions INT,
    vector_id VARCHAR(255),
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_doc_chunks_document ON documents.document_chunks(document_id, chunk_index);
CREATE INDEX idx_doc_chunks_vector ON documents.document_chunks(vector_id);
