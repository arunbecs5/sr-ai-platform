/**
 * API client for the Conversational AI Platform.
 *
 * In development (Vite dev server), requests to /api/* are proxied to the
 * backend by vite.config.ts.  The VITE_API_URL env var is only needed when the
 * frontend is served as a static build that talks directly to the API.
 */
const API_BASE = import.meta.env.VITE_API_URL || '/api/v1';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const url = `${API_BASE}${path}`;
  console.debug('[api]', options?.method || 'GET', url);

  const resp = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
    ...options,
  });

  if (!resp.ok) {
    const error = await resp.json().catch(() => ({ detail: resp.statusText }));
    console.error('[api] error', resp.status, error);
    throw new Error(error.detail || `Request failed: ${resp.status}`);
  }

  if (resp.status === 204) return undefined as T;
  return resp.json();
}

// --- Conversations ---

export interface ConversationDTO {
  id: string;
  title: string | null;
  agent_id: string | null;
  mode: string;
  status: string;
  message_count: number;
  total_prompt_tokens: number;
  total_completion_tokens: number;
  last_message_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface MessageDTO {
  id: string;
  conversation_id: string;
  role: string;
  content: string;
  model: string | null;
  prompt_tokens: number;
  completion_tokens: number;
  citations: Record<string, unknown>[] | null;
  created_at: string;
}

export interface ConversationListDTO {
  items: ConversationDTO[];
  total: number;
  page: number;
  page_size: number;
}

export const api = {
  conversations: {
    list: (page = 1, pageSize = 20) =>
      request<ConversationListDTO>(`/chat/conversations?page=${page}&page_size=${pageSize}`),

    create: (data: { title?: string; mode?: string }) =>
      request<ConversationDTO>('/chat/conversations', {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    get: (id: string) =>
      request<ConversationDTO>(`/chat/conversations/${id}`),

    delete: (id: string) =>
      request<void>(`/chat/conversations/${id}`, { method: 'DELETE' }),

    messages: (id: string, limit = 50) =>
      request<MessageDTO[]>(`/chat/conversations/${id}/messages?limit=${limit}`),
  },

  chat: {
    sendMessageStream: async function* (
      conversationId: string,
      content: string,
    ): AsyncGenerator<{
      type?: string;
      content?: string;
      done?: boolean;
      message_id?: string;
      model?: string;
      prompt_tokens?: number;
      completion_tokens?: number;
      total_tokens?: number;
      intent?: string;
      intent_confidence?: number;
      agent_id?: string;
      agent_type?: string;
    }> {
      const url = `${API_BASE}/chat/conversations/${conversationId}/messages`;
      console.debug('[api] POST (stream)', url);

      const resp = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content, stream: true }),
      });

      if (!resp.ok) {
        const error = await resp.json().catch(() => ({ detail: resp.statusText }));
        throw new Error(error.detail || `Stream failed: ${resp.status}`);
      }

      const reader = resp.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const data = line.slice(6).trim();
            if (data === '[DONE]') return;
            try {
              const parsed = JSON.parse(data);
              // Normalize: ensure content is always a string, done is always a boolean
              yield {
                ...parsed,
                content: parsed.content ?? '',
                done: parsed.done ?? false,
              };
            } catch {
              // skip malformed chunks
            }
          }
        }
      }
    },

    sendMessage: (conversationId: string, content: string) =>
      request<MessageDTO>(`/chat/conversations/${conversationId}/messages`, {
        method: 'POST',
        body: JSON.stringify({ content, stream: false }),
      }),
  },

  health: {
    check: () => request<{ status: string }>('/health'),
    ready: () => request<{ status: string; checks: Record<string, string> }>('/health/ready'),
  },
};
