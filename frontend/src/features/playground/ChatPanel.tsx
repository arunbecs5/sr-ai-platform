import { useRef, useEffect } from 'react';
import { useChatStore } from '@/stores/chat-store';
import { api } from '@/services/api';
import MessageBubble from './MessageBubble';
import ChatInput from './ChatInput';

interface Props {
  conversationId: string | null;
}

export default function ChatPanel({ conversationId }: Props) {
  const {
    messages, isStreaming, addMessage, updateStreamingMessage,
    updateStreamingMeta, finalizeStreamingMessage, setStreaming,
  } = useChatStore();
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' });
  }, [messages]);

  const handleSend = async (content: string) => {
    if (!conversationId || isStreaming) return;

    addMessage({
      id: `temp-${Date.now()}`,
      role: 'user',
      content,
      createdAt: new Date().toISOString(),
    });

    addMessage({
      id: `streaming-${Date.now()}`,
      role: 'assistant',
      content: '',
      createdAt: new Date().toISOString(),
      isStreaming: true,
    });

    setStreaming(true);

    try {
      for await (const chunk of api.chat.sendMessageStream(conversationId, content)) {
        // Meta event: intent/agent info (no content)
        if (chunk.type === 'meta' || (!('content' in chunk) && !('done' in chunk))) {
          updateStreamingMeta({
            intent: chunk.intent,
            agentType: chunk.agent_type,
          });
          continue;
        }

        // Done event: finalize message with metadata
        if (chunk.done) {
          finalizeStreamingMessage({
            id: chunk.message_id || '',
            model: chunk.model,
            promptTokens: chunk.prompt_tokens,
            completionTokens: chunk.completion_tokens,
            intent: chunk.intent,
            agentType: chunk.agent_type,
          });
          continue;
        }

        // Content chunk: append text (guard against undefined)
        if (chunk.content) {
          updateStreamingMessage(chunk.content);
        }
      }
    } catch (err) {
      updateStreamingMessage('\n\n*Error generating response. Please try again.*');
      finalizeStreamingMessage({ id: 'error' });
    }
  };

  if (!conversationId) {
    return (
      <div className="flex-1 flex items-center justify-center text-[var(--color-text-secondary)]">
        <div className="text-center">
          <h2 className="text-xl font-semibold mb-2">AI Chat Playground</h2>
          <p className="text-sm">Select a conversation or create a new one to start chatting.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col">
      <div ref={scrollRef} className="flex-1 overflow-y-auto px-6 py-4 space-y-4">
        {messages.length === 0 ? (
          <div className="flex items-center justify-center h-full text-[var(--color-text-secondary)] text-sm">
            Start a conversation by typing a message below.
          </div>
        ) : (
          messages.map((msg, i) => <MessageBubble key={msg.id || i} message={msg} />)
        )}
      </div>
      <ChatInput
        onSend={handleSend}
        disabled={isStreaming}
        conversationId={conversationId}
      />
    </div>
  );
}
