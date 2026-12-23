import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, BrainCircuit, Search, Sparkles, TrendingUp } from 'lucide-react';
import { apiRequest } from '../api/client';
import { ChartRenderer } from '../components/ChartRenderer';
import { DataTable, PageHeader, StatusBadge } from '../components/UI';
import type { Dataset } from '../types';

export const AiAnalyticsPage: React.FC = () => {
  const qc = useQueryClient();
  const [dsId, setDsId] = useState<number>(0);
  const [metricCol, setMetricCol] = useState('revenue');
  const [method, setMethod] = useState('isolation_forest');
  const [nlQuery, setNlQuery] = useState('Show top 5 revenue by department');
  const [nlResult, setNlResult] = useState<any>(null);
  const [summary, setSummary] = useState<any>(null);
  const [forecast, setForecast] = useState<any>(null);
  const [error, setError] = useState('');

  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: insights = [] } = useQuery<any[]>({ queryKey: ['ai-insights'], queryFn: () => apiRequest('/ai/insights') });
  const { data: anomalies = [] } = useQuery<any[]>({ queryKey: ['ai-anomalies'], queryFn: () => apiRequest('/ai/anomalies') });

  const activeDsId = dsId || datasets[0]?.id || 0;

  const runNL = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      const res = await apiRequest('/nl-query', { method: 'POST', body: JSON.stringify({ dataset_id: activeDsId, query: nlQuery }) });
      setNlResult(res);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const runSummary = async () => {
    const res = await apiRequest(`/ai/summarize/${activeDsId}`, { method: 'POST' });
    setSummary(res);
  };

  const runInsights = async () => {
    await apiRequest(`/ai/insights/${activeDsId}/generate`, { method: 'POST' });
    qc.invalidateQueries({ queryKey: ['ai-insights'] });
  };

  const runAnomalies = async () => {
    setError('');
    try {
      await apiRequest('/ai/anomalies/detect', {
        method: 'POST',
        body: JSON.stringify({ dataset_id: activeDsId, metric_column: metricCol, method }),
      });
      qc.invalidateQueries({ queryKey: ['ai-anomalies'] });
    } catch (err: any) {
      setError(err.message);
    }
  };

  const runForecast = async () => {
    setError('');
    try {
      const res = await apiRequest('/ai/forecast', {
        method: 'POST',
        body: JSON.stringify({ dataset_id: activeDsId, metric_column: metricCol, horizon: 6, method: 'holt_winters' }),
      });
      setForecast(res);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const fcChartData = (forecast?.series || []).map((s: any) => ({
    name: s.period,
    value: s.is_forecast ? s.predicted : s.actual,
  }));

  return (
    <div>
      <PageHeader
        title="AI Insights, Anomalies & Forecasting"
        subtitle="Local machine-learning analytics (Scikit-learn, SciPy, Holt-Winters) & safe Natural-Language reporting — zero paid API keys."
        actions={
          <select className="input-ctrl w-56" value={activeDsId} onChange={(e) => setDsId(Number(e.target.value))}>
            {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        }
      />

      {error && <div className="mb-4 px-3 py-2 text-xs bg-rose-50 text-rose-700 border border-rose-200 rounded">{error}</div>}

      {/* Natural Language Query Bar */}
      <form onSubmit={runNL} className="panel p-4 mb-5 bg-slate-50">
        <label className="text-xs font-semibold text-slate-700 flex items-center gap-1.5 mb-2">
          <Search className="w-3.5 h-3.5 text-blue-700" /> Natural-Language Report Query (Validated, No Arbitrary SQL)
        </label>
        <div className="flex gap-2">
          <input className="input-ctrl flex-1" value={nlQuery} onChange={(e) => setNlQuery(e.target.value)} placeholder="Ask e.g. 'Show top 5 revenue by department' or 'Find anomalies in revenue'" />
          <button type="submit" className="btn-primary">Run Query</button>
        </div>
        {nlResult && (
          <div className="mt-3 pt-3 border-t border-slate-200 space-y-2">
            <div className="text-xs text-slate-600"><strong>Intent:</strong> {nlResult.intent} — {nlResult.explanation}</div>
            <DataTable columns={nlResult.columns || []} rows={nlResult.rows || []} maxHeight="220px" />
          </div>
        )}
      </form>

      {/* Action bar */}
      <div className="panel p-4 mb-5 flex flex-wrap gap-3 items-end">
        <div>
          <label className="block text-[11px] text-slate-600 mb-1">Target Numeric Column</label>
          <input className="input-ctrl w-40" value={metricCol} onChange={(e) => setMetricCol(e.target.value)} />
        </div>
        <div>
          <label className="block text-[11px] text-slate-600 mb-1">Anomaly Algorithm</label>
          <select className="input-ctrl w-44" value={method} onChange={(e) => setMethod(e.target.value)}>
            <option value="isolation_forest">Isolation Forest</option>
            <option value="lof">Local Outlier Factor</option>
            <option value="zscore">Z-Score Statistical</option>
            <option value="iqr">IQR Tukey Fence</option>
          </select>
        </div>
        <button onClick={runSummary} className="btn-secondary"><Sparkles className="w-3.5 h-3.5" /> Summarize</button>
        <button onClick={runInsights} className="btn-secondary"><BrainCircuit className="w-3.5 h-3.5" /> Generate Insights</button>
        <button onClick={runAnomalies} className="btn-secondary"><AlertTriangle className="w-3.5 h-3.5 text-amber-600" /> Detect Anomalies</button>
        <button onClick={runForecast} className="btn-primary"><TrendingUp className="w-3.5 h-3.5" /> Run Forecast</button>
      </div>

      {summary && (
        <div className="panel p-4 mb-5">
          <h3 className="text-sm font-semibold text-slate-800 mb-2">Executive Summary</h3>
          <p className="text-xs text-slate-700 leading-relaxed mb-2">{summary.summary}</p>
          <ul className="list-disc pl-5 text-xs text-slate-600 space-y-1">
            {summary.key_findings?.map((f: string, i: number) => <li key={i}>{f}</li>)}
          </ul>
        </div>
      )}

      {forecast && (
        <div className="panel p-4 mb-5">
          <div className="flex items-center justify-between mb-2">
            <h3 className="text-sm font-semibold text-slate-800">Time-Series Forecast ({forecast.metric_column} · {forecast.method})</h3>
            <span className="text-xs text-slate-500 tabular-nums">RMSE: {forecast.metrics?.rmse} · MAE: {forecast.metrics?.mae}</span>
          </div>
          <ChartRenderer type="line" data={fcChartData} height={240} />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="panel p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-3">Automated Business Insights ({insights.length})</h3>
          <div className="space-y-2 max-h-96 overflow-auto">
            {insights.map((ins) => (
              <div key={ins.id} className="p-3 border border-slate-200 rounded bg-slate-50">
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="text-xs font-semibold text-slate-900">{ins.title}</span>
                  <StatusBadge status={ins.severity} />
                </div>
                <p className="text-[11px] text-slate-600">{ins.explanation}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="panel p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-3">Detected Anomalies ({anomalies.length})</h3>
          <div className="space-y-2 max-h-96 overflow-auto">
            {anomalies.map((a) => (
              <div key={a.id} className="p-3 border border-slate-200 rounded bg-slate-50">
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="text-xs font-semibold text-slate-900 tabular-nums">
                    {a.metric_column}: {a.observed_value.toLocaleString()} (expected {a.expected_value.toLocaleString()})
                  </span>
                  <StatusBadge status={a.severity} />
                </div>
                <p className="text-[11px] text-slate-600">{a.explanation}</p>
                <div className="mt-1.5 flex items-center justify-between text-[10px] text-slate-400">
                  <span>Method: {a.method}</span>
                  {!a.is_acknowledged && (
                    <button
                      onClick={async () => { await apiRequest(`/ai/anomalies/${a.id}/acknowledge`, { method: 'POST' }); qc.invalidateQueries({ queryKey: ['ai-anomalies'] }); }}
                      className="text-blue-700 hover:underline font-medium"
                    >
                      Acknowledge
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
