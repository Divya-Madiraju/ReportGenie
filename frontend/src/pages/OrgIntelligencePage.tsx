import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader } from '../components/UI';

export const OrgIntelligencePage: React.FC = () => {
  const qc = useQueryClient();
  const [targetOrgId, setTargetOrgId] = useState(1);
  const [metricName, setMetricName] = useState('avg_quality_score');

  const { data: overview } = useQuery<any>({ queryKey: ['org-intel-ov'], queryFn: () => apiRequest('/org-intelligence/overview') });
  const { data: bench } = useQuery<any>({ queryKey: ['org-intel-bench'], queryFn: () => apiRequest('/org-intelligence/benchmarks') });
  const { data: agreements = [] } = useQuery<any[]>({ queryKey: ['org-intel-ag'], queryFn: () => apiRequest('/org-intelligence/agreements') });

  const createAg = useMutation({
    mutationFn: () =>
      apiRequest('/org-intelligence/agreements', {
        method: 'POST',
        body: JSON.stringify({ target_org_id: targetOrgId, metric_name: metricName, min_row_k_anonymity: 5 }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['org-intel-ag'] });
      qc.invalidateQueries({ queryKey: ['org-intel-bench'] });
    },
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Organization Intelligence"
        subtitle="Multi-organization analytics with explicit data-sharing agreements and privacy-preserving aggregated benchmarks (k-anonymity enforced)."
      />
      {overview && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          <MetricCard label="Datasets" value={overview.datasets_count} />
          <MetricCard label="Total Rows" value={overview.total_rows.toLocaleString()} />
          <MetricCard label="Avg Quality" value={`${overview.avg_quality_score}%`} />
          <MetricCard label="Reports" value={overview.reports_count} />
          <MetricCard label="Active Users" value={overview.active_users} />
        </div>
      )}

      {bench && (
        <div className="panel p-4 space-y-2 text-xs">
          <div className="font-semibold text-slate-700">Privacy-Preserving Benchmark Summary</div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <MetricCard label="Your Avg Quality" value={`${bench.org_avg_quality_score}%`} />
            <MetricCard label="Shared Peers" value={bench.shared_peer_count} />
            <MetricCard label="Peer Avg Quality" value={bench.peer_avg_quality_score !== null ? `${bench.peer_avg_quality_score}%` : '—'} />
            <MetricCard label="Suppressed (Privacy)" value={bench.suppressed_for_privacy} />
          </div>
          <div className="text-slate-500">{bench.privacy_guarantee}</div>
        </div>
      )}

      <div className="panel p-4 space-y-3 text-xs">
        <div className="font-semibold text-slate-700">Create Explicit Data-Sharing Agreement</div>
        <div className="flex flex-wrap gap-2">
          <input type="number" value={targetOrgId} onChange={(e) => setTargetOrgId(Number(e.target.value))} className="px-2.5 py-1.5 border border-slate-300 rounded w-28" placeholder="Target Org ID" />
          <input value={metricName} onChange={(e) => setMetricName(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded w-56" placeholder="Shared metric name" />
          <button onClick={() => createAg.mutate()} className="px-4 py-1.5 bg-blue-700 text-white rounded font-medium">Create Agreement</button>
        </div>
        <DataTable columns={['id', 'source_org_id', 'target_org_id', 'metric_name', 'min_row_k_anonymity', 'status']} rows={agreements} emptyText="No data-sharing agreements configured." />
      </div>
    </div>
  );
};
