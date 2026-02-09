import { NavLink, Outlet, useLocation } from 'react-router-dom';
import {
  LayoutDashboard,
  Activity,
  ShieldCheck,
  GitBranch,
} from 'lucide-react';
import { useScenario } from '../context/ScenarioContext';
import ScenarioSelector from './ScenarioSelector';
import DecisionBadge from './DecisionBadge';

const NAV_ITEMS = [
  { to: '/', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/signals', icon: Activity, label: 'Signals' },
  { to: '/decision', icon: ShieldCheck, label: 'Decision Detail' },
  { to: '/correlations', icon: GitBranch, label: 'Correlations' },
];

const PAGE_TITLES = {
  '/': 'Dashboard',
  '/signals': 'Signal Panel',
  '/decision': 'Decision Detail',
  '/correlations': 'Correlations',
};

export default function Layout() {
  const location = useLocation();
  const { selectedScenario, analysisResult, apiStatus } = useScenario();

  const pageTitle = PAGE_TITLES[location.pathname] || 'Dashboard';

  return (
    <div className="flex h-screen">
      {/* Left Sidebar */}
      <aside className="w-64 bg-slate-900 border-r border-slate-800 flex flex-col shrink-0">
        {/* Logo */}
        <div className="px-5 py-5 border-b border-slate-800">
          <h1 className="text-orange-500 font-bold text-xl tracking-tight">
            AINGurus
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Rollout Decision Layer
          </p>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors duration-150 ${
                  isActive
                    ? 'bg-slate-800 text-orange-400 border-l-2 border-orange-500 -ml-px'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'
                }`
              }
            >
              <item.icon size={18} />
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        {/* Bottom: Scenario Selector + API Status */}
        <div className="px-3 pb-4 space-y-4">
          <ScenarioSelector />

          {/* API status indicators */}
          <div className="px-1 space-y-1">
            <div className="flex items-center gap-2 text-xs">
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  apiStatus?.gemini_available
                    ? 'bg-emerald-500'
                    : 'bg-slate-600'
                }`}
              />
              <span className="text-slate-500">Gemini</span>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  apiStatus?.teams_available
                    ? 'bg-emerald-500'
                    : 'bg-slate-600'
                }`}
              />
              <span className="text-slate-500">Teams</span>
            </div>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-auto p-6">
        {/* Top bar */}
        <header className="mb-6 flex justify-between items-center">
          <div>
            <h1 className="text-2xl font-bold text-slate-100">{pageTitle}</h1>
            <p className="text-slate-400 text-sm mt-0.5">
              Active scenario:{' '}
              <span className="text-slate-300 font-medium">
                {selectedScenario?.replace('_', ' ')}
              </span>
            </p>
          </div>
          {analysisResult && (
            <div className="flex items-center gap-3">
              <span className="text-sm text-slate-400">
                Score:{' '}
                <span className="text-slate-100 font-bold">
                  {analysisResult.score}
                </span>
              </span>
              <DecisionBadge
                decision={analysisResult.decision}
                size="sm"
              />
            </div>
          )}
        </header>

        {/* Page content */}
        <Outlet />
      </main>
    </div>
  );
}
