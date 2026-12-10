-- V008: Tools schema — registry, permissions, execution logs, MCP servers

CREATE TABLE tools.tool_registry (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_id UUID NOT NULL REFERENCES platform.products(id),
    tenant_id UUID REFERENCES platform.tenants(id),
    code VARCHAR(100) NOT NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    tool_type VARCHAR(50) NOT NULL DEFAULT 'internal',
    input_schema JSONB NOT NULL DEFAULT '{}',
    output_schema JSONB NOT NULL DEFAULT '{}',
    is_read_only BOOLEAN NOT NULL DEFAULT TRUE,
    requires_confirmation BOOLEAN NOT NULL DEFAULT FALSE,
    timeout_seconds INT NOT NULL DEFAULT 30,
    retry_policy JSONB,
    execution_mode VARCHAR(50) NOT NULL DEFAULT 'sync',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_tools_product ON tools.tool_registry(product_id);

CREATE TABLE tools.tool_permissions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tool_id UUID NOT NULL REFERENCES tools.tool_registry(id) ON DELETE CASCADE,
    role_name VARCHAR(100) NOT NULL,
    can_execute BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(tool_id, role_name)
);

CREATE TABLE tools.tool_execution_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tool_id UUID NOT NULL REFERENCES tools.tool_registry(id),
    tenant_id UUID NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    conversation_id UUID,
    input_data JSONB,
    output_data JSONB,
    status VARCHAR(50) NOT NULL,
    duration_ms INT,
    error_details JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_tool_logs_tool ON tools.tool_execution_logs(tool_id, created_at DESC);
CREATE INDEX idx_tool_logs_tenant ON tools.tool_execution_logs(tenant_id);

CREATE TABLE tools.mcp_servers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_id UUID NOT NULL REFERENCES platform.products(id),
    tenant_id UUID REFERENCES platform.tenants(id),
    name VARCHAR(255) NOT NULL,
    url VARCHAR(1000) NOT NULL,
    transport VARCHAR(50) NOT NULL DEFAULT 'stdio',
    auth_config JSONB NOT NULL DEFAULT '{}',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_health_check TIMESTAMPTZ,
    health_status VARCHAR(50),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
