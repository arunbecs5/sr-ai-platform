import ReactMarkdown from 'react-markdown';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism';
import { User, Bot, Loader2 } from 'lucide-react';
import type { Message } from '@/stores/chat-store';
import clsx from 'clsx';

interface Props {
  message: Message;
}

export default function MessageBubble({ message }: Props) {
  const isUser = message.role === 'user';

  return (
    <div className={clsx('flex gap-3', isUser ? 'justify-end' : 'justify-start')}>
      {!isUser && (
        <div className="w-8 h-8 rounded-full bg-primary-100 dark:bg-primary-900/40 flex items-center justify-center shrink-0 mt-1">
          <Bot size={16} className="text-primary-600 dark:text-primary-400" />
        </div>
      )}

      <div
        className={clsx(
          'max-w-[75%] rounded-2xl px-4 py-3 text-sm leading-relaxed',
          isUser
            ? 'bg-primary-600 text-white rounded-br-md'
            : 'bg-[var(--color-surface)] border border-[var(--color-border)] rounded-bl-md',
        )}
      >
        {message.isStreaming && !message.content ? (
          <div className="flex items-center gap-2 text-[var(--color-text-secondary)]">
            <Loader2 size={14} className="animate-spin" />
            <span>Thinking...</span>
          </div>
        ) : isUser ? (
          <p className="whitespace-pre-wrap">{message.content}</p>
        ) : (
          <div className="prose prose-sm dark:prose-invert max-w-none">
            <ReactMarkdown
              components={{
                code({ className, children, ...props }) {
                  const match = /language-(\w+)/.exec(className || '');
                  const codeString = String(children).replace(/\n$/, '');
                  if (match) {
                    return (
                      <SyntaxHighlighter
                        style={oneDark}
                        language={match[1]}
                        PreTag="div"
                        className="rounded-lg !mt-2 !mb-2"
                      >
                        {codeString}
                      </SyntaxHighlighter>
                    );
                  }
                  return (
                    <code className="bg-gray-100 dark:bg-gray-800 px-1.5 py-0.5 rounded text-xs" {...props}>
                      {children}
                    </code>
                  );
                },
              }}
            >
              {message.content}
            </ReactMarkdown>
          </div>
        )}

        {/* Metadata — intent, agent, model, tokens */}
        {!isUser && !message.isStreaming && (message.model || message.promptTokens || message.intent) && (
          <div className="mt-2 pt-2 border-t border-[var(--color-border)] text-xs text-[var(--color-text-secondary)] flex items-center gap-2 flex-wrap">
            {message.intent && (
              <span className="inline-flex items-center px-1.5 py-0.5 rounded bg-purple-50 dark:bg-purple-900/30 text-purple-700 dark:text-purple-300 font-medium"
                    title="Detected intent">
                {message.intent.replace(/_/g, ' ')}
              </span>
            )}
            {message.agentType && (
              <span className="inline-flex items-center px-1.5 py-0.5 rounded bg-blue-50 dark:bg-blue-900/30 text-blue-700 dark:text-blue-300 font-medium"
                    title="Agent type">
                {message.agentType} agent
              </span>
            )}
            {message.model && (
              <span className="inline-flex items-center px-1.5 py-0.5 rounded bg-gray-100 dark:bg-gray-800 font-mono">
                {message.model}
              </span>
            )}
            {(message.promptTokens !== undefined && message.promptTokens > 0) && (
              <span title={`Prompt: ${message.promptTokens} | Completion: ${message.completionTokens || 0}`}
                    className="text-primary-600 dark:text-primary-400 font-medium">
                {((message.promptTokens || 0) + (message.completionTokens || 0)).toLocaleString()} tokens
              </span>
            )}
          </div>
        )}
      </div>

      {isUser && (
        <div className="w-8 h-8 rounded-full bg-gray-200 dark:bg-gray-700 flex items-center justify-center shrink-0 mt-1">
          <User size={16} className="text-gray-600 dark:text-gray-300" />
        </div>
      )}
    </div>
  );
}
