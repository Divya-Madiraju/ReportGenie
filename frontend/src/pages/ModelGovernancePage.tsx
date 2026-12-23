import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader, StatusBadge } from '../components/UI';

export const ModelGovernancePage: React.FC = () => {
  const qc = useQueryClient();
  const [registryId, setRegistryId] = useState('');
  const [intendedUse, setIntendedUse] = useState('Quarterly revenue forecasting decision support');
  const [riskTier, setRiskTier] = useState('medium');

  const { data: models = [] } = useQuery<any[]>({ queryKey: ['mlops-models'], queryFn: () => apiRequest('/mlops/models') });
  const { data: cards = [] } = useQuery<any[]>({ queryKey: ['mgov-cards'], queryFn: () => apiRequest('/model-governance/cards') });

  const saveCard = useMutation({
    mutationFn: () =>
      apiRequest('/model-governance/cards', {
        method: 'POST',
        body: JSON.stringify({ registry_id: Number(registryId || models[0]?.id), intended_use: intendedUse, risk_tier: riskTier }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['mgov-cards'] }),
  });

  const review = useMutation({
    mutationFn: ({ id, decision }: { id: number; decision: 'approved' | 'rejected' }) =>
      apiRequest(`/model-governance/cards/${id}/review`, { method: 'POST', body: JSON.stringify({ decision }) }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['mgov-cards'] });
      qc.invalidateQueries({ queryKey: ['mlops-models'] });
    },
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Model Governance"
        subtitle="Model cards, risk tiers, approval gates, and audit trail layered directly on the v6 MLOps Model Registry."
      />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <MetricCard label="Registered Models" value={models.length} />
        <MetricCard label="Risk Cards" value={cards.length} />
        <MetricCard label="Approved" value={cards.filter((c) => c.approval_status === 'approved').length} />
        <MetricCard label="High/Critical Risk" value={cards.filter((c) => c.risk_tier === 'high' || c.risk_tier === 'critical').length} />
      </div>

      <div className="panel p-4 flex flex-wrap gap-2 text-xs">
        <select value={registryId} onChange={(e) => setRegistryId(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white">
          {models.map((m) => <option key={m.id} value={m.id}>{m.name} (v{m.active_version})</option>)}
        </select>
        <input value={intendedUse} onChange={(e) => setIntendedUse(e.target.value)} className="flex-1 min-w-[220px] px-2.5 py-1.5 border border-slate-300 rounded" />
        <select value={riskTier} onChange={(e) => setRiskTier(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white">
          <option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option>
        </select>
        <button onClick={() => saveCard.mutate()} disabled={!models.length} className="px-4 py-1.5 bg-blue-700 text-white rounded font-medium disabled:opacity-50">Save Model Card</button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {cards.map((c) => (
          <div key={c.id} className="panel p-4 space-y-2 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-slate-900">{c.model_name} (v{c.active_version})</span>
              <div className="flex gap-1.5"><StatusBadge status={c.risk_tier} /><StatusBadge status={c.approval_status} /></div>
            </div>
            <div className="text-slate-600">{c.intended_use}</div>
            <div className="flex gap-2">
              <button onClick={() => review.mutate({ id: c.id, decision: 'approved' })} className="px-3 py-1 bg-emerald-700 text-white rounded">Approve to Prod</button>
              <button onClick={() => review.mutate({ id: c.id, decision: 'rejected' })} className="px-3 py-1 bg-rose-700 text-white rounded">Reject</button>
            </div>
          </div>
        ))}
      </div>

      <div className="panel p-4">
        <div className="text-xs font-semibold text-slate-700 mb-2">Model Registry Overview</div>
        <DataTable columns={['id', 'name', 'algorithm', 'active_version', 'stage', 'drift_status']} rows={models} emptyText="No models registered in MLOps yet." />
      </div>
    </div>
  );
};
