import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowUpRight, Layers, Plus } from 'lucide-react';
import { apiRequest } from '../api/client';
import { MetricCard, PageHeader, StatusBadge } from '../components/UI';
import type { Dataset } from '../types';

export const LakehousePage: React.FC = () => {
  const qc = useQueryClient();
  const [dsId, setDsId] = useState<number>(0);
  const [name, setName] = useState('raw_financial_bronze');
  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: tables = [] } = useQuery<any[]>({ queryKey: ['lh-tables'], queryFn: () => apiRequest('/lakehouse/tables') });
  const { data: summary } = useQuery<any>({ queryKey: ['lh-summary'], queryFn: () => apiRequest('/lakehouse/summary') });
  const effDs = dsId || datasets[0]?.id || 0;

  return (
    <div>
      <PageHeader title="Enterprise Data Lakehouse" subtitle="Medallion Bronze → Silver → Gold table lifecycle with schema evolution, partitioning, and lineage tracking." />
      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-5">
          <MetricCard label="Bronze Tables" value={summary.layers.bronze} />
          <MetricCard label="Silver Tables" value={summary.layers.silver} />
          <MetricCard label="Gold Tables" value={summary.layers.gold} />
          <MetricCard label="Avg Quality" value={`${summary.avg_quality_score}%`} hint={`${summary.total_rows.toLocaleString()} rows`} />
        </div>
      )}
      <div className="panel p-4 mb-5 flex gap-2">
        <input className="input-ctrl flex-1" value={name} onChange={(e) => setName(e.target.value)} />
        <select className="input-ctrl w-56" value={effDs} onChange={(e) => setDsId(Number(e.target.value))}>{datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select>
        <button onClick={async () => { await apiRequest('/lakehouse/bronze', { method: 'POST', body: JSON.stringify({ dataset_id: effDs, name, partition_key: 'period' }) }); qc.invalidateQueries({ queryKey: ['lh-tables'] }); qc.invalidateQueries({ queryKey: ['lh-summary'] }); }} className="btn-primary"><Plus className="w-3.5 h-3.5" /> Register Bronze</button>
      </div>
      <div className="panel p-4 space-y-2">
        {tables.length === 0 && <div className="text-xs text-slate-400 text-center py-8">Register a dataset as a Bronze table to start promotion.</div>}
        {tables.map((t) => (
          <div key={t.id} className="p-3 bg-slate-50 border border-slate-200 rounded flex items-center justify-between text-xs">
            <div className="flex items-center gap-2"><Layers className="w-4 h-4 text-blue-700" /><span className="font-semibold text-slate-900">{t.name}</span><StatusBadge status={t.layer} /><span className="text-slate-500">v{t.schema_version} · {t.row_count} rows · {t.quality_score}%</span></div>
            {t.layer !== 'gold' && (
              <button onClick={async () => { await apiRequest(`/lakehouse/tables/${t.id}/promote`, { method: 'POST', body: JSON.stringify({ target_layer: t.layer === 'bronze' ? 'silver' : 'gold' }) }); qc.invalidateQueries({ queryKey: ['lh-tables'] }); qc.invalidateQueries({ queryKey: ['lh-summary'] }); }} className="btn-secondary text-[11px] px-2 py-1"><ArrowUpRight className="w-3 h-3" /> Promote to {t.layer === 'bronze' ? 'Silver' : 'Gold'}</button>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};
