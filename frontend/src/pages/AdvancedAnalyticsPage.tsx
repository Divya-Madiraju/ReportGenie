import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Activity, MessageSquare, Sigma } from 'lucide-react';
import { apiRequest } from '../api/client';
import { ChartRenderer } from '../components/ChartRenderer';
import { DataTable, PageHeader } from '../components/UI';
import type { Dataset } from '../types';

export const AdvancedAnalyticsPage: React.FC = () => {
  const [dsId, setDsId] = useState<number>(0);
  const [question, setQuestion] = useState('What is the average revenue?');
  const [qaAns, setQaAns] = useState<any>(null);
  const [narrative, setNarrative] = useState<any>(null);
  const [corr, setCorr] = useState<any>(null);
  const [scenario, setScenario] = useState<any>(null);
  const [rca, setRca] = useState<any>(null);
  const [metric, setMetric] = useState('revenue');
  const [dim, setDim] = useState('department');

  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const activeDs = dsId || datasets[0]?.id || 0;

  return (
    <div>
      <PageHeader
        title="Advanced Analytics & AI Narratives"
        subtitle="Correlation matrices, variance, sensitivity scenarios, root-cause attribution, executive narratives, and grounded dataset Q&A."
        actions={
          <select className="input-ctrl w-56" value={activeDs} onChange={(e) => setDsId(Number(e.target.value))}>
            {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        }
      />

      <div className="panel p-4 mb-5 flex flex-wrap gap-3 items-end">
        <div>
          <label className="block text-[11px] text-slate-600 mb-1">Metric Column</label>
          <input className="input-ctrl w-36" value={metric} onChange={(e) => setMetric(e.target.value)} />
        </div>
        <div>
          <label className="block text-[11px] text-slate-600 mb-1">Dimension Column</label>
          <input className="input-ctrl w-36" value={dim} onChange={(e) => setDim(e.target.value)} />
        </div>
        <button onClick={async () => setCorr(await apiRequest(`/analytics-v2/correlation/${activeDs}`))} className="btn-secondary"><Sigma className="w-3.5 h-3.5" /> Correlation</button>
        <button onClick={async () => setScenario(await apiRequest('/analytics-v2/scenario', { method: 'POST', body: JSON.stringify({ dataset_id: activeDs, metric_col: metric }) }))} className="btn-secondary"><Activity className="w-3.5 h-3.5" /> Sensitivity Scenarios</button>
        <button onClick={async () => setRca(await apiRequest('/analytics-v2/root-cause', { method: 'POST', body: JSON.stringify({ dataset_id: activeDs, metric_col: metric, dimension_col: dim }) }))} className="btn-secondary">Root-Cause Drivers</button>
        <button onClick={async () => setNarrative(await apiRequest('/ai-v2/narrative', { method: 'POST', body: JSON.stringify({ dataset_id: activeDs, audience: 'executive' }) }))} className="btn-primary">Generate Narrative</button>
      </div>

      <div className="panel p-4 mb-5 bg-slate-50">
        <div className="text-xs font-semibold text-slate-700 mb-2 flex items-center gap-1.5"><MessageSquare className="w-3.5 h-3.5 text-blue-700" /> Grounded Dataset Q&A</div>
        <div className="flex gap-2">
          <input className="input-ctrl flex-1" value={question} onChange={(e) => setQuestion(e.target.value)} />
          <button onClick={async () => setQaAns(await apiRequest('/ai-v2/qa', { method: 'POST', body: JSON.stringify({ dataset_id: activeDs, question }) }))} className="btn-primary">Ask</button>
        </div>
        {qaAns && <div className="mt-2.5 text-xs text-slate-800 bg-white p-3 rounded border border-slate-200">{qaAns.answer}</div>}
      </div>

      {narrative && (
        <div className="panel p-4 mb-5">
          <h3 className="text-sm font-semibold text-slate-800 mb-2">Executive Narrative Brief</h3>
          <p className="text-xs text-slate-700 whitespace-pre-line leading-relaxed">{narrative.narrative}</p>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {scenario && (
          <div className="panel p-4">
            <h3 className="text-sm font-semibold text-slate-800 mb-2">Sensitivity Analysis (Baseline: {scenario.baseline_total.toLocaleString()})</h3>
            <ChartRenderer type="bar" data={scenario.scenarios.map((s: any) => ({ name: `${s.shock_pct}%`, value: s.projected_total }))} height={220} />
          </div>
        )}
        {rca && (
          <div className="panel p-4">
            <h3 className="text-sm font-semibold text-slate-800 mb-2">Root-Cause Attribution (Total Δ {rca.total_delta.toLocaleString()})</h3>
            <DataTable columns={['segment', 'earlier_value', 'recent_value', 'delta', 'contribution_pct']} rows={rca.drivers} maxHeight="220px" />
          </div>
        )}
        {corr && (
          <div className="panel p-4 lg:col-span-2">
            <h3 className="text-sm font-semibold text-slate-800 mb-2">Correlation Matrix ({corr.method})</h3>
            <DataTable columns={['feature', ...(corr.columns || [])]} rows={corr.matrix || []} maxHeight="240px" />
          </div>
        )}
      </div>
    </div>
  );
};
