-- V010: Seed default platform data for development

INSERT INTO platform.products (code, name, description)
VALUES ('aham', 'AHAM', 'Enterprise knowledge management and AI workflow automation')
ON CONFLICT (code) DO NOTHING;

INSERT INTO platform.products (code, name, description)
VALUES ('peoplepulse', 'PeoplePulse', 'HRMS, recruitment, and HR automation')
ON CONFLICT (code) DO NOTHING;

-- Default tenant for development
INSERT INTO platform.tenants (product_id, code, name)
SELECT p.id, 'dev-tenant', 'Development Tenant'
FROM platform.products p WHERE p.code = 'aham'
ON CONFLICT (product_id, code) DO NOTHING;

-- Default role permissions for AHAM
INSERT INTO platform.role_permissions (product_id, role_name, permission, resource_type)
SELECT p.id, role_name, permission, resource_type
FROM platform.products p,
     (VALUES
         ('admin', 'conversation:*', 'conversation'),
         ('admin', 'agent:*', 'agent'),
         ('admin', 'knowledge:*', 'knowledge'),
         ('admin', 'document:*', 'document'),
         ('admin', 'workflow:*', 'workflow'),
         ('admin', 'tool:*', 'tool'),
         ('admin', 'settings:*', 'settings'),
         ('user', 'conversation:read', 'conversation'),
         ('user', 'conversation:create', 'conversation'),
         ('user', 'document:upload', 'document'),
         ('user', 'knowledge:search', 'knowledge'),
         ('user', 'agent:execute', 'agent'),
         ('viewer', 'conversation:read', 'conversation'),
         ('viewer', 'knowledge:search', 'knowledge')
     ) AS perms(role_name, permission, resource_type)
WHERE p.code = 'aham'
ON CONFLICT (product_id, role_name, permission, resource_type) DO NOTHING;
