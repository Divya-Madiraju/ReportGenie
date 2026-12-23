import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Gauge, ShieldCheck } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader } from '../components/UI';

export const PerformanceLabPage: React.FC = () => {
  const qc = useQueryClient();
  const [rows, setRows] = useState(50000);
  const [certResult, setCertResult] = useState<any>(null);

  const { data: cache } = useQuery<any>({ queryKey: ['perf-cache'], queryFn: () => apiRequest('/performance/cache') });
  const { data: benchmarks = [] } = useQuery<any[]>({ queryKey: ['perf-benchmarks'], queryFn: () => apiRequest('/performance/benchmarks') });

  const runBench = async () => {
    await apiRequest(`/performance/benchmark?rows=${rows}`, { method: 'POST' });
    qc.invalidateQueries({ queryKey: ['perf-benchmarks'] });
  };

  const certifyAll = async () => {
    const res = await apiRequest('/connector-sdk/certify-all', { method: 'POST' });
    setCertResult(res);
  };

  return (
    <div>
      <PageHeader
        title="Performance Lab & Connector Certification"
        subtitle="Benchmark vectorized large-dataset processing, inspect TTL query cache stats, and certify all registered SDK connectors."
        actions={<button onClick={certifyAll} className="btn-secondary"><ShieldCheck className="w-3.5 h-3.5 text-emerald-700" /> Certify All Connectors</button>}
      />

      {cache && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-5">
          <MetricCard label="Cache Entries" value={cache.entries} />
          <MetricCard label="Cache Hits" value={cache.hits} />
          <MetricCard label="Cache Misses" value={cache.misses} />
          <MetricCard label="Hit Rate" value={`${cache.hit_rate_pct}%`} />
        </div>
      )}

      <div className="panel p-4 mb-5 flex gap-3 items-end">
        <div>
          <label className="block text-[11px] text-slate-600 mb-1">Synthetic Benchmark Rows</label>
          <input className="input-ctrl w-40" type="number" min={1000} max={200000} step={5000} value={rows} onChange={(e) => setRows(Number(e.target.value))} />
        </div>
        <button onClick={runBench} className="btn-primary"><Gauge className="w-3.5 h-3.5" /> Run Vectorized Benchmark</button>
      </div>

      {certResult && (
        <div className="panel p-4 mb-5">
          <h3 className="text-sm font-semibold text-slate-800 mb-2">Connector SDK Certification ({certResult.total} connectors · {certResult.all_passed ? 'ALL PASSED' : 'ISSUES FOUND'})</h3>
          <DataTable columns={['source_type', 'passed', 'checks_passed', 'checks_total']} rows={certResult.results} />
        </div>
      )}

      <div className="panel p-4">
        <h3 className="text-sm font-semibold text-slate-800 mb-2">Benchmark History ({benchmarks.length})</h3>
        <DataTable columns={['id', 'benchmark_name', 'rows_processed', 'duration_ms', 'rows_per_second', 'created_at']} rows={benchmarks} emptyText="Run a benchmark to measure throughput." />
      </div>
    </div>
  );
};
