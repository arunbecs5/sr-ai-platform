-- V004: Agents schema — definitions, versions, tools, knowledge

CREATE TABLE agents.ai_agents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_id UUID NOT NULL REFERENCES platform.products(id),
    tenant_id UUID REFERENCES platform.tenants(id),
    code VARCHAR(100) NOT NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    agent_type VARCHAR(50) NOT NULL DEFAULT 'general',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_system BOOLEAN NOT NULL DEFAULT FALSE,
    settings JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX idx_agents_code ON agents.ai_agents(
    product_id,
    COALESCE(tenant_id, '00000000-0000-0000-0000-000000000000'::UUID),
    code
);
CREATE INDEX idx_agents_product ON agents.ai_agents(product_id);
CREATE INDEX idx_agents_tenant ON agents.ai_agents(tenant_id);

CREATE TABLE agents.ai_agent_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id UUID NOT NULL REFERENCES agents.ai_agents(id) ON DELETE CASCADE,
    version VARCHAR(20) NOT NULL,
    system_prompt TEXT NOT NULL,
    model VARCHAR(100) NOT NULL,
    temperature NUMERIC(3,2) NOT NULL DEFAULT 0.70,
    max_tokens INT NOT NULL DEFAULT 4096,
    capabilities TEXT[] NOT NULL DEFAULT '{}',
    config JSONB NOT NULL DEFAULT '{}',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(agent_id, version)
);

CREATE INDEX idx_agent_versions_agent ON agents.ai_agent_versions(agent_id);

CREATE TABLE agents.ai_agent_tools (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_version_id UUID NOT NULL REFERENCES agents.ai_agent_versions(id) ON DELETE CASCADE,
    tool_id UUID NOT NULL,
    is_required BOOLEAN NOT NULL DEFAULT FALSE,
    config JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(agent_version_id, tool_id)
);

CREATE TABLE agents.ai_agent_knowledge (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_version_id UUID NOT NULL REFERENCES agents.ai_agent_versions(id) ON DELETE CASCADE,
    knowledge_base_id UUID NOT NULL,
    priority INT NOT NULL DEFAULT 0,
    config JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(agent_version_id, knowledge_base_id)
);
