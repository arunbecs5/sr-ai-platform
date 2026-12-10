import { useEffect, useCallback } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useChatStore } from '@/stores/chat-store';
import { api } from '@/services/api';
import ConversationList from './ConversationList';
import ChatPanel from './ChatPanel';

export default function PlaygroundPage() {
  const queryClient = useQueryClient();
  const { activeConversationId, setActiveConversation, setConversations, setMessages } =
    useChatStore();

  const { data: conversationList, error, isLoading } = useQuery({
    queryKey: ['conversations'],
    queryFn: () => api.conversations.list(1, 50),
    refetchInterval: 15_000,
  });

  useEffect(() => {
    if (conversationList?.items) {
      setConversations(
        conversationList.items.map((c) => ({
          id: c.id,
          title: c.title,
          mode: c.mode,
          status: c.status,
          messageCount: c.message_count,
          createdAt: c.created_at,
          updatedAt: c.updated_at,
        })),
      );
    }
  }, [conversationList, setConversations]);

  const handleSelectConversation = useCallback(
    async (id: string) => {
      setActiveConversation(id);
      try {
        const msgs = await api.conversations.messages(id);
        setMessages(
          msgs.map((m) => ({
            id: m.id,
            role: m.role as 'user' | 'assistant',
            content: m.content,
            model: m.model ?? undefined,
            promptTokens: m.prompt_tokens,
            completionTokens: m.completion_tokens,
            citations: m.citations ?? undefined,
            createdAt: m.created_at,
          })),
        );
      } catch (err) {
        console.error('Failed to load messages', err);
        setMessages([]);
      }
    },
    [setActiveConversation, setMessages],
  );

  const handleNewConversation = useCallback(async () => {
    try {
      const conv = await api.conversations.create({ title: 'New Chat', mode: 'general' });
      setActiveConversation(conv.id);
      setMessages([]);
      // Refresh the conversation list immediately
      queryClient.invalidateQueries({ queryKey: ['conversations'] });
    } catch (err) {
      console.error('Failed to create conversation', err);
    }
  }, [setActiveConversation, setMessages, queryClient]);

  if (error) {
    return (
      <div className="flex-1 flex items-center justify-center text-red-500">
        <div className="text-center">
          <h2 className="text-lg font-semibold mb-2">API Connection Error</h2>
          <p className="text-sm">{(error as Error).message}</p>
          <p className="text-xs mt-2 text-[var(--color-text-secondary)]">
            Make sure the backend is running at the expected address.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-full">
      <ConversationList
        onSelect={handleSelectConversation}
        onNew={handleNewConversation}
        activeId={activeConversationId}
        isLoading={isLoading}
      />
      <ChatPanel conversationId={activeConversationId} />
    </div>
  );
}
