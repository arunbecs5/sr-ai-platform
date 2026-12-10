import { Plus, MessageSquare, Loader2 } from 'lucide-react';
import { useChatStore } from '@/stores/chat-store';
import clsx from 'clsx';

interface Props {
  onSelect: (id: string) => void;
  onNew: () => void;
  activeId: string | null;
  isLoading?: boolean;
}

export default function ConversationList({ onSelect, onNew, activeId, isLoading }: Props) {
  const { conversations } = useChatStore();

  return (
    <div className="w-72 border-r border-[var(--color-border)] bg-[var(--color-surface)] flex flex-col">
      <div className="p-3 border-b border-[var(--color-border)]">
        <button
          onClick={onNew}
          className="w-full flex items-center justify-center gap-2 px-4 py-2.5 bg-primary-600 hover:bg-primary-700 text-white rounded-lg text-sm font-medium transition-colors"
        >
          <Plus size={16} />
          New Conversation
        </button>
      </div>

      <div className="flex-1 overflow-y-auto">
        {isLoading ? (
          <div className="p-6 flex items-center justify-center text-[var(--color-text-secondary)]">
            <Loader2 size={20} className="animate-spin" />
          </div>
        ) : conversations.length === 0 ? (
          <div className="p-6 text-center text-sm text-[var(--color-text-secondary)]">
            No conversations yet. Click "New Conversation" to start.
          </div>
        ) : (
          conversations.map((conv) => (
            <button
              key={conv.id}
              onClick={() => onSelect(conv.id)}
              className={clsx(
                'w-full text-left px-4 py-3 border-b border-[var(--color-border)] hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors',
                activeId === conv.id && 'bg-primary-50 dark:bg-primary-900/20',
              )}
            >
              <div className="flex items-center gap-2">
                <MessageSquare size={14} className="text-[var(--color-text-secondary)] shrink-0" />
                <span className="text-sm font-medium truncate">
                  {conv.title || 'Untitled'}
                </span>
              </div>
              <div className="mt-1 flex items-center gap-2 text-xs text-[var(--color-text-secondary)]">
                <span>{conv.messageCount} messages</span>
                <span className="capitalize">{conv.mode}</span>
              </div>
            </button>
          ))
        )}
      </div>
    </div>
  );
}
