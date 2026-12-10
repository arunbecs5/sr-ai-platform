import { Routes, Route } from 'react-router-dom';
import { useThemeStore } from '@/stores/theme-store';
import AppLayout from '@/layouts/AppLayout';
import PlaygroundPage from '@/features/playground/PlaygroundPage';
import AgentsPage from '@/features/agents/AgentsPage';
import KnowledgePage from '@/features/knowledge/KnowledgePage';
import WorkflowsPage from '@/features/workflows/WorkflowsPage';
import ToolsPage from '@/features/tools/ToolsPage';
import MonitoringPage from '@/features/monitoring/MonitoringPage';

export default function App() {
  const { theme } = useThemeStore();

  return (
    <div className={theme === 'dark' ? 'dark' : ''}>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<PlaygroundPage />} />
          <Route path="/playground" element={<PlaygroundPage />} />
          <Route path="/agents" element={<AgentsPage />} />
          <Route path="/knowledge" element={<KnowledgePage />} />
          <Route path="/workflows" element={<WorkflowsPage />} />
          <Route path="/tools" element={<ToolsPage />} />
          <Route path="/monitoring" element={<MonitoringPage />} />
        </Route>
      </Routes>
    </div>
  );
}
