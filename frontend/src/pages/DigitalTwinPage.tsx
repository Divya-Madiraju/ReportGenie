import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { ChartRenderer } from '../components/ChartRenderer';
import { DataTable, MetricCard, PageHeader } from '../components/UI';

export const DigitalTwinPage: React.FC = () => {
  const qc = useQueryClient();
  const [name, setName] = useState('FY27 Revenue Baseline');
  const [domain, setDomain] = useState('financial');
  const [baseValue, setBaseValue] = useState(100000);
  const [growth, setGrowth] = useState(8);
  const [volatility, setVolatility] = useState(15);
  const [active, setActive] = useState<any>(null);

  const { data: sims = [] } = useQuery<any[]>({ queryKey: ['simulations'], queryFn: () => apiRequest('/simulations') });

  const runSim = useMutation({
    mutationFn: () =>
      apiRequest('/simulations/run', {
        method: 'POST',
        body: JSON.stringify({ name, domain, base_value: baseValue, growth_mean_pct: growth, volatility_pct: volatility, periods: 12, iterations: 300 }),
      }),
    onSuccess: (res) => {
      setActive(res);
      qc.invalidateQueries({ queryKey: ['simulations'] });
    },
  });

  const trajData = (active?.summary?.period_trajectory || sims[0]?.summary?.period_trajectory || []).map((p: any) => ({
    name: p.name,
    value: p.p50,
  }));

  return (
    <div className="space-y-4">
      <PageHeader
        title="Digital Twin Simulator"
        subtitle="Monte Carlo financial, demand, operational, and resource scenario simulations. All outputs are simulated estimates."
      />
      <div className="p-2.5 text-xs bg-amber-50 border border-amber-200 rounded text-amber-900 font-medium">
        SIMULATED ESTIMATE — Outputs represent modeled scenario distributions and are NOT real-world measurements.
      </div>
      <div className="panel p-4 flex flex-wrap items-end gap-3 text-xs">
        <label className="space-y-1"><span className="text-slate-500">Scenario Name</span><input value={name} onChange={(e) => setName(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded w-48" /></label>
        <label className="space-y-1"><span className="text-slate-500">Domain</span><select value={domain} onChange={(e) => setDomain(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white"><option value="financial">Financial</option><option value="demand">Demand</option><option value="operational">Operational</option><option value="resource">Resource</option></select></label>
        <label className="space-y-1"><span className="text-slate-500">Base Value</span><input type="number" value={baseValue} onChange={(e) => setBaseValue(Number(e.target.value))} className="px-2.5 py-1.5 border border-slate-300 rounded w-28" /></label>
        <label className="space-y-1"><span className="text-slate-500">Growth %</span><input type="number" value={growth} onChange={(e) => setGrowth(Number(e.target.value))} className="px-2.5 py-1.5 border border-slate-300 rounded w-20" /></label>
        <label className="space-y-1"><span className="text-slate-500">Volatility %</span><input type="number" value={volatility} onChange={(e) => setVolatility(Number(e.target.value))} className="px-2.5 py-1.5 border border-slate-300 rounded w-20" /></label>
        <button onClick={() => runSim.mutate()} disabled={runSim.isPending} className="px-4 py-1.5 bg-blue-700 text-white rounded font-medium hover:bg-blue-800">
          Run 300 Iterations
        </button>
      </div>

      {(active || sims[0]) && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <MetricCard label="P10 (Downside)" value={((active || sims[0]).summary.terminal_p10).toLocaleString()} />
          <MetricCard label="P50 (Median)" value={((active || sims[0]).summary.terminal_p50_median).toLocaleString()} />
          <MetricCard label="P90 (Upside)" value={((active || sims[0]).summary.terminal_p90).toLocaleString()} />
          <MetricCard label="Est. Net P50" value={((active || sims[0]).summary.estimated_net_p50).toLocaleString()} />
        </div>
      )}

      {trajData.length > 0 && (
        <div className="panel p-4">
          <div className="text-xs font-semibold text-slate-700 mb-2">Median (P50) Simulated Trajectory</div>
          <ChartRenderer type="area" data={trajData} height={240} />
        </div>
      )}

      <div className="panel p-4">
        <div className="text-xs font-semibold text-slate-700 mb-2">Simulation Version History</div>
        <DataTable
          columns={['id', 'name', 'domain', 'version', 'iterations']}
          rows={sims}
          emptyText="No simulations executed yet."
        />
      </div>
    </div>
  );
};
