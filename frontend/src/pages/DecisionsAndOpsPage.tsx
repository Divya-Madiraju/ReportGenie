import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { DataTable, PageHeader, StatusBadge } from '../components/UI';

export const DecisionsAndOpsPage: React.FC = () => {
  const qc = useQueryClient();
  const [title, setTitle] = useState('Q1 Marketing Expansion');
  const [optName, setOptName] = useState('Regional Channel Allocation');
  const [alertTitle, setAlertTitle] = useState('KPI Below Target');

  const { data: scenarios = [] } = useQuery<any[]>({ queryKey: ['v9-scen'], queryFn: () => apiRequest('/decisions/scenarios') });
  const { data: optRuns = [] } = useQuery<any[]>({ queryKey: ['v9-opt'], queryFn: () => apiRequest('/optimization/runs') });
  const { data: kpis = [] } = useQuery<any[]>({ queryKey: ['v9-kpi'], queryFn: () => apiRequest('/kpi-intel/scorecard') });
  const { data: alerts = [] } = useQuery<any[]>({ queryKey: ['v9-alerts'], queryFn: () => apiRequest('/intelligent-alerts') });

  const createScen = useMutation({
    mutationFn: () =>
      apiRequest('/decisions/scenarios', {
        method: 'POST',
        body: JSON.stringify({
          title,
          risk_penalty_weight: 0.25,
          options: [
            { name: 'Conservative', expected_impact: 120000, cost: 30000, risk_score: 0.1 },
            { name: 'Balanced Growth', expected_impact: 220000, cost: 70000, risk_score: 0.35 },
          ],
        }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['v9-scen'] }),
  });

  const solveOpt = useMutation({
    mutationFn: () =>
      apiRequest('/optimization/solve', {
        method: 'POST',
        body: JSON.stringify({
          name: optName,
          domain: 'budget',
          objective_type: 'maximize',
          variables: [
            { name: 'search_ads', objective_coeff: 3.2, lower_bound: 0, upper_bound: 400 },
            { name: 'email_lifecycle', objective_coeff: 2.5, lower_bound: 0, upper_bound: 500 },
          ],
          constraints: [{ coefficients: [1, 1], rhs: 600 }],
        }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['v9-opt'] }),
  });

  const trigAlert = useMutation({
    mutationFn: () =>
      apiRequest('/intelligent-alerts/trigger', {
        method: 'POST',
        body: JSON.stringify({ source: 'kpi', fingerprint: `kpi-${alertTitle.toLowerCase().replace(/\s+/g, '-')}`, title: alertTitle, severity: 'high' }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['v9-alerts'] }),
  });

  const ackAlert = useMutation({
    mutationFn: (id: number) => apiRequest(`/intelligent-alerts/${id}/acknowledge`, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['v9-alerts'] }),
  });

  const escAlert = useMutation({
    mutationFn: (id: number) => apiRequest(`/intelligent-alerts/${id}/escalate`, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['v9-alerts'] }),
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Decisions, Optimization & Alerts"
        subtitle="Risk-adjusted decision scenarios, HiGHS LP optimization, governed KPI scorecards, and deduplicated intelligent alerts."
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
        <div className="panel p-4 space-y-2.5">
          <div className="font-semibold text-slate-700">Decision Scenarios</div>
          <div className="flex gap-2">
            <input value={title} onChange={(e) => setTitle(e.target.value)} className="flex-1 px-2.5 py-1.5 border border-slate-300 rounded" />
            <button onClick={() => createScen.mutate()} className="px-3 py-1.5 bg-blue-700 text-white rounded">Evaluate</button>
          </div>
          <DataTable columns={['id', 'title', 'recommended_option', 'predicted_outcome', 'actual_outcome']} rows={scenarios} emptyText="No scenarios yet." maxHeight="180px" />
        </div>

        <div className="panel p-4 space-y-2.5">
          <div className="font-semibold text-slate-700">LP Operations Optimizer (HiGHS)</div>
          <div className="flex gap-2">
            <input value={optName} onChange={(e) => setOptName(e.target.value)} className="flex-1 px-2.5 py-1.5 border border-slate-300 rounded" />
            <button onClick={() => solveOpt.mutate()} className="px-3 py-1.5 bg-slate-900 text-white rounded">Solve LP</button>
          </div>
          <DataTable columns={['id', 'name', 'domain', 'feasible', 'optimal_value']} rows={optRuns} emptyText="No optimization runs yet." maxHeight="180px" />
        </div>
      </div>

      <div className="panel p-4 space-y-2.5 text-xs">
        <div className="font-semibold text-slate-700">KPI Intelligence Scorecard (Semantic Metric Targets)</div>
        <DataTable columns={['metric_name', 'period_label', 'actual_value', 'target_value', 'attainment_pct', 'status']} rows={kpis} emptyText="Define targets via /api/v1/kpi-intel/targets on existing Semantic Metrics." maxHeight="180px" />
      </div>

      <div className="panel p-4 space-y-2.5 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-semibold text-slate-700">Intelligent Alerts (Deduplication & Escalation)</span>
          <div className="flex gap-2">
            <input value={alertTitle} onChange={(e) => setAlertTitle(e.target.value)} className="px-2.5 py-1 border border-slate-300 rounded w-48" />
            <button onClick={() => trigAlert.mutate()} className="px-3 py-1 bg-amber-700 text-white rounded">Trigger / Dedup</button>
          </div>
        </div>
        <div className="space-y-1.5">
          {alerts.map((a) => (
            <div key={a.id} className="p-2 border border-slate-200 rounded flex flex-wrap items-center justify-between gap-2">
              <div><strong>{a.title}</strong> ({a.source}, ×{a.occurrence_count})</div>
              <div className="flex items-center gap-1.5">
                <StatusBadge status={a.status} />
                {a.status === 'open' && <button onClick={() => ackAlert.mutate(a.id)} className="px-2 py-0.5 bg-slate-800 text-white rounded">Ack</button>}
                {a.status !== 'escalated' && <button onClick={() => escAlert.mutate(a.id)} className="px-2 py-0.5 bg-rose-700 text-white rounded">Escalate</button>}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
