import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { MetricCard, PageHeader, StatusBadge } from '../components/UI';

export const ResearchStudioPage: React.FC = () => {
  const qc = useQueryClient();
  const [topic, setTopic] = useState('Analyze quarterly revenue drivers and operational risks');
  const [datasetId, setDatasetId] = useState('');
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const { data: datasets = [] } = useQuery<any[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: runs = [] } = useQuery<any[]>({ queryKey: ['research-runs'], queryFn: () => apiRequest('/research-agents/runs') });
  const { data: detail } = useQuery<any>({
    queryKey: ['research-run', selectedId],
    queryFn: () => apiRequest(`/research-agents/runs/${selectedId}`),
    enabled: selectedId !== null,
  });

  const launch = useMutation({
    mutationFn: () =>
      apiRequest('/research-agents/runs', {
        method: 'POST',
        body: JSON.stringify({
          topic,
          dataset_id: datasetId ? Number(datasetId) : null,
          include_knowledge_base: true,
        }),
      }),
    onSuccess: (res: any) => {
      setSelectedId(res.id);
      qc.invalidateQueries({ queryKey: ['research-runs'] });
    },
  });

  const decide = useMutation({
    mutationFn: ({ id, decision }: { id: number; decision: 'approve' | 'reject' }) =>
      apiRequest(`/research-agents/runs/${id}/approve`, {
        method: 'POST',
        body: JSON.stringify({ decision }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['research-runs'] });
      if (selectedId) qc.invalidateQueries({ queryKey: ['research-run', selectedId] });
    },
  });

  const recover = useMutation({
    mutationFn: (id: number) => apiRequest(`/research-agents/runs/${id}/recover`, { method: 'POST' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['research-runs'] });
      if (selectedId) qc.invalidateQueries({ queryKey: ['research-run', selectedId] });
    },
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="AI Research Studio"
        subtitle="Autonomous multi-step research agents with grounded dataset & Knowledge Hub citations and human approval checkpoints."
      />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <MetricCard label="Total Runs" value={runs.length} />
        <MetricCard label="Completed" value={runs.filter((r) => r.status === 'completed' || r.status === 'recovered').length} />
        <MetricCard label="Awaiting Approval" value={runs.filter((r) => r.status === 'awaiting_approval').length} />
        <MetricCard label="Total Citations" value={runs.reduce((s, r) => s + (r.citation_count || 0), 0)} />
      </div>

      <div className="panel p-4 space-y-3">
        <div className="text-xs font-semibold text-slate-700">Launch Research Agent</div>
        <div className="flex flex-wrap gap-2">
          <input
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Research objective..."
            className="flex-1 min-w-[260px] px-3 py-1.5 text-xs border border-slate-300 rounded"
          />
          <select
            value={datasetId}
            onChange={(e) => setDatasetId(e.target.value)}
            className="px-3 py-1.5 text-xs border border-slate-300 rounded bg-white"
          >
            <option value="">Knowledge Base Only</option>
            {datasets.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </select>
          <button
            onClick={() => launch.mutate()}
            disabled={launch.isPending || topic.trim().length < 4}
            className="px-4 py-1.5 text-xs font-medium bg-blue-700 text-white rounded hover:bg-blue-800 disabled:opacity-50"
          >
            {launch.isPending ? 'Researching...' : 'Run Research'}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="panel p-4 space-y-2">
          <div className="text-xs font-semibold text-slate-700 mb-2">Execution History</div>
          {runs.length === 0 ? (
            <div className="text-xs text-slate-400 py-6 text-center">No research runs yet.</div>
          ) : (
            runs.map((r) => (
              <div
                key={r.id}
                onClick={() => setSelectedId(r.id)}
                className={`p-3 border rounded cursor-pointer text-xs ${selectedId === r.id ? 'border-blue-600 bg-blue-50' : 'border-slate-200 hover:bg-slate-50'}`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium text-slate-900 truncate">{r.topic}</span>
                  <StatusBadge status={r.status} />
                </div>
                <div className="text-[11px] text-slate-500 mt-1">
                  Evidence: {r.evidence_count} | Citations: {r.citation_count} | Step {r.checkpoint_step}
                </div>
              </div>
            ))
          )}
        </div>

        <div className="panel p-4 space-y-3 text-xs">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-slate-700">Grounded Research Brief</span>
            {detail?.status === 'awaiting_approval' && (
              <div className="flex gap-1.5">
                <button onClick={() => decide.mutate({ id: detail.id, decision: 'approve' })} className="px-2.5 py-1 bg-emerald-700 text-white rounded">Approve</button>
                <button onClick={() => decide.mutate({ id: detail.id, decision: 'reject' })} className="px-2.5 py-1 bg-rose-700 text-white rounded">Reject</button>
              </div>
            )}
            {detail?.status === 'failed' && (
              <button onClick={() => recover.mutate(detail.id)} className="px-2.5 py-1 bg-blue-700 text-white rounded">Recover</button>
            )}
          </div>
          {!detail ? (
            <div className="text-slate-400 py-6 text-center">Select a research run to inspect evidence and citations.</div>
          ) : (
            <div className="space-y-3">
              <div className="p-3 bg-slate-50 border border-slate-200 rounded text-slate-700">{detail.report_summary}</div>
              <div>
                <div className="font-semibold text-slate-600 mb-1">Citations ({detail.citations?.length || 0})</div>
                {(detail.citations || []).length === 0 ? (
                  <div className="text-slate-400">No citations attached (none fabricated).</div>
                ) : (
                  <ul className="space-y-1">
                    {detail.citations.map((c: any) => (
                      <li key={c.ref_id} className="p-2 bg-white border border-slate-200 rounded">
                        <span className="font-medium text-blue-700">[{c.ref_id}]</span> {c.title} — <span className="text-slate-500">{c.detail}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
