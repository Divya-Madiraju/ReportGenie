import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { ChartRenderer } from '../components/ChartRenderer';
import { MetricCard, PageHeader } from '../components/UI';

export const PrescriptiveAnalyticsPage: React.FC = () => {
  const qc = useQueryClient();
  const [datasetId, setDatasetId] = useState('');
  const [treatmentCol, setTreatmentCol] = useState('marketing_spend');
  const [outcomeCol, setOutcomeCol] = useState('revenue');
  const [causalRes, setCausalRes] = useState<any>(null);

  const [budget, setBudget] = useState(10000);
  const [costA, setCostA] = useState(250);
  const [retA, setRetA] = useState(520);
  const [costB, setCostB] = useState(180);
  const [retB, setRetB] = useState(340);
  const [optRes, setOptRes] = useState<any>(null);

  const { data: datasets = [] } = useQuery<any[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: runs = [] } = useQuery<any[]>({ queryKey: ['causal-runs'], queryFn: () => apiRequest('/causal/runs') });

  const explore = useMutation({
    mutationFn: () =>
      apiRequest('/causal/explore', {
        method: 'POST',
        body: JSON.stringify({
          dataset_id: Number(datasetId || datasets[0]?.id),
          name: `${treatmentCol} vs ${outcomeCol}`,
          treatment_col: treatmentCol,
          outcome_col: outcomeCol,
        }),
      }),
    onSuccess: (res) => {
      setCausalRes(res);
      qc.invalidateQueries({ queryKey: ['causal-runs'] });
    },
  });

  const optimize = useMutation({
    mutationFn: () =>
      apiRequest('/causal/optimize', {
        method: 'POST',
        body: JSON.stringify({ budget, unit_cost_a: costA, unit_return_a: retA, unit_cost_b: costB, unit_return_b: retB }),
      }),
    onSuccess: (res) => setOptRes(res),
  });

  const chartData = (causalRes?.results?.what_if_scenarios || []).map((s: any) => ({
    name: `${s.delta_pct >= 0 ? '+' : ''}${s.delta_pct}%`,
    value: s.estimated_outcome,
  }));

  return (
    <div className="space-y-4">
      <PageHeader
        title="Causal & Prescriptive Analytics"
        subtitle="Observational relationship exploration, what-if scenarios, sensitivity notes, and constraint-based budget optimization."
      />
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="panel p-4 space-y-3 text-xs">
          <div className="font-semibold text-slate-700">Observational Relationship & What-If Analysis</div>
          <div className="grid grid-cols-3 gap-2">
            <select value={datasetId} onChange={(e) => setDatasetId(e.target.value)} className="px-2 py-1.5 border border-slate-300 rounded bg-white">
              {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
            <input value={treatmentCol} onChange={(e) => setTreatmentCol(e.target.value)} placeholder="Driver col" className="px-2 py-1.5 border border-slate-300 rounded" />
            <input value={outcomeCol} onChange={(e) => setOutcomeCol(e.target.value)} placeholder="Outcome col" className="px-2 py-1.5 border border-slate-300 rounded" />
          </div>
          <button onClick={() => explore.mutate()} disabled={!datasets.length || explore.isPending} className="px-4 py-1.5 bg-blue-700 text-white rounded hover:bg-blue-800 disabled:opacity-50">
            Run Exploration
          </button>
          {explore.isError && <div className="text-rose-700">{(explore.error as Error).message}</div>}
          {causalRes && (
            <div className="space-y-3">
              <div className="p-2.5 bg-amber-50 border border-amber-200 rounded text-amber-900">
                <strong>Correlation ≠ Causation:</strong> {causalRes.caveat}
              </div>
              <div className="grid grid-cols-3 gap-2">
                <MetricCard label="Correlation (r)" value={causalRes.correlation} />
                <MetricCard label="Slope" value={causalRes.estimated_slope} />
                <MetricCard label="R²" value={causalRes.r_squared} />
              </div>
              <ChartRenderer type="bar" data={chartData} height={200} />
            </div>
          )}
        </div>

        <div className="panel p-4 space-y-3 text-xs">
          <div className="font-semibold text-slate-700">Constraint-Based Allocation Optimizer</div>
          <div className="grid grid-cols-2 gap-2">
            <label className="space-y-1"><span className="text-slate-500">Budget</span><input type="number" value={budget} onChange={(e) => setBudget(Number(e.target.value))} className="w-full px-2 py-1.5 border border-slate-300 rounded" /></label>
            <label className="space-y-1"><span className="text-slate-500">Lever A Cost / Return</span><div className="flex gap-1"><input type="number" value={costA} onChange={(e) => setCostA(Number(e.target.value))} className="w-1/2 px-2 py-1.5 border border-slate-300 rounded" /><input type="number" value={retA} onChange={(e) => setRetA(Number(e.target.value))} className="w-1/2 px-2 py-1.5 border border-slate-300 rounded" /></div></label>
            <label className="space-y-1"><span className="text-slate-500">Lever B Cost / Return</span><div className="flex gap-1"><input type="number" value={costB} onChange={(e) => setCostB(Number(e.target.value))} className="w-1/2 px-2 py-1.5 border border-slate-300 rounded" /><input type="number" value={retB} onChange={(e) => setRetB(Number(e.target.value))} className="w-1/2 px-2 py-1.5 border border-slate-300 rounded" /></div></label>
          </div>
          <button onClick={() => optimize.mutate()} className="px-4 py-1.5 bg-slate-900 text-white rounded hover:bg-slate-800">
            Compute Optimal Mix
          </button>
          {optRes && (
            <div className="space-y-2 p-3 bg-slate-50 border border-slate-200 rounded">
              <div className="font-semibold text-slate-900">
                Lever A: {optRes.optimal_allocation.units_a} | Lever B: {optRes.optimal_allocation.units_b}
              </div>
              <div>Estimated Return: <strong>{optRes.optimal_allocation.estimated_return.toLocaleString()}</strong> (Cost: {optRes.optimal_allocation.total_cost.toLocaleString()}, {optRes.budget_utilization_pct}% budget used)</div>
              <div className="text-slate-500">{optRes.assumption_note}</div>
            </div>
          )}
          <div className="text-slate-500 pt-2">Saved Explorations: {runs.length}</div>
        </div>
      </div>
    </div>
  );
};
