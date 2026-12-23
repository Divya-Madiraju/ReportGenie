import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader } from '../components/UI';

export const ProcessMiningPage: React.FC = () => {
  const qc = useQueryClient();
  const [procName, setProcName] = useState('order_to_cash');
  const [selected, setSelected] = useState('');

  const { data: procs = [] } = useQuery<string[]>({ queryKey: ['pm-procs'], queryFn: () => apiRequest('/process-mining/processes') });
  const activeProc = selected || procs[0] || '';
  const { data: discovery } = useQuery<any>({
    queryKey: ['pm-disc', activeProc],
    queryFn: () => apiRequest(`/process-mining/discover/${encodeURIComponent(activeProc)}`),
    enabled: Boolean(activeProc),
  });

  const seedSample = useMutation({
    mutationFn: () =>
      apiRequest('/process-mining/events', {
        method: 'POST',
        body: JSON.stringify({
          process_name: procName,
          events: [
            { case_id: 'C1', activity: 'Order Created', event_ts: '2026-12-01T09:00:00Z', resource: 'web' },
            { case_id: 'C1', activity: 'Payment Verified', event_ts: '2026-12-01T09:40:00Z', resource: 'fin' },
            { case_id: 'C1', activity: 'Shipped', event_ts: '2026-12-01T14:00:00Z', resource: 'ops' },
            { case_id: 'C2', activity: 'Order Created', event_ts: '2026-12-02T10:00:00Z', resource: 'web' },
            { case_id: 'C2', activity: 'Payment Verified', event_ts: '2026-12-02T11:30:00Z', resource: 'fin' },
            { case_id: 'C2', activity: 'Payment Verified', event_ts: '2026-12-02T12:15:00Z', resource: 'fin' },
            { case_id: 'C2', activity: 'Shipped', event_ts: '2026-12-02T18:00:00Z', resource: 'ops' },
          ],
        }),
      }),
    onSuccess: () => {
      setSelected(procName);
      qc.invalidateQueries({ queryKey: ['pm-procs'] });
      qc.invalidateQueries({ queryKey: ['pm-disc', procName] });
    },
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Process Mining"
        subtitle="Deterministic process discovery, variants, rework & bottleneck analysis, cycle-time metrics, and conformance checking."
      />
      <div className="panel p-4 flex flex-wrap gap-2 text-xs">
        <input value={procName} onChange={(e) => setProcName(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded w-48" placeholder="Process name" />
        <button onClick={() => seedSample.mutate()} className="px-4 py-1.5 bg-blue-700 text-white rounded font-medium">Ingest Sample Event Log</button>
        <select value={activeProc} onChange={(e) => setSelected(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white">
          <option value="">Select process...</option>
          {procs.map((p) => <option key={p} value={p}>{p}</option>)}
        </select>
      </div>

      {discovery && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <MetricCard label="Observed Events" value={discovery.observed_event_summary.event_count} />
            <MetricCard label="Cases" value={discovery.observed_event_summary.case_count} />
            <MetricCard label="Avg Cycle Time" value={`${discovery.observed_event_summary.avg_cycle_time_minutes} min`} />
            <MetricCard label="Rework Rate" value={`${discovery.observed_event_summary.rework_rate_pct}%`} />
          </div>
          <div className="p-2.5 bg-blue-50 border border-blue-200 rounded text-xs text-blue-900">
            <strong>Observed vs Inferred:</strong> {discovery.inferred_process_patterns.note}
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="panel p-4">
              <div className="text-xs font-semibold text-slate-700 mb-2">Top Process Variants</div>
              <DataTable columns={['path', 'cases']} rows={discovery.inferred_process_patterns.top_variants} />
            </div>
            <div className="panel p-4">
              <div className="text-xs font-semibold text-slate-700 mb-2">Transition Bottlenecks</div>
              <DataTable columns={['transition', 'count', 'avg_wait_minutes', 'max_wait_minutes']} rows={discovery.inferred_process_patterns.bottlenecks} />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
