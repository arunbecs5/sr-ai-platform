import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Bot, Plus, Play, Pencil, Loader2 } from 'lucide-react';
import { api } from '@/services/api';

interface Agent {
  id: string;
  code: string;
  name: string;
  description: string | null;
  agent_type: string;
  is_system: boolean;
  model: string | null;
  temperature: number;
  max_tokens: number;
  capabilities: string[];
  system_prompt: string | null;
}

export default function AgentsPage() {
  const queryClient = useQueryClient();
  const [testAgentId, setTestAgentId] = useState<string | null>(null);
  const [testMessage, setTestMessage] = useState('');
  const [testResult, setTestResult] = useState<string | null>(null);
  const [testLoading, setTestLoading] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ['agents'],
    queryFn: async () => {
      const resp = await fetch('/api/v1/agents');
      return resp.json() as Promise<{ items: Agent[]; total: number }>;
    },
  });

  const handleTest = async (agentId: string) => {
    if (!testMessage.trim()) return;
    setTestLoading(true);
    setTestResult(null);
    try {
      const resp = await fetch(`/api/v1/agents/${agentId}/test`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: testMessage }),
      });
      const result = await resp.json();
      setTestResult(result.response || result.detail);
    } catch (e) {
      setTestResult('Error testing agent');
    }
    setTestLoading(false);
  };

  const agents = data?.items || [];

  return (
    <div className="h-full overflow-y-auto">
      <div className="max-w-6xl mx-auto p-6">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-bold">Agents</h1>
            <p className="text-sm text-[var(--color-text-secondary)] mt-1">
              Manage AI agents — system and custom
            </p>
          </div>
        </div>

        {isLoading ? (
          <div className="flex justify-center py-12">
            <Loader2 className="animate-spin text-primary-500" size={32} />
          </div>
        ) : (
          <div className="grid gap-4">
            {agents.map((agent) => (
              <div
                key={agent.id}
                className="border border-[var(--color-border)] rounded-xl p-5 bg-[var(--color-surface)]"
              >
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-lg bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center">
                      <Bot size={20} className="text-primary-600 dark:text-primary-400" />
                    </div>
                    <div>
                      <h3 className="font-semibold">{agent.name}</h3>
                      <p className="text-sm text-[var(--color-text-secondary)]">
                        {agent.description || 'No description'}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {agent.is_system && (
                      <span className="px-2 py-0.5 text-xs rounded-full bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300">
                        System
                      </span>
                    )}
                    <span className="px-2 py-0.5 text-xs rounded-full bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300">
                      {agent.agent_type}
                    </span>
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap gap-4 text-xs text-[var(--color-text-secondary)]">
                  <span>Model: <strong>{agent.model || 'default'}</strong></span>
                  <span>Temperature: <strong>{agent.temperature}</strong></span>
                  <span>Max tokens: <strong>{agent.max_tokens}</strong></span>
                  <span>
                    Capabilities:{' '}
                    {agent.capabilities.map((c) => (
                      <span key={c} className="inline-block ml-1 px-1.5 py-0.5 rounded bg-purple-50 dark:bg-purple-900/20 text-purple-700 dark:text-purple-300">
                        {c}
                      </span>
                    ))}
                  </span>
                </div>

                {agent.system_prompt && (
                  <div className="mt-3 p-3 rounded-lg bg-gray-50 dark:bg-gray-800/50 text-xs font-mono max-h-20 overflow-y-auto">
                    {agent.system_prompt}
                  </div>
                )}

                {/* Test section */}
                <div className="mt-4 pt-3 border-t border-[var(--color-border)]">
                  {testAgentId === agent.id ? (
                    <div className="space-y-2">
                      <div className="flex gap-2">
                        <input
                          value={testMessage}
                          onChange={(e) => setTestMessage(e.target.value)}
                          onKeyDown={(e) => e.key === 'Enter' && handleTest(agent.id)}
                          placeholder="Type a test message..."
                          className="flex-1 px-3 py-2 text-sm border border-[var(--color-border)] rounded-lg bg-[var(--color-bg)] focus:outline-none focus:ring-2 focus:ring-primary-500"
                        />
                        <button
                          onClick={() => handleTest(agent.id)}
                          disabled={testLoading}
                          className="px-4 py-2 bg-primary-600 text-white text-sm rounded-lg hover:bg-primary-700 disabled:opacity-50"
                        >
                          {testLoading ? <Loader2 size={14} className="animate-spin" /> : 'Send'}
                        </button>
                        <button
                          onClick={() => { setTestAgentId(null); setTestResult(null); }}
                          className="px-3 py-2 text-sm border border-[var(--color-border)] rounded-lg hover:bg-gray-50 dark:hover:bg-gray-800"
                        >
                          Close
                        </button>
                      </div>
                      {testResult && (
                        <div className="p-3 rounded-lg bg-gray-50 dark:bg-gray-800/50 text-sm whitespace-pre-wrap max-h-60 overflow-y-auto">
                          {testResult}
                        </div>
                      )}
                    </div>
                  ) : (
                    <button
                      onClick={() => { setTestAgentId(agent.id); setTestMessage(''); setTestResult(null); }}
                      className="flex items-center gap-2 text-sm text-primary-600 dark:text-primary-400 hover:underline"
                    >
                      <Play size={14} /> Test this agent
                    </button>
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
