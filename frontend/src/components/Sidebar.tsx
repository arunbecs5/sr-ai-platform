import { NavLink } from 'react-router-dom';
import { MessageSquare, Bot, Workflow, BookOpen, Wrench, Activity, Settings, Sun, Moon } from 'lucide-react';
import { useThemeStore } from '@/stores/theme-store';

const navItems = [
  { path: '/playground', label: 'Playground', icon: MessageSquare },
  { path: '/agents', label: 'Agents', icon: Bot },
  { path: '/workflows', label: 'Workflows', icon: Workflow },
  { path: '/knowledge', label: 'Knowledge', icon: BookOpen },
  { path: '/tools', label: 'Tools', icon: Wrench },
  { path: '/monitoring', label: 'Monitoring', icon: Activity },
];

export default function Sidebar() {
  const { theme, setTheme } = useThemeStore();

  return (
    <aside className="w-60 border-r border-[var(--color-border)] bg-[var(--color-surface)] flex flex-col">
      {/* Logo */}
      <div className="p-4 border-b border-[var(--color-border)]">
        <h1 className="text-lg font-bold text-primary-600 dark:text-primary-400">
          AI Platform
        </h1>
        <p className="text-xs text-[var(--color-text-secondary)]">Conversational Intelligence</p>
      </div>

      {/* Navigation */}
      <nav className="flex-1 p-2 space-y-1">
        {navItems.map(({ path, label, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-primary-50 text-primary-700 dark:bg-primary-900/30 dark:text-primary-300'
                  : 'text-[var(--color-text-secondary)] hover:bg-gray-100 dark:hover:bg-gray-800'
              }`
            }
          >
            <Icon size={18} />
            {label}
          </NavLink>
        ))}
      </nav>

      {/* Footer */}
      <div className="p-3 border-t border-[var(--color-border)] flex items-center justify-between">
        <button
          onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
          className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 text-[var(--color-text-secondary)]"
          title="Toggle theme"
        >
          {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
        </button>
        <button className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 text-[var(--color-text-secondary)]">
          <Settings size={18} />
        </button>
      </div>
    </aside>
  );
}
