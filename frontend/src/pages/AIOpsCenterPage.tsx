import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { MetricCard, PageHeader } from '../components/UI';

export const AIOpsCenterPage: React.FC = () => {
  const { data } = useQuery<any>({
    queryKey: ['ai-ops-overview'],
    queryFn: () => apiRequest('/ai-ops/overview'),
    refetchInterval: 15000,
  });

  return (
    <div className="space-y-5">
      <PageHeader
        title="AI Operations Center"
        subtitle={`Unified role-aware monitoring for AI research agents, Knowledge Hub RAG, models, simulations, automation, and Zero-Trust security.${data ? ` View: ${data.role_view}` : ''}`}
      />
      {data && (
        <div className="space-y-5">
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">AI Agents & Knowledge Hub</h2>
            <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
              <MetricCard label="Research Runs" value={data.agents.research_runs_total} />
              <MetricCard label="Pending Gate" value={data.agents.research_awaiting_approval} />
              <MetricCard label="Completed" value={data.agents.research_completed} />
              <MetricCard label="v5 Agent Runs" value={data.agents.v5_agent_runs} />
              <MetricCard label="KB Docs" value={data.knowledge_and_rag.indexed_documents} />
              <MetricCard label="KB Entities" value={data.knowledge_and_rag.extracted_entities} />
            </div>
          </div>
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">Models, Simulations & Automation</h2>
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
              <MetricCard label="Models" value={data.models_and_simulation.registered_models} />
              <MetricCard label="Prod Models" value={data.models_and_simulation.production_models} />
              <MetricCard label="Drift Alerts" value={data.models_and_simulation.drift_alerts} />
              <MetricCard label="Simulations" value={data.models_and_simulation.simulation_runs} />
              <MetricCard label="Workflow Execs" value={data.automation.total_workflow_executions} />
            </div>
          </div>
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">Zero-Trust Security & Host Health</h2>
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
              <MetricCard label="Policy Evals" value={data.security_and_health.policy_evaluations} />
              <MetricCard label="Denied/Challenged" value={data.security_and_health.denied_or_challenged} />
              <MetricCard label="Open Incidents" value={data.security_and_health.open_incidents} />
              <MetricCard label="API p95" value={`${data.security_and_health.api_p95_ms} ms`} />
              <MetricCard label="Memory" value={`${data.security_and_health.memory_pct}%`} />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
