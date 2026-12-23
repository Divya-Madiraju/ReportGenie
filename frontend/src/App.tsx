import React, { Component, Suspense, lazy, useState } from 'react';
import {
  Activity,
  AlertOctagon,
  BarChart3,
  BellRing,
  BookOpen,
  Bot,
  Box,
  BrainCircuit,
  Building2,
  CalendarClock,
  Code2,
  Command,
  Compass,
  Cpu,
  Database,
  DollarSign,
  EyeOff,
  FileBarChart2,
  FileCheck2,
  FileSearch,
  FileStack,
  FunctionSquare,
  Gauge,
  GitBranch,
  GitCompareArrows,
  GitFork,
  GitMerge,
  Globe,
  HardDrive,
  HeartPulse,
  KeyRound,
  Layers,
  LayoutDashboard,
  ListChecks,
  Lock,
  LogOut,
  MessageSquare,
  MessageSquareText,
  Network,
  Radar,
  Radio,
  Scale,
  ShieldAlert,
  ShieldCheck,
  ShoppingBag,
  Sigma,
  Sparkles,
  Store,
  Table2,
  Terminal,
  Workflow,
  Wrench,
  Zap,
} from 'lucide-react';
import { useAuth } from './context/AuthContext';
import { LoginPage } from './pages/LoginPage';

class PageErrorBoundary extends Component<
  { resetKey: string; children: React.ReactNode },
  { hasError: boolean; message: string }
