import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Camera, GitFork, Search } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader, StatusBadge } from '../components/UI';

export const LineageGraphPage: React.FC = () => {
  const qc = useQueryClient();
  const [rootNode, setRootNode] = useState('');
  const [impact, setImpact] = useState<any>(null);
  const [label, setLabel] = useState('Release Snapshot');

  const { data: graph } = useQuery<any>({ queryKey: ['lineage-graph-v3'], queryFn: () => apiRequest('/lineage-v3/graph') });
  const { data: snapshots = [] } = useQuery<any[]>({ queryKey: ['lineage-snaps'], queryFn: () => apiRequest('/lineage-v3/snapshots') });

  const selected = rootNode || graph?.nodes?.[0] || '';

  return (
    <div>
      <PageHeader
        title="Data Lineage & Impact Analysis"
        subtitle="Trace upstream origins, downstream blast radius, dependency graphs, and capture immutable lineage snapshots."
        actions={
          <div className="flex gap-2">
            <input className="input-ctrl w-44" value={label} onChange={(e) => setLabel(e.target.value)} />
            <button onClick={async () => { await apiRequest('/lineage-v3/snapshots', { method: 'POST', body: JSON.stringify({ label }) }); qc.invalidateQueries({ queryKey: ['lineage-snaps'] }); }} className="btn-primary">
              <Camera className="w-3.5 h-3.5" /> Capture Snapshot
            </button>
          </div>
        }
      />

      <div className="panel p-4 mb-5 flex gap-3 items-end">
        <div className="flex-1">
          <label className="block text-[11px] text-slate-600 mb-1">Analyze Node Blast Radius</label>
          <select className="input-ctrl font-mono text-xs" value={selected} onChange={(e) => setRootNode(e.target.value)}>
            {(graph?.nodes || []).map((n: string) => <option key={n} value={n}>{n}</option>)}
          </select>
        </div>
        <button onClick={async () => setImpact(await apiRequest(`/lineage-v3/impact?node=${encodeURIComponent(selected)}`))} className="btn-primary">
          <Search className="w-3.5 h-3.5" /> Trace Impact
        </button>
      </div>

      {impact && (
        <div className="mb-5 space-y-3">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <MetricCard label="Upstream Nodes" value={impact.upstream_count} />
            <MetricCard label="Downstream Impact" value={impact.downstream_impact_count} />
            <MetricCard label="Blast Radius Score" value={`${impact.blast_radius_score}/100`} />
            <div className="panel px-4 py-3.5 flex flex-col justify-center">
              <div className="text-[11px] uppercase text-slate-500 mb-1">Severity</div>
              <StatusBadge status={impact.severity} />
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="panel p-4 text-xs"><strong>Upstream:</strong> {(impact.upstream || []).join(' → ') || 'None (root source)'}</div>
            <div className="panel p-4 text-xs"><strong>Downstream:</strong> {(impact.downstream || []).join(' → ') || 'None (leaf consumer)'}</div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="panel p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-2 flex items-center gap-1.5"><GitFork className="w-4 h-4 text-blue-700" /> Lineage Edges ({graph?.edges?.length || 0})</h3>
          <DataTable columns={['upstream', 'downstream', 'transformation']} rows={graph?.edges || []} maxHeight="320px" />
        </div>
        <div className="panel p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-2">Historical Snapshots ({snapshots.length})</h3>
          <DataTable columns={['id', 'label', 'node_count', 'edge_count', 'created_at']} rows={snapshots} emptyText="No lineage snapshots captured yet." />
        </div>
      </div>
    </div>
  );
};
