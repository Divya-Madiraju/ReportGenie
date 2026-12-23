import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { MetricCard, PageHeader } from '../components/UI';

export const CommandCenterPage: React.FC = () => {
  const { data } = useQuery<any>({ queryKey: ['cmd-center'], queryFn: () => apiRequest('/command-center/overview'), refetchInterval: 15000 });

  return (
    <div>
      <PageHeader title="Enterprise Command Center" subtitle={`Unified role-aware operational snapshot across Data Platform, AI/ML Intelligence, Governance, and System Health.${data ? ` View: ${data.role_view}` : ''}`} />
      {data && (
        <div className="space-y-5">
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">Data Platform</h2>
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
              <MetricCard label="Datasets" value={data.data_platform.datasets} />
              <MetricCard label="Avg Quality" value={`${data.data_platform.avg_quality_score}%`} />
              <MetricCard label="Lakehouse Tables" value={data.data_platform.lakehouse_tables} />
              <MetricCard label="Stream Channels" value={data.data_platform.stream_channels} />
              <MetricCard label="Pipeline Runs" value={data.data_platform.pipeline_runs} />
            </div>
          </div>
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">AI & Reporting Intelligence</h2>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <MetricCard label="Reports" value={data.intelligence.reports} />
              <MetricCard label="AI Agent Runs" value={data.intelligence.ai_agent_runs} />
              <MetricCard label="Registered Models" value={data.intelligence.registered_models} />
              <MetricCard label="Documents" value={data.intelligence.ingested_documents} />
            </div>
          </div>
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">Governance, Incidents & Health</h2>
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
              <MetricCard label="Open Incidents" value={data.governance_and_ops.open_incidents} />
              <MetricCard label="Critical" value={data.governance_and_ops.critical_incidents} />
              <MetricCard label="Anomaly Alerts" value={data.governance_and_ops.anomaly_alerts} />
              <MetricCard label="API p95" value={`${data.governance_and_ops.api_p95_ms} ms`} />
              <MetricCard label="Memory" value={`${data.governance_and_ops.memory_pct}%`} />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