> {
  state = { hasError: false, message: '' };

  static getDerivedStateFromError(error: Error) {
    return { hasError: true, message: error?.message || 'Failed to load workspace.' };
  }

  componentDidUpdate(prevProps: { resetKey: string }) {
    if (prevProps.resetKey !== this.props.resetKey && this.state.hasError) {
      this.setState({ hasError: false, message: '' });
    }
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="panel p-6 text-xs space-y-2 border-rose-200 bg-rose-50 text-rose-900">
          <div className="font-semibold">Unable to load this workspace</div>
          <div>{this.state.message}</div>
          <button
            onClick={() => this.setState({ hasError: false, message: '' })}
            className="px-3 py-1 bg-rose-700 text-white rounded"
          >
            Retry
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

const lazyNamed = <T extends Record<string, any>>(
  loader: () => Promise<T>,
  exportName: keyof T,
) =>
  lazy(async () => {
    const mod = await loader();
    return { default: mod[exportName] as React.ComponentType<any> };
  });

const PAGES: Record<string, React.LazyExoticComponent<React.ComponentType<any>>> = {
  exec_cockpit: lazyNamed(() => import('./pages/ExecutiveCockpitPage'), 'ExecutiveCockpitPage'),
  forecast_studio: lazyNamed(() => import('./pages/ForecastingStudioPage'), 'ForecastingStudioPage'),
  experiments_v9: lazyNamed(() => import('./pages/ExperimentsPage'), 'ExperimentsPage'),
  decisions_v9: lazyNamed(() => import('./pages/DecisionsAndOpsPage'), 'DecisionsAndOpsPage'),
  command_center: lazyNamed(() => import('./pages/CommandCenterPage'), 'CommandCenterPage'),
  ai_ops: lazyNamed(() => import('./pages/AIOpsCenterPage'), 'AIOpsCenterPage'),
  dashboard: lazyNamed(() => import('./pages/DashboardHubPage'), 'DashboardHubPage'),
  copilot: lazyNamed(() => import('./pages/CopilotPage'), 'CopilotPage'),
  research: lazyNamed(() => import('./pages/ResearchStudioPage'), 'ResearchStudioPage'),
  knowledge: lazyNamed(() => import('./pages/KnowledgeHubPage'), 'KnowledgeHubPage'),
  multimodal: lazyNamed(() => import('./pages/MultimodalDocsPage'), 'MultimodalDocsPage'),
  prescriptive: lazyNamed(() => import('./pages/PrescriptiveAnalyticsPage'), 'PrescriptiveAnalyticsPage'),
  digital_twin: lazyNamed(() => import('./pages/DigitalTwinPage'), 'DigitalTwinPage'),
  ai_studio: lazyNamed(() => import('./pages/AIReportStudioPage'), 'AIReportStudioPage'),
  ai_agents: lazyNamed(() => import('./pages/AIAgentsPage'), 'AIAgentsPage'),
  nl_sql: lazyNamed(() => import('./pages/NLSQLPage'), 'NLSQLPage'),
  financial: lazyNamed(() => import('./pages/FinancialPage'), 'FinancialPage'),
  semantic: lazyNamed(() => import('./pages/SemanticMetricsPage'), 'SemanticMetricsPage'),
  adv_analytics: lazyNamed(() => import('./pages/AdvancedAnalyticsPage'), 'AdvancedAnalyticsPage'),
  sources: lazyNamed(() => import('./pages/DataSourcesPage'), 'DataSourcesPage'),
  marketplace: lazyNamed(() => import('./pages/MarketplacePage'), 'MarketplacePage'),
  data_marketplace: lazyNamed(() => import('./pages/DataMarketplacePage'), 'DataMarketplacePage'),
  lakehouse: lazyNamed(() => import('./pages/LakehousePage'), 'LakehousePage'),
  streaming: lazyNamed(() => import('./pages/StreamingPage'), 'StreamingPage'),
  joins: lazyNamed(() => import('./pages/VisualJoinPage'), 'VisualJoinPage'),
  etl: lazyNamed(() => import('./pages/IngestionEtlPage'), 'IngestionEtlPage'),
  pipelines: lazyNamed(() => import('./pages/PipelineDagPage'), 'PipelineDagPage'),
  warehouse: lazyNamed(() => import('./pages/WarehousePage'), 'WarehousePage'),
  catalog: lazyNamed(() => import('./pages/DataCatalogPage'), 'DataCatalogPage'),
  lineage: lazyNamed(() => import('./pages/LineageGraphPage'), 'LineageGraphPage'),
  graph: lazyNamed(() => import('./pages/GraphAnalyticsPage'), 'GraphAnalyticsPage'),
  datasets: lazyNamed(() => import('./pages/DatasetsQualityPage'), 'DatasetsQualityPage'),
  data_contracts: lazyNamed(() => import('./pages/DataContractsPage'), 'DataContractsPage'),
  dq_observatory: lazyNamed(() => import('./pages/DQObservatoryPage'), 'DQObservatoryPage'),
  process_mining: lazyNamed(() => import('./pages/ProcessMiningPage'), 'ProcessMiningPage'),
  remediation: lazyNamed(() => import('./pages/RemediationPage'), 'RemediationPage'),
  builder: lazyNamed(() => import('./pages/ReportBuilderPage'), 'ReportBuilderPage'),
  formulas: lazyNamed(() => import('./pages/FormulaEditorPage'), 'FormulaEditorPage'),
  library: lazyNamed(() => import('./pages/ReportLibraryPage'), 'ReportLibraryPage'),
  collab: lazyNamed(() => import('./pages/CollaborationPage'), 'CollaborationPage'),
  alerts_presence: lazyNamed(() => import('./pages/AlertsPresencePage'), 'AlertsPresencePage'),
  schedules: lazyNamed(() => import('./pages/SchedulingPage'), 'SchedulingPage'),
  ai: lazyNamed(() => import('./pages/AiAnalyticsPage'), 'AiAnalyticsPage'),
  industry: lazyNamed(() => import('./pages/IndustryPacksPage'), 'IndustryPacksPage'),
  tenants: lazyNamed(() => import('./pages/TenantAdminPage'), 'TenantAdminPage'),
  org_intel: lazyNamed(() => import('./pages/OrgIntelligencePage'), 'OrgIntelligencePage'),
  zerotrust: lazyNamed(() => import('./pages/ZeroTrustPage'), 'ZeroTrustPage'),
  privacy: lazyNamed(() => import('./pages/PrivacyCenterPage'), 'PrivacyCenterPage'),
  model_gov: lazyNamed(() => import('./pages/ModelGovernancePage'), 'ModelGovernancePage'),
  resilience: lazyNamed(() => import('./pages/ResiliencePage'), 'ResiliencePage'),
  developer: lazyNamed(() => import('./pages/DeveloperIntegrationsPage'), 'DeveloperIntegrationsPage'),
  ai_workflows: lazyNamed(() => import('./pages/AIWorkflowsPage'), 'AIWorkflowsPage'),
  iam: lazyNamed(() => import('./pages/IAMTokensPage'), 'IAMTokensPage'),
  incidents: lazyNamed(() => import('./pages/IncidentsPage'), 'IncidentsPage'),
  compliance: lazyNamed(() => import('./pages/ComplianceAuditPage'), 'ComplianceAuditPage'),
  governance: lazyNamed(() => import('./pages/GovernancePage'), 'GovernancePage'),
  security_policies: lazyNamed(() => import('./pages/SecurityPoliciesPage'), 'SecurityPoliciesPage'),
  jobs: lazyNamed(() => import('./pages/JobQueuePage'), 'JobQueuePage'),
  automation: lazyNamed(() => import('./pages/AutomationPage'), 'AutomationPage'),
  perf: lazyNamed(() => import('./pages/PerformanceLabPage'), 'PerformanceLabPage'),
  monitoring: lazyNamed(() => import('./pages/MonitoringPage'), 'MonitoringPage'),
};

const NAV = [
  { group: 'Analytics', items: [
    { id: 'exec_cockpit', label: 'Executive Cockpit', icon: Compass },
    { id: 'forecast_studio', label: 'Forecasting Studio', icon: BarChart3 },
    { id: 'experiments_v9', label: 'A/B Experiments', icon: Scale },
    { id: 'decisions_v9', label: 'Decisions & Opt.', icon: Sigma },
    { id: 'command_center', label: 'Command Center', icon: Command },
    { id: 'ai_ops', label: 'AI Operations Center', icon: Cpu },
    { id: 'dashboard', label: 'BI Dashboards', icon: LayoutDashboard },
    { id: 'copilot', label: 'AI Business Copilot', icon: MessageSquareText },
    { id: 'research', label: 'AI Research Studio', icon: Compass },
    { id: 'knowledge', label: 'Knowledge Hub (RAG)', icon: BookOpen },
    { id: 'multimodal', label: 'Multimodal Docs', icon: FileSearch },
    { id: 'prescriptive', label: 'Prescriptive Analytics', icon: Sigma },
    { id: 'digital_twin', label: 'Digital Twin Sim', icon: Box },
    { id: 'ai_studio', label: 'AI Report Studio', icon: Sparkles },
    { id: 'ai_agents', label: 'AI Agent Studio', icon: Bot },
    { id: 'nl_sql', label: 'NL-to-SQL Studio', icon: Terminal },
    { id: 'financial', label: 'Financial Intelligence', icon: DollarSign },
    { id: 'semantic', label: 'Semantic Metrics', icon: Layers },
    { id: 'adv_analytics', label: 'Advanced Analytics', icon: Sigma },
    { id: 'ai', label: 'AI & Forecasting', icon: BrainCircuit },
  ]},
  { group: 'Data Platform', items: [
    { id: 'sources', label: 'Data Sources', icon: Database },
    { id: 'marketplace', label: 'Marketplace', icon: Store },
    { id: 'data_marketplace', label: 'Data Marketplace', icon: ShoppingBag },
    { id: 'lakehouse', label: 'Data Lakehouse', icon: HardDrive },
    { id: 'streaming', label: 'Streaming Analytics', icon: Radio },
    { id: 'joins', label: 'Visual Joins', icon: GitCompareArrows },
    { id: 'etl', label: 'Ingestion & ETL', icon: GitBranch },
    { id: 'pipelines', label: 'DAG Orchestrator', icon: GitMerge },
    { id: 'warehouse', label: 'Data Warehouse', icon: HardDrive },
    { id: 'catalog', label: 'Data Catalog', icon: BookOpen },
    { id: 'lineage', label: 'Lineage & Impact', icon: GitFork },
    { id: 'graph', label: 'Graph Analytics', icon: Network },
    { id: 'datasets', label: 'Datasets & Quality', icon: Table2 },
    { id: 'data_contracts', label: 'Data Contracts', icon: FileCheck2 },
    { id: 'dq_observatory', label: 'DQ Observatory', icon: Radar },
    { id: 'process_mining', label: 'Process Mining', icon: GitBranch },
    { id: 'remediation', label: 'DQ Remediation', icon: Wrench },
  ]},
  { group: 'Reporting', items: [
    { id: 'builder', label: 'Report Builder', icon: FileBarChart2 },
    { id: 'formulas', label: 'Formula Editor', icon: FunctionSquare },
    { id: 'library', label: 'Reports & Templates', icon: FileStack },
    { id: 'collab', label: 'Collaboration', icon: MessageSquare },
    { id: 'alerts_presence', label: 'Alerts & Presence', icon: BellRing },
    { id: 'schedules', label: 'Schedules & Delivery', icon: CalendarClock },
    { id: 'industry', label: 'Industry Packs (17)', icon: Building2 },
  ]},
  { group: 'Enterprise', items: [
    { id: 'tenants', label: 'Tenants & Backups', icon: Layers },
    { id: 'org_intel', label: 'Org Intelligence', icon: Globe },
    { id: 'zerotrust', label: 'Zero-Trust Security', icon: ShieldAlert },
    { id: 'privacy', label: 'Privacy Center', icon: EyeOff },
    { id: 'model_gov', label: 'Model Governance', icon: Scale },
    { id: 'resilience', label: 'Resilience & DR', icon: HeartPulse },
    { id: 'developer', label: 'Developer APIs', icon: Code2 },
    { id: 'ai_workflows', label: 'AI Process Flows', icon: Workflow },
    { id: 'iam', label: 'IAM & API Tokens', icon: KeyRound },
    { id: 'incidents', label: 'Incidents', icon: AlertOctagon },
    { id: 'compliance', label: 'Audit & Compliance', icon: FileSearch },
    { id: 'governance', label: 'Governance & RBAC', icon: ShieldCheck },
    { id: 'security_policies', label: 'RLS & Masking', icon: Lock },
    { id: 'jobs', label: 'Job Queue & Workers', icon: ListChecks },
    { id: 'automation', label: 'Automation & Alerts', icon: Zap },
    { id: 'perf', label: 'Performance Lab', icon: Gauge },
    { id: 'monitoring', label: 'Monitoring & Health', icon: Activity },
  ]},
];

export const App: React.FC = () => {
  const { user, loading, logout } = useAuth();
  const [page, setPage] = useState('dashboard');
  const [navSearch, setNavSearch] = useState('');

  if (loading) {
    return <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">Loading ReportGenie workspace...</div>;
  }
  if (!user) {
    return <LoginPage />;
  }

  const ActivePage = PAGES[page] || PAGES.dashboard;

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

        <div className="px-2.5 pt-2.5 pb-1">
          <input
            type="search"
            value={navSearch}
            onChange={(e) => setNavSearch(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Escape') setNavSearch(''); }}
            placeholder="Filter 62 workspaces..."
            aria-label="Filter workspaces"
            className="w-full px-2.5 py-1.5 text-xs rounded bg-slate-800 border border-slate-700 text-slate-100 placeholder-slate-400 focus:outline-none focus:border-blue-500"
          />
        </div>

        <nav className="flex-1 overflow-y-auto py-2 px-2 space-y-4">
          {NAV.map((sec) => {
            const q = navSearch.trim().toLowerCase();
            const items = q ? sec.items.filter((it) => it.label.toLowerCase().includes(q) || sec.group.toLowerCase().includes(q)) : sec.items;
            if (!items.length) return null;
            return (
            <div key={sec.group}>
              <div className="px-2.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500 mb-1 flex items-center justify-between">
                <span>{sec.group}</span>
                <span className="text-[9px] text-slate-600">{items.length}</span>
              </div>
              <div className="space-y-0.5">
                {items.map((item) => {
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
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-800">
          <div className="text-xs font-medium text-white truncate">{user.full_name}</div>
          <div className="text-[10px] text-slate-400 capitalize">{user.role.replace(/_/g, ' ')}</div>
          <button onClick={logout} className="mt-2.5 w-full flex items-center justify-center gap-1.5 px-2 py-1.5 text-xs text-slate-300 bg-slate-800 hover:bg-slate-700 rounded">
            <LogOut className="w-3.5 h-3.5" /> Sign Out
          </button>
        </div>
      </aside>

      <main className="flex-1 min-w-0 p-6 overflow-x-hidden">
        <PageErrorBoundary resetKey={page}>
          <Suspense fallback={<div className="py-12 text-center text-xs text-slate-500">Loading workspace...</div>}>
            <ActivePage />
          </Suspense>
        </PageErrorBoundary>
      </main>
    </div>
  );
};
export default App;
