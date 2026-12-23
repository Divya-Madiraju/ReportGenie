import React, { useState } from 'react';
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
import { AIAgentsPage } from './pages/AIAgentsPage';
import { AIOpsCenterPage } from './pages/AIOpsCenterPage';
import { AIReportStudioPage } from './pages/AIReportStudioPage';
import { AIWorkflowsPage } from './pages/AIWorkflowsPage';
import { AdvancedAnalyticsPage } from './pages/AdvancedAnalyticsPage';
import { AiAnalyticsPage } from './pages/AiAnalyticsPage';
import { AlertsPresencePage } from './pages/AlertsPresencePage';
import { AutomationPage } from './pages/AutomationPage';
import { CollaborationPage } from './pages/CollaborationPage';
import { CommandCenterPage } from './pages/CommandCenterPage';
import { ComplianceAuditPage } from './pages/ComplianceAuditPage';
import { CopilotPage } from './pages/CopilotPage';
import { DQObservatoryPage } from './pages/DQObservatoryPage';
import { DashboardHubPage } from './pages/DashboardHubPage';
import { DataCatalogPage } from './pages/DataCatalogPage';
import { DataContractsPage } from './pages/DataContractsPage';
import { DataMarketplacePage } from './pages/DataMarketplacePage';
import { DataSourcesPage } from './pages/DataSourcesPage';
import { DatasetsQualityPage } from './pages/DatasetsQualityPage';
import { DeveloperIntegrationsPage } from './pages/DeveloperIntegrationsPage';
import { DigitalTwinPage } from './pages/DigitalTwinPage';
import { FinancialPage } from './pages/FinancialPage';
import { FormulaEditorPage } from './pages/FormulaEditorPage';
import { GovernancePage } from './pages/GovernancePage';
import { GraphAnalyticsPage } from './pages/GraphAnalyticsPage';
import { IAMTokensPage } from './pages/IAMTokensPage';
import { IncidentsPage } from './pages/IncidentsPage';
import { IndustryPacksPage } from './pages/IndustryPacksPage';
import { IngestionEtlPage } from './pages/IngestionEtlPage';
import { JobQueuePage } from './pages/JobQueuePage';
import { KnowledgeHubPage } from './pages/KnowledgeHubPage';
import { LakehousePage } from './pages/LakehousePage';
import { LineageGraphPage } from './pages/LineageGraphPage';
import { LoginPage } from './pages/LoginPage';
import { MarketplacePage } from './pages/MarketplacePage';
import { ModelGovernancePage } from './pages/ModelGovernancePage';
import { MonitoringPage } from './pages/MonitoringPage';
import { MultimodalDocsPage } from './pages/MultimodalDocsPage';
import { NLSQLPage } from './pages/NLSQLPage';
import { OrgIntelligencePage } from './pages/OrgIntelligencePage';
import { PerformanceLabPage } from './pages/PerformanceLabPage';
import { PipelineDagPage } from './pages/PipelineDagPage';
import { PrescriptiveAnalyticsPage } from './pages/PrescriptiveAnalyticsPage';
import { PrivacyCenterPage } from './pages/PrivacyCenterPage';
import { ProcessMiningPage } from './pages/ProcessMiningPage';
import { RemediationPage } from './pages/RemediationPage';
import { ReportBuilderPage } from './pages/ReportBuilderPage';
import { ReportLibraryPage } from './pages/ReportLibraryPage';
import { ResearchStudioPage } from './pages/ResearchStudioPage';
import { ResiliencePage } from './pages/ResiliencePage';
import { SchedulingPage } from './pages/SchedulingPage';
import { SecurityPoliciesPage } from './pages/SecurityPoliciesPage';
import { SemanticMetricsPage } from './pages/SemanticMetricsPage';
import { StreamingPage } from './pages/StreamingPage';
import { TenantAdminPage } from './pages/TenantAdminPage';
import { VisualJoinPage } from './pages/VisualJoinPage';
import { WarehousePage } from './pages/WarehousePage';
import { ZeroTrustPage } from './pages/ZeroTrustPage';

const NAV = [
  { group: 'Analytics', items: [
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

  if (loading) {
    return <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">Loading ReportGenie workspace...</div>;
  }
  if (!user) {
    return <LoginPage />;
  }

  const renderPage = () => {
    switch (page) {
      case 'command_center': return <CommandCenterPage />;
      case 'ai_ops': return <AIOpsCenterPage />;
      case 'research': return <ResearchStudioPage />;
      case 'knowledge': return <KnowledgeHubPage />;
      case 'multimodal': return <MultimodalDocsPage />;
      case 'prescriptive': return <PrescriptiveAnalyticsPage />;
      case 'digital_twin': return <DigitalTwinPage />;
      case 'data_marketplace': return <DataMarketplacePage />;
      case 'org_intel': return <OrgIntelligencePage />;
      case 'zerotrust': return <ZeroTrustPage />;
      case 'ai_workflows': return <AIWorkflowsPage />;
      case 'dashboard': return <DashboardHubPage />;
      case 'copilot': return <CopilotPage />;
      case 'ai_studio': return <AIReportStudioPage />;
      case 'ai_agents': return <AIAgentsPage />;
      case 'nl_sql': return <NLSQLPage />;
      case 'financial': return <FinancialPage />;
      case 'semantic': return <SemanticMetricsPage />;
      case 'adv_analytics': return <AdvancedAnalyticsPage />;
      case 'sources': return <DataSourcesPage />;
      case 'marketplace': return <MarketplacePage />;
      case 'lakehouse': return <LakehousePage />;
      case 'streaming': return <StreamingPage />;
      case 'joins': return <VisualJoinPage />;
      case 'etl': return <IngestionEtlPage />;
      case 'pipelines': return <PipelineDagPage />;
      case 'warehouse': return <WarehousePage />;
      case 'catalog': return <DataCatalogPage />;
      case 'lineage': return <LineageGraphPage />;
      case 'graph': return <GraphAnalyticsPage />;
      case 'datasets': return <DatasetsQualityPage />;
      case 'data_contracts': return <DataContractsPage />;
      case 'dq_observatory': return <DQObservatoryPage />;
      case 'process_mining': return <ProcessMiningPage />;
      case 'privacy': return <PrivacyCenterPage />;
      case 'model_gov': return <ModelGovernancePage />;
      case 'resilience': return <ResiliencePage />;
      case 'developer': return <DeveloperIntegrationsPage />;
      case 'remediation': return <RemediationPage />;
      case 'builder': return <ReportBuilderPage />;
      case 'formulas': return <FormulaEditorPage />;
      case 'library': return <ReportLibraryPage />;
      case 'collab': return <CollaborationPage />;
      case 'alerts_presence': return <AlertsPresencePage />;
      case 'schedules': return <SchedulingPage />;
      case 'ai': return <AiAnalyticsPage />;
      case 'industry': return <IndustryPacksPage />;
      case 'tenants': return <TenantAdminPage />;
      case 'iam': return <IAMTokensPage />;
      case 'incidents': return <IncidentsPage />;
      case 'compliance': return <ComplianceAuditPage />;
      case 'governance': return <GovernancePage />;
      case 'security_policies': return <SecurityPoliciesPage />;
      case 'jobs': return <JobQueuePage />;
      case 'automation': return <AutomationPage />;
      case 'perf': return <PerformanceLabPage />;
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
