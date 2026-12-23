import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Network } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader } from '../components/UI';

export const GraphAnalyticsPage: React.FC = () => {
  const { data } = useQuery<any>({ queryKey: ['graph-analyze'], queryFn: () => apiRequest('/graph/analyze') });

  return (
    <div>
      <PageHeader title="Graph Analytics Engine" subtitle="NetworkX dependency centrality, connected communities, and entity relationship analysis over ReportGenie data lineage." />
      {data && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-3 mb-5">
            <MetricCard label="Graph Nodes" value={data.node_count} />
            <MetricCard label="Graph Edges" value={data.edge_count} />
            <MetricCard label="Communities" value={data.community_count ?? 0} />
          </div>
          <div className="panel p-4">
            <h3 className="text-sm font-semibold text-slate-800 mb-2 flex items-center gap-1.5"><Network className="w-4 h-4 text-blue-700" /> Degree Centrality Ranking</h3>
            <DataTable columns={['node', 'degree_centrality', 'in_degree', 'out_degree']} rows={data.centrality || []} />
          </div>
        </>
      )}
    </div>
  );
};
