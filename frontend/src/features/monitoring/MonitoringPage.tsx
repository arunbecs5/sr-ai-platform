import { useQuery } from '@tanstack/react-query';
import { Activity, MessageSquare, Bot, FileText, Zap, Loader2 } from 'lucide-react';

interface ConvStats {
  total: number;
}

export default function MonitoringPage() {
  const { data: convData } = useQuery({
    queryKey: ['monitoring-conversations'],
    queryFn: async () => {
      const resp = await fetch('/api/v1/chat/conversations?page=1&page_size=1');
      return resp.json() as Promise<{ total: number; items: any[] }>;
    },
    refetchInterval: 10_000,
  });

  const { data: agentData } = useQuery({
    queryKey: ['monitoring-agents'],
    queryFn: async () => {
      const resp = await fetch('/api/v1/agents');
      return resp.json() as Promise<{ total: number; items: any[] }>;
    },
    refetchInterval: 30_000,
  });

  const { data: healthData } = useQuery({
    queryKey: ['monitoring-health'],
    queryFn: async () => {
      const resp = await fetch('/api/v1/health/ready');
      return resp.json() as Promise<{ status: string; checks: Record<string, string> }>;
    },
    refetchInterval: 10_000,
  });

  const stats = [
    {
      label: 'Total Conversations',
      value: convData?.total ?? '—',
      icon: MessageSquare,
      color: 'text-blue-600 bg-blue-50 dark:text-blue-400 dark:bg-blue-900/20',
    },
    {
      label: 'Active Agents',
      value: agentData?.total ?? '—',
      icon: Bot,
      color: 'text-purple-600 bg-purple-50 dark:text-purple-400 dark:bg-purple-900/20',
    },
    {
      label: 'Platform Status',
      value: healthData?.status === 'ready' ? 'Healthy' : healthData?.status ?? '—',
      icon: Activity,
      color: healthData?.status === 'ready'
        ? 'text-green-600 bg-green-50 dark:text-green-400 dark:bg-green-900/20'
        : 'text-yellow-600 bg-yellow-50 dark:text-yellow-400 dark:bg-yellow-900/20',
    },
    {
      label: 'Database',
      value: healthData?.checks?.postgres === 'ok' ? 'Connected' : healthData?.checks?.postgres ?? '—',
      icon: Zap,
      color: 'text-emerald-600 bg-emerald-50 dark:text-emerald-400 dark:bg-emerald-900/20',
    },
  ];

  return (
    <div className="h-full overflow-y-auto">
      <div className="max-w-6xl mx-auto p-6">
        <div className="mb-6">
          <h1 className="text-2xl font-bold">Monitoring</h1>
          <p className="text-sm text-[var(--color-text-secondary)] mt-1">
            Platform health and usage metrics
          </p>
        </div>

        {/* Stats grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          {stats.map((stat) => (
            <div
              key={stat.label}
              className="border border-[var(--color-border)] rounded-xl p-5 bg-[var(--color-surface)]"
            >
              <div className="flex items-center gap-3 mb-3">
                <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${stat.color}`}>
                  <stat.icon size={20} />
                </div>
                <span className="text-sm text-[var(--color-text-secondary)]">{stat.label}</span>
              </div>
              <p className="text-2xl font-bold">{stat.value}</p>
            </div>
          ))}
        </div>

        {/* Service health */}
        <div className="border border-[var(--color-border)] rounded-xl p-5 bg-[var(--color-surface)] mb-6">
          <h2 className="text-lg font-semibold mb-4">Service Health</h2>
          <div className="space-y-3">
            {healthData?.checks ? (
              Object.entries(healthData.checks).map(([service, status]) => (
                <div key={service} className="flex items-center justify-between py-2 border-b border-[var(--color-border)] last:border-0">
                  <span className="font-medium capitalize">{service}</span>
                  <span className={`px-3 py-1 rounded-full text-xs font-medium ${
                    status === 'ok'
                      ? 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-300'
                      : 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-300'
                  }`}>
                    {status}
                  </span>
                </div>
              ))
            ) : (
              <div className="flex justify-center py-4">
                <Loader2 className="animate-spin text-[var(--color-text-secondary)]" size={20} />
              </div>
            )}
          </div>
        </div>

        {/* Recent conversations */}
        {convData?.items && convData.items.length > 0 && (
          <div className="border border-[var(--color-border)] rounded-xl p-5 bg-[var(--color-surface)]">
            <h2 className="text-lg font-semibold mb-4">Recent Conversations</h2>
            <div className="space-y-2">
              {convData.items.slice(0, 10).map((conv: any) => (
                <div key={conv.id} className="flex items-center justify-between py-2 border-b border-[var(--color-border)] last:border-0 text-sm">
                  <div>
                    <span className="font-medium">{conv.title || 'Untitled'}</span>
                    <span className="ml-2 text-xs text-[var(--color-text-secondary)]">{conv.message_count} messages</span>
                  </div>
                  <div className="flex items-center gap-3 text-xs text-[var(--color-text-secondary)]">
                    <span>Prompt: {conv.total_prompt_tokens.toLocaleString()}</span>
                    <span>Completion: {conv.total_completion_tokens.toLocaleString()}</span>
                    <span className="capitalize px-2 py-0.5 rounded bg-gray-100 dark:bg-gray-800">{conv.mode}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
