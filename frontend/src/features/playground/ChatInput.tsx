import { useState, useRef, useCallback } from 'react';
import { Send, Paperclip, StopCircle, X, FileText, Loader2 } from 'lucide-react';
import { api } from '@/services/api';

interface Props {
  onSend: (content: string) => void;
  disabled?: boolean;
  conversationId?: string | null;
  onFileUploaded?: () => void;
}

interface UploadingFile {
  name: string;
  status: 'uploading' | 'ready' | 'error';
  documentId?: string;
  error?: string;
}

export default function ChatInput({ onSend, disabled, conversationId, onFileUploaded }: Props) {
  const [input, setInput] = useState('');
  const [uploadedFiles, setUploadedFiles] = useState<UploadingFile[]>([]);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleSubmit = useCallback(() => {
    const trimmed = input.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setInput('');
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  }, [input, disabled, onSend]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const handleInput = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInput(e.target.value);
    const el = e.target;
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 200) + 'px';
  };

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || !conversationId) return;

    for (const file of Array.from(files)) {
      const fileEntry: UploadingFile = { name: file.name, status: 'uploading' };
      setUploadedFiles(prev => [...prev, fileEntry]);

      try {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('conversation_id', conversationId);
        formData.append('doc_type', 'attachment');

        const resp = await fetch('/api/v1/documents/upload', {
          method: 'POST',
          body: formData,
        });

        if (!resp.ok) {
          const err = await resp.json().catch(() => ({ detail: 'Upload failed' }));
          throw new Error(err.detail);
        }

        const doc = await resp.json();
        setUploadedFiles(prev =>
          prev.map(f => f.name === file.name
            ? { ...f, status: 'ready' as const, documentId: doc.id }
            : f
          )
        );
        onFileUploaded?.();
      } catch (err) {
        setUploadedFiles(prev =>
          prev.map(f => f.name === file.name
            ? { ...f, status: 'error' as const, error: (err as Error).message }
            : f
          )
        );
      }
    }

    // Reset file input
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const removeFile = (name: string) => {
    setUploadedFiles(prev => prev.filter(f => f.name !== name));
  };

  return (
    <div className="border-t border-[var(--color-border)] bg-[var(--color-surface)] p-4">
      {/* Uploaded files display */}
      {uploadedFiles.length > 0 && (
        <div className="flex flex-wrap gap-2 mb-3 max-w-4xl mx-auto">
          {uploadedFiles.map((f) => (
            <div
              key={f.name}
              className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs border ${
                f.status === 'ready'
                  ? 'bg-green-50 border-green-200 text-green-700 dark:bg-green-900/20 dark:border-green-800 dark:text-green-300'
                  : f.status === 'error'
                  ? 'bg-red-50 border-red-200 text-red-700 dark:bg-red-900/20 dark:border-red-800 dark:text-red-300'
                  : 'bg-blue-50 border-blue-200 text-blue-700 dark:bg-blue-900/20 dark:border-blue-800 dark:text-blue-300'
              }`}
            >
              {f.status === 'uploading' ? (
                <Loader2 size={12} className="animate-spin" />
              ) : (
                <FileText size={12} />
              )}
              <span className="max-w-[150px] truncate">{f.name}</span>
              {f.status === 'ready' && <span className="text-green-500">Ready</span>}
              {f.status === 'error' && <span title={f.error}>Failed</span>}
              <button onClick={() => removeFile(f.name)} className="hover:opacity-70">
                <X size={12} />
              </button>
            </div>
          ))}
        </div>
      )}

      <div className="flex items-end gap-2 max-w-4xl mx-auto">
        <input
          ref={fileInputRef}
          type="file"
          className="hidden"
          accept=".pdf,.docx,.xlsx,.pptx,.txt,.md,.csv"
          multiple
          onChange={handleFileSelect}
        />
        <button
          onClick={() => fileInputRef.current?.click()}
          disabled={!conversationId}
          className="p-2.5 rounded-lg text-[var(--color-text-secondary)] hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors disabled:opacity-30"
          title="Attach file (PDF, DOCX, XLSX, PPTX, TXT)"
        >
          <Paperclip size={18} />
        </button>

        <div className="flex-1 relative">
          <textarea
            ref={textareaRef}
            value={input}
            onChange={handleInput}
            onKeyDown={handleKeyDown}
            placeholder={
              uploadedFiles.some(f => f.status === 'ready')
                ? "Ask a question about the uploaded file..."
                : "Type your message... (Enter to send, Shift+Enter for newline)"
            }
            rows={1}
            className="w-full resize-none rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent placeholder:text-[var(--color-text-secondary)]"
            disabled={disabled}
          />
        </div>

        {disabled ? (
          <button
            className="p-2.5 rounded-lg bg-red-100 text-red-600 hover:bg-red-200 dark:bg-red-900/30 dark:text-red-400 transition-colors"
            title="Stop generation"
          >
            <StopCircle size={18} />
          </button>
        ) : (
          <button
            onClick={handleSubmit}
            disabled={!input.trim()}
            className="p-2.5 rounded-lg bg-primary-600 text-white hover:bg-primary-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            title="Send message"
          >
            <Send size={18} />
          </button>
        )}
      </div>
    </div>
  );
}
