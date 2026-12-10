import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { BookOpen, Plus, Upload, Search, Trash2, FileText, Loader2, Database } from 'lucide-react';

interface KnowledgeBase {
  id: string;
  name: string;
  description: string | null;
  collection_name: string;
  embedding_model: string;
  chunk_strategy: string;
  chunk_size: number;
  document_count: number;
  total_chunks: number;
  status: string;
  created_at: string;
}

interface SearchResult {
  chunk_id: string;
  score: number;
  content: string;
  document_name: string | null;
  page_number: number | null;
  section_title: string | null;
}

export default function KnowledgePage() {
  const queryClient = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);
  const [createName, setCreateName] = useState('');
  const [createDesc, setCreateDesc] = useState('');
  const [creating, setCreating] = useState(false);

  const [activeKB, setActiveKB] = useState<string | null>(null);
  const [uploadingTo, setUploadingTo] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [searching, setSearching] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ['knowledge-bases'],
    queryFn: async () => {
      const resp = await fetch('/api/v1/knowledge-bases');
      return resp.json() as Promise<KnowledgeBase[]>;
    },
  });

  const handleCreate = async () => {
    if (!createName.trim()) return;
    setCreating(true);
    try {
      await fetch('/api/v1/knowledge-bases', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: createName, description: createDesc || undefined }),
      });
      queryClient.invalidateQueries({ queryKey: ['knowledge-bases'] });
      setShowCreate(false);
      setCreateName('');
      setCreateDesc('');
    } catch (e) {
      alert('Failed to create knowledge base');
    }
    setCreating(false);
  };

  const handleFileUpload = async (kbId: string, file: File) => {
    setUploadingTo(kbId);
    try {
      const formData = new FormData();
      formData.append('file', file);
      const resp = await fetch(`/api/v1/knowledge-bases/${kbId}/documents`, {
        method: 'POST',
        body: formData,
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({ detail: 'Upload failed' }));
        alert(err.detail);
      } else {
        queryClient.invalidateQueries({ queryKey: ['knowledge-bases'] });
      }
    } catch (e) {
      alert('Upload failed');
    }
    setUploadingTo(null);
  };

  const handleSearch = async (kbId: string) => {
    if (!searchQuery.trim()) return;
    setSearching(true);
    try {
      const resp = await fetch(`/api/v1/knowledge-bases/${kbId}/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: searchQuery, top_k: 5 }),
      });
      const results = await resp.json();
      setSearchResults(Array.isArray(results) ? results : []);
    } catch (e) {
      setSearchResults([]);
    }
    setSearching(false);
  };

  const handleDelete = async (kbId: string) => {
    if (!confirm('Delete this knowledge base and all indexed documents?')) return;
    await fetch(`/api/v1/knowledge-bases/${kbId}`, { method: 'DELETE' });
    queryClient.invalidateQueries({ queryKey: ['knowledge-bases'] });
    if (activeKB === kbId) setActiveKB(null);
  };

  const kbs = data || [];

  return (
    <div className="h-full overflow-y-auto">
      <div className="max-w-6xl mx-auto p-6">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-bold">Knowledge Bases</h1>
            <p className="text-sm text-[var(--color-text-secondary)] mt-1">
              Upload documents, index with Qdrant, and search with RAG
            </p>
          </div>
          <button
            onClick={() => setShowCreate(true)}
            className="flex items-center gap-2 px-4 py-2 bg-primary-600 text-white rounded-lg text-sm font-medium hover:bg-primary-700"
          >
            <Plus size={16} /> New Knowledge Base
          </button>
        </div>

        {/* Create dialog */}
        {showCreate && (
          <div className="border border-[var(--color-border)] rounded-xl p-5 bg-[var(--color-surface)] mb-6">
            <h3 className="font-semibold mb-3">Create Knowledge Base</h3>
            <div className="space-y-3">
              <input
                value={createName}
                onChange={(e) => setCreateName(e.target.value)}
                placeholder="Knowledge base name"
                className="w-full px-3 py-2 text-sm border border-[var(--color-border)] rounded-lg bg-[var(--color-bg)] focus:outline-none focus:ring-2 focus:ring-primary-500"
              />
              <input
                value={createDesc}
                onChange={(e) => setCreateDesc(e.target.value)}
                placeholder="Description (optional)"
                className="w-full px-3 py-2 text-sm border border-[var(--color-border)] rounded-lg bg-[var(--color-bg)] focus:outline-none focus:ring-2 focus:ring-primary-500"
              />
              <div className="flex gap-2">
                <button
                  onClick={handleCreate}
                  disabled={creating || !createName.trim()}
                  className="px-4 py-2 bg-primary-600 text-white text-sm rounded-lg hover:bg-primary-700 disabled:opacity-50"
                >
                  {creating ? <Loader2 size={14} className="animate-spin" /> : 'Create'}
                </button>
                <button
                  onClick={() => setShowCreate(false)}
                  className="px-4 py-2 text-sm border border-[var(--color-border)] rounded-lg hover:bg-gray-50 dark:hover:bg-gray-800"
                >
                  Cancel
                </button>
              </div>
            </div>
          </div>
        )}

        {isLoading ? (
          <div className="flex justify-center py-12">
            <Loader2 className="animate-spin text-primary-500" size={32} />
          </div>
        ) : kbs.length === 0 ? (
          <div className="border-2 border-dashed border-[var(--color-border)] rounded-xl p-12 text-center">
            <Database size={48} className="mx-auto mb-4 text-[var(--color-text-secondary)]" />
            <p className="text-[var(--color-text-secondary)]">No knowledge bases yet. Create one to start indexing documents.</p>
          </div>
        ) : (
          <div className="grid gap-4">
            {kbs.map((kb) => (
              <div key={kb.id} className="border border-[var(--color-border)] rounded-xl p-5 bg-[var(--color-surface)]">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-lg bg-emerald-100 dark:bg-emerald-900/30 flex items-center justify-center">
                      <BookOpen size={20} className="text-emerald-600 dark:text-emerald-400" />
                    </div>
                    <div>
                      <h3 className="font-semibold">{kb.name}</h3>
                      <p className="text-sm text-[var(--color-text-secondary)]">{kb.description || 'No description'}</p>
                    </div>
                  </div>
                  <button onClick={() => handleDelete(kb.id)} className="text-red-500 hover:text-red-700 p-1" title="Delete">
                    <Trash2 size={16} />
                  </button>
                </div>

                <div className="mt-3 flex flex-wrap gap-4 text-xs text-[var(--color-text-secondary)]">
                  <span>Documents: <strong>{kb.document_count}</strong></span>
                  <span>Chunks: <strong>{kb.total_chunks}</strong></span>
                  <span>Strategy: <strong>{kb.chunk_strategy}</strong></span>
                  <span>Model: <strong>{kb.embedding_model}</strong></span>
                  <span>Collection: <strong className="font-mono">{kb.collection_name}</strong></span>
                </div>

                {/* Actions */}
                <div className="mt-4 pt-3 border-t border-[var(--color-border)] space-y-3">
                  {/* Upload */}
                  <div className="flex items-center gap-2">
                    <label className="flex items-center gap-2 px-3 py-1.5 text-sm border border-[var(--color-border)] rounded-lg cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800">
                      {uploadingTo === kb.id ? <Loader2 size={14} className="animate-spin" /> : <Upload size={14} />}
                      Upload Document
                      <input
                        type="file"
                        className="hidden"
                        accept=".pdf,.docx,.xlsx,.pptx,.txt,.md,.csv"
                        onChange={(e) => {
                          const file = e.target.files?.[0];
                          if (file) handleFileUpload(kb.id, file);
                          e.target.value = '';
                        }}
                      />
                    </label>
                  </div>

                  {/* Search */}
                  <div className="flex gap-2">
                    <input
                      value={activeKB === kb.id ? searchQuery : ''}
                      onFocus={() => { setActiveKB(kb.id); setSearchResults([]); }}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      onKeyDown={(e) => e.key === 'Enter' && handleSearch(kb.id)}
                      placeholder="Search this knowledge base..."
                      className="flex-1 px-3 py-2 text-sm border border-[var(--color-border)] rounded-lg bg-[var(--color-bg)] focus:outline-none focus:ring-2 focus:ring-primary-500"
                    />
                    <button
                      onClick={() => handleSearch(kb.id)}
                      disabled={searching || !searchQuery.trim() || activeKB !== kb.id}
                      className="px-3 py-2 bg-primary-600 text-white text-sm rounded-lg hover:bg-primary-700 disabled:opacity-50"
                    >
                      {searching && activeKB === kb.id ? <Loader2 size={14} className="animate-spin" /> : <Search size={14} />}
                    </button>
                  </div>

                  {/* Search results */}
                  {activeKB === kb.id && searchResults.length > 0 && (
                    <div className="space-y-2">
                      <h4 className="text-sm font-medium">Search Results</h4>
                      {searchResults.map((r, i) => (
                        <div key={r.chunk_id} className="p-3 rounded-lg bg-gray-50 dark:bg-gray-800/50 text-sm">
                          <div className="flex items-center gap-2 mb-1 text-xs text-[var(--color-text-secondary)]">
                            <span className="font-medium text-primary-600 dark:text-primary-400">
                              Score: {(r.score * 100).toFixed(1)}%
                            </span>
                            {r.document_name && <span>| {r.document_name}</span>}
                            {r.page_number && <span>| Page {r.page_number}</span>}
                            {r.section_title && <span>| {r.section_title}</span>}
                          </div>
                          <p className="whitespace-pre-wrap">{r.content.slice(0, 300)}{r.content.length > 300 ? '...' : ''}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
