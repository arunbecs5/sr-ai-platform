import { create } from 'zustand';

export interface Message {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  model?: string;
  promptTokens?: number;
  completionTokens?: number;
  intent?: string;
  agentType?: string;
  citations?: Record<string, unknown>[];
  createdAt: string;
  isStreaming?: boolean;
}

export interface Conversation {
  id: string;
  title: string | null;
  mode: string;
  status: string;
  messageCount: number;
  createdAt: string;
  updatedAt: string;
}

interface ChatStore {
  conversations: Conversation[];
  activeConversationId: string | null;
  messages: Message[];
  isLoading: boolean;
  isStreaming: boolean;

  setConversations: (conversations: Conversation[]) => void;
  setActiveConversation: (id: string | null) => void;
  setMessages: (messages: Message[]) => void;
  addMessage: (message: Message) => void;
  updateStreamingMessage: (content: string) => void;
  updateStreamingMeta: (meta: { intent?: string; agentType?: string }) => void;
  finalizeStreamingMessage: (data: {
    id: string;
    model?: string;
    promptTokens?: number;
    completionTokens?: number;
    intent?: string;
    agentType?: string;
  }) => void;
  setLoading: (loading: boolean) => void;
  setStreaming: (streaming: boolean) => void;
}

export const useChatStore = create<ChatStore>((set) => ({
  conversations: [],
  activeConversationId: null,
  messages: [],
  isLoading: false,
  isStreaming: false,

  setConversations: (conversations) => set({ conversations }),
  setActiveConversation: (id) => set({ activeConversationId: id }),
  setMessages: (messages) => set({ messages }),

  addMessage: (message) =>
    set((state) => ({ messages: [...state.messages, message] })),

  updateStreamingMessage: (content) =>
    set((state) => {
      if (!content) return state;
      const msgs = [...state.messages];
      const last = msgs[msgs.length - 1];
      if (last && last.isStreaming) {
        msgs[msgs.length - 1] = { ...last, content: last.content + content };
      }
      return { messages: msgs };
    }),

  updateStreamingMeta: (meta) =>
    set((state) => {
      const msgs = [...state.messages];
      const last = msgs[msgs.length - 1];
      if (last && last.isStreaming) {
        msgs[msgs.length - 1] = { ...last, ...meta };
      }
      return { messages: msgs };
    }),

  finalizeStreamingMessage: (data) =>
    set((state) => {
      const msgs = [...state.messages];
      const last = msgs[msgs.length - 1];
      if (last && last.isStreaming) {
        msgs[msgs.length - 1] = {
          ...last,
          id: data.id,
          model: data.model,
          promptTokens: data.promptTokens,
          completionTokens: data.completionTokens,
          intent: data.intent || last.intent,
          agentType: data.agentType || last.agentType,
          isStreaming: false,
        };
      }
      return { messages: msgs, isStreaming: false };
    }),

  setLoading: (isLoading) => set({ isLoading }),
  setStreaming: (isStreaming) => set({ isStreaming }),
}));
