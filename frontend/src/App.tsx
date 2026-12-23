import React, { useState } from 'react';
import {
  Activity,
  BarChart3,
  BookOpen,
  BrainCircuit,
  Building2,
  CalendarClock,
  Database,
  FileBarChart2,
  FileStack,
  GitBranch,
  GitMerge,
  HardDrive,
  LayoutDashboard,
  Lock,
  LogOut,
  MessageSquare,
  ShieldCheck,
  Sigma,
  Store,
  Table2,
  Zap,
} from 'lucide-react';
import { useAuth } from './context/AuthContext';
import { AdvancedAnalyticsPage } from './pages/AdvancedAnalyticsPage';
import { AiAnalyticsPage } from './pages/AiAnalyticsPage';
import { AutomationPage } from './pages/AutomationPage';
import { CollaborationPage } from './pages/CollaborationPage';
import { DashboardHubPage } from './pages/DashboardHubPage';
import { DataCatalogPage } from './pages/DataCatalogPage';
import { DataSourcesPage } from './pages/DataSourcesPage';
import { DatasetsQualityPage } from './pages/DatasetsQualityPage';
import { GovernancePage } from './pages/GovernancePage';
import { IndustryPacksPage } from './pages/IndustryPacksPage';
import { IngestionEtlPage } from './pages/IngestionEtlPage';
import { LoginPage } from './pages/LoginPage';
import { MarketplacePage } from './pages/MarketplacePage';
import { MonitoringPage } from './pages/MonitoringPage';
import { PipelineDagPage } from './pages/PipelineDagPage';
import { ReportBuilderPage } from './pages/ReportBuilderPage';
import { ReportLibraryPage } from './pages/ReportLibraryPage';
import { SchedulingPage } from './pages/SchedulingPage';
import { SecurityPoliciesPage } from './pages/SecurityPoliciesPage';
import { WarehousePage } from './pages/WarehousePage';

const NAV = [
  { group: 'Analytics', items: [
    { id: 'dashboard', label: 'BI Dashboards', icon: LayoutDashboard },
    { id: 'adv_analytics', label: 'Advanced Analytics', icon: Sigma },
    { id: 'ai', label: 'AI & Forecasting', icon: BrainCircuit },
  ]},
  { group: 'Data Platform', items: [
    { id: 'sources', label: 'Data Sources', icon: Database },
    { id: 'marketplace', label: 'Marketplace', icon: Store },
    { id: 'etl', label: 'Ingestion & ETL', icon: GitBranch },
    { id: 'pipelines', label: 'DAG Orchestrator', icon: GitMerge },
    { id: 'warehouse', label: 'Data Warehouse', icon: HardDrive },
    { id: 'catalog', label: 'Data Catalog', icon: BookOpen },
    { id: 'datasets', label: 'Datasets & Quality', icon: Table2 },
  ]},
  { group: 'Reporting', items: [
    { id: 'builder', label: 'Report Builder', icon: FileBarChart2 },
    { id: 'library', label: 'Reports & Templates', icon: FileStack },
    { id: 'collab', label: 'Collaboration', icon: MessageSquare },
    { id: 'schedules', label: 'Schedules & Delivery', icon: CalendarClock },
    { id: 'industry', label: 'Industry Packs (17)', icon: Building2 },
  ]},
  { group: 'Enterprise', items: [
    { id: 'governance', label: 'Governance & RBAC', icon: ShieldCheck },
    { id: 'security_policies', label: 'RLS & Masking', icon: Lock },
    { id: 'automation', label: 'Automation & Alerts', icon: Zap },
    { id: 'monitoring', label: 'Monitoring & Health', icon: Activity },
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
      case 'adv_analytics': return <AdvancedAnalyticsPage />;
      case 'sources': return <DataSourcesPage />;
      case 'marketplace': return <MarketplacePage />;
      case 'etl': return <IngestionEtlPage />;
      case 'pipelines': return <PipelineDagPage />;
      case 'warehouse': return <WarehousePage />;
      case 'catalog': return <DataCatalogPage />;
      case 'datasets': return <DatasetsQualityPage />;
      case 'builder': return <ReportBuilderPage />;
      case 'library': return <ReportLibraryPage />;
      case 'collab': return <CollaborationPage />;
      case 'schedules': return <SchedulingPage />;
      case 'ai': return <AiAnalyticsPage />;
      case 'industry': return <IndustryPacksPage />;
      case 'governance': return <GovernancePage />;
      case 'security_policies': return <SecurityPoliciesPage />;
      case 'automation': return <AutomationPage />;
      case 'monitoring': return <MonitoringPage />;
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
