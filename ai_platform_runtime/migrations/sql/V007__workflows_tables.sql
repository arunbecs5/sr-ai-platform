-- V007: Workflows schema — definitions, versions, steps, runs, events

CREATE TABLE workflows.ai_workflows (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_id UUID NOT NULL REFERENCES platform.products(id),
    tenant_id UUID REFERENCES platform.tenants(id),
    code VARCHAR(100) NOT NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    trigger_type VARCHAR(50) NOT NULL DEFAULT 'manual',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE workflows.ai_workflow_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_id UUID NOT NULL REFERENCES workflows.ai_workflows(id) ON DELETE CASCADE,
    version INT NOT NULL,
    definition JSONB NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(workflow_id, version)
);

CREATE TABLE workflows.ai_workflow_steps (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_version_id UUID NOT NULL REFERENCES workflows.ai_workflow_versions(id) ON DELETE CASCADE,
    step_id VARCHAR(100) NOT NULL,
    step_type VARCHAR(50) NOT NULL,
    step_order INT NOT NULL,
    config JSONB NOT NULL DEFAULT '{}',
    next_steps JSONB,
    conditions JSONB,
    retry_policy JSONB,
    timeout_seconds INT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(workflow_version_id, step_id)
);

CREATE TABLE workflows.ai_workflow_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_id UUID NOT NULL REFERENCES workflows.ai_workflows(id),
    workflow_version_id UUID NOT NULL REFERENCES workflows.ai_workflow_versions(id),
    tenant_id UUID NOT NULL,
    product_id UUID NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    conversation_id UUID,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    current_step VARCHAR(100),
    input_data JSONB NOT NULL DEFAULT '{}',
    output_data JSONB,
    error_details JSONB,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_workflow_runs_workflow ON workflows.ai_workflow_runs(workflow_id);
CREATE INDEX idx_workflow_runs_tenant ON workflows.ai_workflow_runs(tenant_id);
CREATE INDEX idx_workflow_runs_status ON workflows.ai_workflow_runs(status);

CREATE TABLE workflows.ai_workflow_step_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_run_id UUID NOT NULL REFERENCES workflows.ai_workflow_runs(id) ON DELETE CASCADE,
    step_id VARCHAR(100) NOT NULL,
    step_type VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    input_data JSONB,
    output_data JSONB,
    error_details JSONB,
    retry_count INT NOT NULL DEFAULT 0,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_step_runs_workflow ON workflows.ai_workflow_step_runs(workflow_run_id);

CREATE TABLE workflows.ai_workflow_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_run_id UUID NOT NULL REFERENCES workflows.ai_workflow_runs(id) ON DELETE CASCADE,
    event_type VARCHAR(100) NOT NULL,
    step_id VARCHAR(100),
    data JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_workflow_events_run ON workflows.ai_workflow_events(workflow_run_id, created_at);
