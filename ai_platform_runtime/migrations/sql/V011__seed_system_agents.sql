-- V011: Seed system agents for the default product

-- General Agent
INSERT INTO agents.ai_agents (product_id, code, name, description, agent_type, is_system)
SELECT p.id, 'general', 'General Assistant',
       'General-purpose conversational AI for open-ended questions and discussions',
       'general', TRUE
FROM platform.products p WHERE p.code = 'default'
ON CONFLICT DO NOTHING;

INSERT INTO agents.ai_agent_versions (agent_id, version, system_prompt, model, temperature, max_tokens, capabilities)
SELECT a.id, '1.0.0',
       'You are a helpful, accurate, and concise AI assistant. Answer the user''s question directly. If you are unsure, say so. Use markdown formatting where appropriate.',
       'llama3.2', 0.70, 4096,
       ARRAY['general_chat']
FROM agents.ai_agents a
JOIN platform.products p ON p.id = a.product_id
WHERE p.code = 'default' AND a.code = 'general'
AND NOT EXISTS (SELECT 1 FROM agents.ai_agent_versions WHERE agent_id = a.id);

-- Knowledge Agent
INSERT INTO agents.ai_agents (product_id, code, name, description, agent_type, is_system)
SELECT p.id, 'knowledge', 'Knowledge Assistant',
       'Answers questions from the knowledge base with source citations',
       'knowledge', TRUE
FROM platform.products p WHERE p.code = 'default'
ON CONFLICT DO NOTHING;

INSERT INTO agents.ai_agent_versions (agent_id, version, system_prompt, model, temperature, max_tokens, capabilities)
SELECT a.id, '1.0.0',
       'You are a knowledge assistant. Answer questions using ONLY the provided knowledge context. If the context does not contain enough information, say so clearly. Always cite your sources by referencing the document name and page number when available. Use markdown formatting.',
       'llama3.2', 0.30, 4096,
       ARRAY['knowledge_retrieval']
FROM agents.ai_agents a
JOIN platform.products p ON p.id = a.product_id
WHERE p.code = 'default' AND a.code = 'knowledge'
AND NOT EXISTS (SELECT 1 FROM agents.ai_agent_versions WHERE agent_id = a.id);

-- Attachment Agent
INSERT INTO agents.ai_agents (product_id, code, name, description, agent_type, is_system)
SELECT p.id, 'attachment', 'Document Q&A Assistant',
       'Answers questions about uploaded file attachments',
       'attachment', TRUE
FROM platform.products p WHERE p.code = 'default'
ON CONFLICT DO NOTHING;

INSERT INTO agents.ai_agent_versions (agent_id, version, system_prompt, model, temperature, max_tokens, capabilities)
SELECT a.id, '1.0.0',
       'You are a document analysis assistant. Answer questions about the attached documents. Reference specific sections, pages, or content from the attachments. If the attachments don''t contain relevant information, say so. Use markdown formatting.',
       'llama3.2', 0.30, 4096,
       ARRAY['attachment_qa']
FROM agents.ai_agents a
JOIN platform.products p ON p.id = a.product_id
WHERE p.code = 'default' AND a.code = 'attachment'
AND NOT EXISTS (SELECT 1 FROM agents.ai_agent_versions WHERE agent_id = a.id);
