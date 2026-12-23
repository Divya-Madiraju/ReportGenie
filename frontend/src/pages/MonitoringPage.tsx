import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Activity, RefreshCw } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader } from '../components/UI';

export const MonitoringPage: React.FC = () => {
  const { data, refetch, isFetching } = useQuery<any>({
    queryKey: ['monitoring'],
    queryFn: () => apiRequest('/monitoring/overview'),
    refetchInterval: 10000,
  });

  return (
    <div>
      <PageHeader
        title="Platform Monitoring & Telemetry"
        subtitle="Real-time API latency percentiles, error rates, memory/CPU utilization, and background job execution health."
        actions={
          <button onClick={() => refetch()} className="btn-secondary">
            <RefreshCw className={`w-3.5 h-3.5 ${isFetching ? 'animate-spin' : ''}`} /> Refresh
          </button>
        }
      />

      {data && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3 mb-5">
            <MetricCard label="Total Requests" value={data.api.total_requests} hint={`Uptime ${data.api.uptime_seconds}s`} />
            <MetricCard label="Error Rate" value={`${data.api.error_rate_pct}%`} />
            <MetricCard label="Latency p50" value={`${data.api.latency_ms.p50} ms`} />
            <MetricCard label="Latency p95" value={`${data.api.latency_ms.p95} ms`} />
            <MetricCard label="Process RSS" value={`${data.system.memory_rss_mb} MB`} hint={`Sys ${data.system.system_memory_pct}%`} />
            <MetricCard label="CPU Usage" value={`${data.system.cpu_percent}%`} hint={`Python ${data.system.python_version}`} />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="panel p-4">
              <h3 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-1.5"><Activity className="w-4 h-4 text-blue-700" /> Top API Endpoints</h3>
              <DataTable columns={['endpoint', 'hits']} rows={data.api.top_endpoints || []} />
            </div>
            <div className="panel p-4">
              <h3 className="text-sm font-semibold text-slate-800 mb-3">Job & Pipeline Health</h3>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                  <div className="text-slate-500">Report Runs (avg)</div>
                  <div className="text-lg font-semibold text-slate-900 mt-1">{data.jobs.recent_report_executions} ({data.jobs.avg_report_duration_ms}ms)</div>
                </div>
                <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                  <div className="text-slate-500">DAG Pipeline Runs</div>
                  <div className="text-lg font-semibold text-slate-900 mt-1">{data.jobs.recent_pipeline_runs} ({data.jobs.pipeline_failures} failed)</div>
                </div>
                <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                  <div className="text-slate-500">Ingestion Runs</div>
                  <div className="text-lg font-semibold text-slate-900 mt-1">{data.jobs.recent_ingestion_runs} ({data.jobs.ingestion_failures} failed)</div>
                </div>
                <div className="p-3 bg-slate-50 border border-slate-200 rounded">
                  <div className="text-slate-500">Recent 5xx Errors</div>
                  <div className="text-lg font-semibold text-slate-900 mt-1">{data.api.recent_errors?.length || 0}</div>
                </div>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
