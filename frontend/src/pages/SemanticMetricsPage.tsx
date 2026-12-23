import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Play, Plus } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader } from '../components/UI';
import type { Dataset } from '../types';

export const SemanticMetricsPage: React.FC = () => {
  const qc = useQueryClient();
  const [name, setName] = useState('total_revenue');
  const [expr, setExpr] = useState('SUM(revenue)');
  const [dim, setDim] = useState('department');
  const [dsId, setDsId] = useState<number>(0);
  const [result, setResult] = useState<any>(null);
  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: metrics = [] } = useQuery<any[]>({ queryKey: ['sem-metrics'], queryFn: () => apiRequest('/semantic/metrics') });
  const effDs = dsId || datasets[0]?.id || 0;

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/semantic/metrics', { method: 'POST', body: JSON.stringify({ dataset_id: effDs, name, display_name: name.replace(/_/g, ' ').toUpperCase(), expression: expr, dimension_col: dim, certified: true }) });
    qc.invalidateQueries({ queryKey: ['sem-metrics'] });
  };

  return (
    <div>
      <PageHeader title="Semantic Metrics Catalog" subtitle="Versioned KPI definitions, dimension mappings, and permission-governed analytical queries." />
      <form onSubmit={create} className="panel p-4 mb-5 grid grid-cols-1 md:grid-cols-5 gap-3 items-end">
        <input className="input-ctrl" required value={name} onChange={(e) => setName(e.target.value)} placeholder="Metric key" />
        <input className="input-ctrl font-mono" required value={expr} onChange={(e) => setExpr(e.target.value)} placeholder="SUM(revenue)" />
        <input className="input-ctrl" value={dim} onChange={(e) => setDim(e.target.value)} placeholder="Dimension" />
        <select className="input-ctrl" value={effDs} onChange={(e) => setDsId(Number(e.target.value))}>{datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select>
        <button type="submit" className="btn-primary"><Plus className="w-3.5 h-3.5" /> Define Metric</button>
      </form>
      <div className="panel overflow-hidden mb-5">
        <table className="w-full text-left text-xs border-collapse">
          <thead className="bg-slate-100 border-b border-slate-200"><tr><th className="px-4 py-2">Metric</th><th className="px-4 py-2">Expression</th><th className="px-4 py-2">Version</th><th className="px-4 py-2 text-right">Action</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {metrics.map((m) => (
              <tr key={m.id}>
                <td className="px-4 py-2 font-medium">{m.display_name}</td>
                <td className="px-4 py-2 font-mono">{m.expression}</td>
                <td className="px-4 py-2 font-mono">v{m.version}</td>
                <td className="px-4 py-2 text-right"><button onClick={async () => setResult(await apiRequest(`/semantic/metrics/${m.id}/query`, { method: 'POST' }))} className="btn-secondary text-[11px] px-2 py-1"><Play className="w-3 h-3" /> Query</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {result && (
        <div className="space-y-3">
          <MetricCard label={`${result.metric} (v${result.version})`} value={result.value.toLocaleString()} hint={result.expression} />
          <div className="panel p-4"><DataTable columns={['dimension', 'value']} rows={result.breakdown || []} /></div>
        </div>
      )}
    </div>
  );
};
