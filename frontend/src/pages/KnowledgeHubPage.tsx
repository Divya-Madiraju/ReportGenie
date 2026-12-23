import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader, StatusBadge } from '../components/UI';

export const KnowledgeHubPage: React.FC = () => {
  const qc = useQueryClient();
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [visibility, setVisibility] = useState('org');
  const [query, setQuery] = useState('');
  const [ragResult, setRagResult] = useState<any>(null);

  const { data: docs = [] } = useQuery<any[]>({ queryKey: ['kb-docs'], queryFn: () => apiRequest('/knowledge/documents') });
  const { data: graph } = useQuery<any>({ queryKey: ['kb-graph'], queryFn: () => apiRequest('/knowledge/graph') });

  const indexDoc = useMutation({
    mutationFn: () =>
      apiRequest('/knowledge/documents', {
        method: 'POST',
        body: JSON.stringify({ title, content, visibility, allowed_roles: visibility === 'restricted' ? ['super_admin', 'data_analyst'] : [] }),
      }),
    onSuccess: () => {
      setTitle('');
      setContent('');
      qc.invalidateQueries({ queryKey: ['kb-docs'] });
      qc.invalidateQueries({ queryKey: ['kb-graph'] });
    },
  });

  const search = useMutation({
    mutationFn: () => apiRequest('/knowledge/retrieve', { method: 'POST', body: JSON.stringify({ query, top_k: 5 }) }),
    onSuccess: (res) => setRagResult(res),
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Enterprise Knowledge Hub"
        subtitle="Permission-aware hybrid TF-IDF/keyword RAG index and entity relationship knowledge graph (100% local)."
      />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <MetricCard label="Authorized Docs" value={docs.length} />
        <MetricCard label="Graph Entities" value={graph?.node_count ?? 0} />
        <MetricCard label="Relationships" value={graph?.edge_count ?? 0} />
        <MetricCard label="Filtered (Denied)" value={ragResult?.denied_filtered ?? 0} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="panel p-4 space-y-2.5">
          <div className="text-xs font-semibold text-slate-700">Index Knowledge Document</div>
          <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Document title" className="w-full px-3 py-1.5 text-xs border border-slate-300 rounded" />
          <textarea value={content} onChange={(e) => setContent(e.target.value)} rows={4} placeholder="Paste policy, memo, metric definition, or report findings..." className="w-full px-3 py-1.5 text-xs border border-slate-300 rounded" />
          <div className="flex items-center gap-2">
            <select value={visibility} onChange={(e) => setVisibility(e.target.value)} className="px-2.5 py-1.5 text-xs border border-slate-300 rounded bg-white">
              <option value="org">Org Wide</option>
              <option value="restricted">Restricted (Analysts/Admins)</option>
              <option value="private">Private (Owner Only)</option>
            </select>
            <button onClick={() => indexDoc.mutate()} disabled={!title || content.length < 12 || indexDoc.isPending} className="px-4 py-1.5 text-xs font-medium bg-blue-700 text-white rounded hover:bg-blue-800 disabled:opacity-50">
              Index & Extract Entities
            </button>
          </div>
        </div>

        <div className="panel p-4 space-y-2.5">
          <div className="text-xs font-semibold text-slate-700">Hybrid RAG Search (Tenant & Role Enforced)</div>
          <div className="flex gap-2">
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Ask across authorized knowledge docs..." className="flex-1 px-3 py-1.5 text-xs border border-slate-300 rounded" />
            <button onClick={() => search.mutate()} disabled={query.length < 2 || search.isPending} className="px-4 py-1.5 text-xs font-medium bg-slate-900 text-white rounded hover:bg-slate-800 disabled:opacity-50">
              Retrieve
            </button>
          </div>
          {ragResult && (
            <div className="space-y-2 text-xs">
              <div className="p-2.5 bg-blue-50 border border-blue-200 rounded text-slate-800">{ragResult.answer}</div>
              {(ragResult.results || []).map((r: any) => (
                <div key={r.document_id} className="p-2 border border-slate-200 rounded bg-white">
                  <div className="flex justify-between">
                    <span className="font-medium text-slate-900">{r.title} (v{r.version})</span>
                    <span className="text-slate-500 tabular-nums">score {r.score}</span>
                  </div>
                  <div className="text-slate-600 mt-1">{r.excerpt}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="panel p-4">
        <div className="text-xs font-semibold text-slate-700 mb-2">Indexed Documents</div>
        <DataTable
          columns={['id', 'title', 'visibility', 'version', 'chunk_count', 'source_ref']}
          rows={docs.map((d) => ({ ...d, visibility: d.visibility }))}
          emptyText="No authorized documents indexed yet."
        />
      </div>

      {graph?.nodes?.length > 0 && (
        <div className="panel p-4">
          <div className="text-xs font-semibold text-slate-700 mb-2">Top Knowledge Graph Entities</div>
          <div className="flex flex-wrap gap-2">
            {graph.nodes.slice(0, 18).map((n: any) => (
              <span key={n.id} className="inline-flex items-center gap-1.5 px-2.5 py-1 text-xs border border-slate-200 rounded bg-slate-50">
                <span className="font-medium text-slate-800">{n.id}</span>
                <StatusBadge status={n.type} />
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
