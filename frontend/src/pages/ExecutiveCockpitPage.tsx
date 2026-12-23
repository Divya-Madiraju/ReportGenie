import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader } from '../components/UI';

export const ExecutiveCockpitPage: React.FC = () => {
  const { data, isLoading, isError } = useQuery<any>({
    queryKey: ['v9-cockpit'],
    queryFn: () => apiRequest('/cockpit/overview'),
  });

  if (isLoading) return <div className="text-xs text-slate-500 py-8">Loading executive cockpit...</div>;
  if (isError || !data) return <div className="text-xs text-rose-700 py-8">Unable to load executive cockpit.</div>;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Executive Decision Cockpit"
        subtitle="Unified decision intelligence overview across KPI targets, forecasts, A/B experiments, optimization, and intelligent alerts."
      />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <MetricCard label="Governed KPI Targets" value={data.kpis.governed_targets} />
        <MetricCard label="Forecasts (Best RMSE)" value={data.kpis.best_rmse ?? '—'} />
        <MetricCard label="Significant A/B Tests" value={`${data.kpis.significant_experiments}/${data.kpis.experiments_total}`} />
        <MetricCard label="Open Alerts" value={data.kpis.open_alerts} />
      </div>

      <div className="panel p-4 text-xs space-y-1.5">
        <div className="font-semibold text-slate-700">Actionable Recommendations</div>
        <ul className="list-disc list-inside text-slate-700 space-y-1">
          {(data.recommendations || []).map((rec: string, i: number) => <li key={i}>{rec}</li>)}
        </ul>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="panel p-4">
          <div className="text-xs font-semibold text-slate-700 mb-2">Recent Decision Scenarios</div>
          <DataTable columns={['id', 'title', 'recommended_option', 'predicted_outcome', 'actual_outcome']} rows={data.recent_scenarios} emptyText="No decision scenarios yet." />
        </div>
        <div className="panel p-4">
          <div className="text-xs font-semibold text-slate-700 mb-2">Recent Forecasts (Estimates)</div>
          <DataTable columns={['id', 'metric_col', 'method', 'mae', 'rmse']} rows={data.recent_forecasts} emptyText="No forecast backtests yet." />
        </div>
      </div>
    </div>
  );
};
