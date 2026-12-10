import { Workflow, GitBranch, CheckCircle } from 'lucide-react';

export default function WorkflowsPage() {
  return (
    <div className="h-full overflow-y-auto">
      <div className="max-w-6xl mx-auto p-6">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-bold">Workflows</h1>
            <p className="text-sm text-[var(--color-text-secondary)] mt-1">
              Build and manage AI workflow automations
            </p>
          </div>
        </div>

        {/* Phase 7 placeholder */}
        <div className="border-2 border-dashed border-[var(--color-border)] rounded-xl p-12 text-center">
          <div className="w-16 h-16 rounded-full bg-primary-50 dark:bg-primary-900/20 flex items-center justify-center mx-auto mb-4">
            <Workflow size={32} className="text-primary-500" />
          </div>
          <h2 className="text-lg font-semibold mb-2">Workflow Engine — Phase 7</h2>
          <p className="text-sm text-[var(--color-text-secondary)] max-w-md mx-auto mb-6">
            Design multi-step workflows with conditional branching, approvals,
            tool execution, and LLM calls using a visual drag-and-drop builder.
          </p>
          <div className="flex justify-center gap-6 text-sm text-[var(--color-text-secondary)]">
            <div className="flex items-center gap-2">
              <GitBranch size={16} />
              <span>Conditional branching</span>
            </div>
            <div className="flex items-center gap-2">
              <CheckCircle size={16} />
              <span>Human approval steps</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
