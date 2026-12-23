import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { ChartRenderer } from '../components/ChartRenderer';
import { DataTable, MetricCard, PageHeader } from '../components/UI';

export const DQObservatoryPage: React.FC = () => {
  const qc = useQueryClient();
  const [selectedDs, setSelectedDs] = useState<string>('');
  const [threshold, setThreshold] = useState(80);
  const [lastObs, setLastObs] = useState<any>(null);

  const { data: cards = [] } = useQuery<any[]>({ queryKey: ['dq-scorecards'], queryFn: () => apiRequest('/dq-observatory/scorecards') });
  const activeDs = selectedDs || (cards[0]?.dataset_id ? String(cards[0].dataset_id) : '');
  const { data: trends = [] } = useQuery<any[]>({
    queryKey: ['dq-trends', activeDs],
    queryFn: () => apiRequest(`/dq-observatory/trends/${activeDs}`),
    enabled: Boolean(activeDs),
  });
  const { data: rootCause } = useQuery<any>({
    queryKey: ['dq-rc', activeDs],
    queryFn: () => apiRequest(`/dq-observatory/root-cause/${activeDs}`),
    enabled: Boolean(activeDs),
  });

  const observe = useMutation({
    mutationFn: () =>
      apiRequest('/dq-observatory/observe', {
        method: 'POST',
        body: JSON.stringify({ dataset_id: Number(activeDs), threshold_score: threshold, auto_create_incident: true }),
      }),
    onSuccess: (res) => {
      setLastObs(res);
      qc.invalidateQueries({ queryKey: ['dq-scorecards'] });
      qc.invalidateQueries({ queryKey: ['dq-trends', activeDs] });
      qc.invalidateQueries({ queryKey: ['dq-rc', activeDs] });
    },
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Data Quality Observatory"
        subtitle="Historical quality scorecards, z-score anomaly detection, auto-created DQ incidents, and lineage root-cause investigation."
      />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <MetricCard label="Datasets Monitored" value={cards.length} />
        <MetricCard label="Avg Score" value={cards.length ? `${(cards.reduce((s, c) => s + (c.current_score || 0), 0) / cards.length).toFixed(1)}%` : '—'} />
        <MetricCard label="Anomalies Active" value={cards.filter((c) => c.anomaly_detected).length} />
        <MetricCard label="Recent DQ Incidents" value={rootCause?.recent_dq_incidents?.length ?? 0} />
      </div>

      <div className="panel p-4 flex flex-wrap items-center gap-2 text-xs">
        <select value={activeDs} onChange={(e) => setSelectedDs(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white">
          {cards.map((c) => <option key={c.dataset_id} value={c.dataset_id}>{c.dataset_name}</option>)}
        </select>
        <label className="flex items-center gap-1.5">Threshold % <input type="number" value={threshold} onChange={(e) => setThreshold(Number(e.target.value))} className="w-20 px-2 py-1.5 border border-slate-300 rounded" /></label>
        <button onClick={() => observe.mutate()} disabled={!activeDs || observe.isPending} className="px-4 py-1.5 bg-blue-700 text-white rounded font-medium disabled:opacity-50">
          Run Quality Check
        </button>
        {lastObs && (
          <span className="ml-2 text-slate-700">
            Score: <strong>{lastObs.overall_score}%</strong> | z={lastObs.z_score} | {lastObs.anomaly_detected ? `Incident #${lastObs.incident_id ?? 'flagged'}` : 'Healthy'}
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="panel p-4">
          <div className="text-xs font-semibold text-slate-700 mb-2">Quality Trend History</div>
          <ChartRenderer type="line" data={trends} height={220} />
        </div>
        <div className="panel p-4 space-y-2 text-xs">
          <div className="font-semibold text-slate-700">Lineage & Recent Version Context</div>
          <div className="text-slate-600">Lineage Links: {rootCause?.upstream_downstream_links?.length ?? 0}</div>
          <DataTable columns={['version', 'row_count', 'change_summary']} rows={rootCause?.recent_versions || []} emptyText="No version history recorded." maxHeight="180px" />
        </div>
      </div>

      <div className="panel p-4">
        <div className="text-xs font-semibold text-slate-700 mb-2">Dataset Quality Scorecards</div>
        <DataTable columns={['dataset_id', 'dataset_name', 'current_score', 'delta_vs_prev', 'anomaly_detected', 'snapshot_count', 'row_count']} rows={cards} emptyText="No datasets found." />
      </div>
    </div>
  );
};
