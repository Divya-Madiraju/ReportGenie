import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { MetricCard, PageHeader, StatusBadge } from '../components/UI';

export const ExperimentsPage: React.FC = () => {
  const qc = useQueryClient();
  const [name, setName] = useState('Pricing Banner Variant B');
  const [ctrlText, setCtrlText] = useState('10,12,11,9,10,13,11,10,12,11');
  const [trtText, setTrtText] = useState('14,15,13,16,14,15,17,14,15,16');

  const { data: exps = [] } = useQuery<any[]>({ queryKey: ['v9-exps'], queryFn: () => apiRequest('/experiments') });

  const create = useMutation({
    mutationFn: () => apiRequest('/experiments', { method: 'POST', body: JSON.stringify({ name, min_sample_size: 10, alpha: 0.05 }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['v9-exps'] }),
  });

  const submitObs = useMutation({
    mutationFn: (id: number) =>
      apiRequest(`/experiments/${id}/observations`, {
        method: 'POST',
        body: JSON.stringify({
          control_values: ctrlText.split(',').map((s) => Number(s.trim())).filter((n) => Number.isFinite(n)),
          treatment_values: trtText.split(',').map((s) => Number(s.trim())).filter((n) => Number.isFinite(n)),
        }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['v9-exps'] }),
  });

  const conclude = useMutation({
    mutationFn: (id: number) => apiRequest(`/experiments/${id}/conclude`, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['v9-exps'] }),
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Business Experimentation"
        subtitle="A/B experiment lifecycle with Welch's t-test, 95% confidence intervals, and minimum sample-size validation."
      />
      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
        <MetricCard label="Experiments" value={exps.length} />
        <MetricCard label="Significant" value={exps.filter((e) => e.analysis?.statistically_significant).length} />
        <MetricCard label="Concluded" value={exps.filter((e) => e.status === 'concluded').length} />
      </div>

      <div className="panel p-4 space-y-2 text-xs">
        <div className="flex flex-wrap gap-2">
          <input value={name} onChange={(e) => setName(e.target.value)} className="flex-1 min-w-[200px] px-2.5 py-1.5 border border-slate-300 rounded" />
          <button onClick={() => create.mutate()} className="px-4 py-1.5 bg-blue-700 text-white rounded font-medium">Create Experiment</button>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
          <input value={ctrlText} onChange={(e) => setCtrlText(e.target.value)} placeholder="Control values (comma-separated)" className="px-2.5 py-1.5 border border-slate-300 rounded" />
          <input value={trtText} onChange={(e) => setTrtText(e.target.value)} placeholder="Treatment values (comma-separated)" className="px-2.5 py-1.5 border border-slate-300 rounded" />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {exps.map((e) => (
          <div key={e.id} className="panel p-4 space-y-2 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-slate-900">{e.name}</span>
              <StatusBadge status={e.status} />
            </div>
            <div className="text-slate-500">Control n={e.control_count} | Treatment n={e.treatment_count} | Min n={e.min_sample_size}</div>
            {e.analysis?.conclusion && (
              <div className="p-2 bg-slate-50 border border-slate-200 rounded">{e.analysis.conclusion}</div>
            )}
            <div className="flex gap-2">
              <button onClick={() => submitObs.mutate(e.id)} className="px-3 py-1 bg-slate-900 text-white rounded">Add Observations</button>
              {e.status !== 'concluded' && <button onClick={() => conclude.mutate(e.id)} className="px-3 py-1 bg-emerald-700 text-white rounded">Conclude</button>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
