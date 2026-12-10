import { Wrench, Plug, Shield } from 'lucide-react';

export default function ToolsPage() {
  return (
    <div className="h-full overflow-y-auto">
      <div className="max-w-6xl mx-auto p-6">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-bold">Tools & MCP</h1>
            <p className="text-sm text-[var(--color-text-secondary)] mt-1">
              Manage tool integrations and MCP server connections
            </p>
          </div>
        </div>

        {/* Phase 6 placeholder */}
        <div className="border-2 border-dashed border-[var(--color-border)] rounded-xl p-12 text-center">
          <div className="w-16 h-16 rounded-full bg-primary-50 dark:bg-primary-900/20 flex items-center justify-center mx-auto mb-4">
            <Wrench size={32} className="text-primary-500" />
          </div>
          <h2 className="text-lg font-semibold mb-2">Tools & MCP Integration — Phase 6</h2>
          <p className="text-sm text-[var(--color-text-secondary)] max-w-md mx-auto mb-6">
            Register tools, connect MCP servers, manage schemas and permissions,
            and enable agents to execute external actions with authorization controls.
          </p>
          <div className="flex justify-center gap-6 text-sm text-[var(--color-text-secondary)]">
            <div className="flex items-center gap-2">
              <Plug size={16} />
              <span>MCP server connections</span>
            </div>
            <div className="flex items-center gap-2">
              <Shield size={16} />
              <span>Tool authorization & audit</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
