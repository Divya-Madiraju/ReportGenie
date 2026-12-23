import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { ChartRenderer } from '../components/ChartRenderer';
import { DataTable, MetricCard, PageHeader } from '../components/UI';

export const ForecastingStudioPage: React.FC = () => {
  const qc = useQueryClient();
  const [datasetId, setDatasetId] = useState('');
  const [metricCol, setMetricCol] = useState('revenue');
  const [method, setMethod] = useState('ridge_trend');
  const [horizon, setHorizon] = useState(6);
  const [active, setActive] = useState<any>(null);

  const { data: datasets = [] } = useQuery<any[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: runs = [] } = useQuery<any[]>({ queryKey: ['v9-fc'], queryFn: () => apiRequest('/forecasting-v9/runs') });

  const runBt = useMutation({
    mutationFn: () =>
      apiRequest('/forecasting-v9/backtest', {
        method: 'POST',
        body: JSON.stringify({ dataset_id: Number(datasetId || datasets[0]?.id), metric_col: metricCol, method, horizon }),
      }),
    onSuccess: (res) => { setActive(res); qc.invalidateQueries({ queryKey: ['v9-fc'] }); },
  });

  const chartData = (active?.results?.forecast || runs[0]?.results?.forecast || []);

  return (
    <div className="space-y-4">
      <PageHeader
        title="Forecasting Studio"
        subtitle="Time-series forecasting with missing-data imputation, holdout backtesting (MAE/RMSE), and prediction intervals."
      />
      <div className="p-2.5 text-xs bg-amber-50 border border-amber-200 rounded text-amber-900">
        FORECAST ESTIMATE — Forward values and intervals are modeled projections, not observed actuals.
      </div>
      <div className="panel p-4 flex flex-wrap gap-2 text-xs">
        <select value={datasetId} onChange={(e) => setDatasetId(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white">
          {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <input value={metricCol} onChange={(e) => setMetricCol(e.target.value)} placeholder="Metric column" className="px-2.5 py-1.5 border border-slate-300 rounded w-36" />
        <select value={method} onChange={(e) => setMethod(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white">
          <option value="ridge_trend">Ridge Trend</option><option value="exp_smoothing">Exp Smoothing</option>
        </select>
        <input type="number" value={horizon} onChange={(e) => setHorizon(Number(e.target.value))} className="px-2.5 py-1.5 border border-slate-300 rounded w-20" />
        <button onClick={() => runBt.mutate()} disabled={!datasets.length || runBt.isPending} className="px-4 py-1.5 bg-blue-700 text-white rounded font-medium disabled:opacity-50">
          Run Backtest
        </button>
      </div>
      {runBt.isError && <div className="text-xs text-rose-700">{(runBt.error as Error).message}</div>}

      {(active || runs[0]) && (
        <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
          <MetricCard label="Backtest MAE" value={(active || runs[0]).mae} />
          <MetricCard label="Backtest RMSE" value={(active || runs[0]).rmse} />
          <MetricCard label="Imputed Missing" value={(active || runs[0]).missing_imputed} />
        </div>
      )}
      {chartData.length > 0 && (
        <div className="panel p-4">
          <div className="text-xs font-semibold text-slate-700 mb-2">Forecast Horizon</div>
          <ChartRenderer type="line" data={chartData} height={220} />
        </div>
      )}
      <div className="panel p-4">
        <div className="text-xs font-semibold text-slate-700 mb-2">Backtest History</div>
        <DataTable columns={['id', 'metric_col', 'method', 'horizon', 'mae', 'rmse', 'missing_imputed']} rows={runs} emptyText="No forecast backtests yet." />
      </div>
    </div>
  );
};
