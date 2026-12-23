import React, { useState } from 'react';
import {
  BarChart3,
  BrainCircuit,
  Building2,
  CalendarClock,
  Database,
  FileBarChart2,
  FileStack,
  GitBranch,
  LayoutDashboard,
  LogOut,
  ShieldCheck,
  Table2,
  Zap,
} from 'lucide-react';
import { useAuth } from './context/AuthContext';
import { AiAnalyticsPage } from './pages/AiAnalyticsPage';
import { AutomationPage } from './pages/AutomationPage';
import { DashboardHubPage } from './pages/DashboardHubPage';
import { DataSourcesPage } from './pages/DataSourcesPage';
import { DatasetsQualityPage } from './pages/DatasetsQualityPage';
import { GovernancePage } from './pages/GovernancePage';
import { IndustryPacksPage } from './pages/IndustryPacksPage';
import { IngestionEtlPage } from './pages/IngestionEtlPage';
import { LoginPage } from './pages/LoginPage';
import { ReportBuilderPage } from './pages/ReportBuilderPage';
import { ReportLibraryPage } from './pages/ReportLibraryPage';
import { SchedulingPage } from './pages/SchedulingPage';

const NAV = [
  { group: 'Analytics', items: [
    { id: 'dashboard', label: 'BI Dashboards', icon: LayoutDashboard },
    { id: 'ai', label: 'AI & Forecasting', icon: BrainCircuit },
  ]},
  { group: 'Data Platform', items: [
    { id: 'sources', label: 'Data Sources', icon: Database },
    { id: 'etl', label: 'Ingestion & ETL', icon: GitBranch },
    { id: 'datasets', label: 'Datasets & Quality', icon: Table2 },
  ]},
  { group: 'Reporting', items: [
    { id: 'builder', label: 'Report Builder', icon: FileBarChart2 },
    { id: 'library', label: 'Reports & Templates', icon: FileStack },
    { id: 'schedules', label: 'Schedules & Delivery', icon: CalendarClock },
    { id: 'industry', label: 'Industry Packs', icon: Building2 },
  ]},
  { group: 'Enterprise', items: [
    { id: 'governance', label: 'Governance & RBAC', icon: ShieldCheck },
    { id: 'automation', label: 'Automation & Alerts', icon: Zap },
  ]},
];

export const App: React.FC = () => {
  const { user, loading, logout } = useAuth();
  const [page, setPage] = useState('dashboard');

  if (loading) {
    return <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">Loading ReportGenie workspace...</div>;
  }
  if (!user) {
    return <LoginPage />;
  }

  const renderPage = () => {
    switch (page) {
      case 'dashboard': return <DashboardHubPage />;
      case 'sources': return <DataSourcesPage />;
      case 'etl': return <IngestionEtlPage />;
      case 'datasets': return <DatasetsQualityPage />;
      case 'builder': return <ReportBuilderPage />;
      case 'library': return <ReportLibraryPage />;
      case 'schedules': return <SchedulingPage />;
      case 'ai': return <AiAnalyticsPage />;
      case 'industry': return <IndustryPacksPage />;
      case 'governance': return <GovernancePage />;
      case 'automation': return <AutomationPage />;
      default: return <DashboardHubPage />;
    }
  };

  return (
    <div className="min-h-screen flex bg-slate-50">
      <aside className="w-60 bg-slate-900 text-slate-300 flex flex-col shrink-0 sticky top-0 h-screen">
        <div className="px-4 h-14 flex items-center gap-2.5 border-b border-slate-800">
          <div className="w-7 h-7 rounded bg-blue-600 flex items-center justify-center text-white">
            <BarChart3 className="w-4 h-4" />
          </div>
          <div>
            <div className="text-sm font-semibold text-white leading-tight">ReportGenie</div>
            <div className="text-[10px] text-slate-400">Enterprise BI Suite</div>
          </div>
        </div>

        <nav className="flex-1 overflow-y-auto py-3 px-2 space-y-4">
          {NAV.map((sec) => (
            <div key={sec.group}>
              <div className="px-2.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500 mb-1">
                {sec.group}
              </div>
              <div className="space-y-0.5">
                {sec.items.map((item) => {
                  const Icon = item.icon;
                  const active = page === item.id;
                  return (
                    <button
                      key={item.id}
                      onClick={() => setPage(item.id)}
                      className={`w-full flex items-center gap-2.5 px-2.5 py-1.5 text-xs rounded-md transition-colors ${
                        active ? 'bg-blue-700 text-white font-medium' : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                      }`}
                    >
                      <Icon className="w-4 h-4 shrink-0" />
                      {item.label}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="p-3 border-t border-slate-800">
          <div className="text-xs font-medium text-white truncate">{user.full_name}</div>
          <div className="text-[10px] text-slate-400 capitalize">{user.role.replace(/_/g, ' ')}</div>
          <button onClick={logout} className="mt-2.5 w-full flex items-center justify-center gap-1.5 px-2 py-1.5 text-xs text-slate-300 bg-slate-800 hover:bg-slate-700 rounded">
            <LogOut className="w-3.5 h-3.5" /> Sign Out
          </button>
        </div>
      </aside>

      <main className="flex-1 min-w-0 p-6 overflow-x-hidden">{renderPage()}</main>
    </div>
  );
};
export default App;
