import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { GitMerge, Play, Plus } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, PageHeader, StatusBadge } from '../components/UI';
import type { Dataset } from '../types';

export const PipelineDagPage: React.FC = () => {
  const qc = useQueryClient();
  const [dagName, setDagName] = useState('End-to-End Reporting DAG');
  const [msg, setMsg] = useState('');

  const { data: dags = [] } = useQuery<any[]>({ queryKey: ['pipeline-dags'], queryFn: () => apiRequest('/pipelines/dags') });
  const { data: runs = [] } = useQuery<any[]>({ queryKey: ['pipeline-runs'], queryFn: () => apiRequest('/pipelines/runs') });
  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });

  const createSampleDag = async (e: React.FormEvent) => {
    e.preventDefault();
    const dsId = datasets[0]?.id;
    await apiRequest('/pipelines/dags', {
      method: 'POST',
      body: JSON.stringify({
        name: dagName,
        max_parallelism: 4,
        nodes: [
          { node_key: 'source', label: 'Load Dataset', node_type: 'source', config: { dataset_id: dsId } },
          { node_key: 'dedup', label: 'Clean & Dedup', node_type: 'transform', config: { steps: [{ operation: 'drop_duplicates', config: {} }] } },
          { node_key: 'quality', label: 'Quality Gate (>=50%)', node_type: 'quality', config: { min_score: 50 } },
          { node_key: 'warehouse', label: 'Warehouse Sync', node_type: 'warehouse', config: {} },
          { node_key: 'report', label: 'Publish Executive Report', node_type: 'report', config: {} },
        ],
        edges: [
          { source_key: 'source', target_key: 'dedup' },
          { source_key: 'dedup', target_key: 'quality' },
          { source_key: 'quality', target_key: 'warehouse' },
          { source_key: 'quality', target_key: 'report' },
        ],
      }),
    });
    setMsg(`Created DAG '${dagName}' with parallel warehouse & report branches.`);
    qc.invalidateQueries({ queryKey: ['pipeline-dags'] });
  };

  const runDag = async (id: number) => {
    const res = await apiRequest(`/pipelines/dags/${id}/run`, { method: 'POST' });
    setMsg(`DAG run #${res.run_id} ${res.status} in ${res.duration_ms}ms (${res.node_results.length} nodes, checkpoint: ${res.checkpoint_node}).`);
    qc.invalidateQueries({ queryKey: ['pipeline-dags'] });
    qc.invalidateQueries({ queryKey: ['pipeline-runs'] });
  };

  return (
    <div>
      <PageHeader
        title="DAG Pipeline Orchestration"
        subtitle="Acyclic dependency validation, parallel layer execution, checkpoints, retries, and execution performance tracking."
      />
      {msg && <div className="mb-4 px-3 py-2 text-xs bg-blue-50 text-blue-800 border border-blue-200 rounded">{msg}</div>}

      <form onSubmit={createSampleDag} className="panel p-4 mb-5 flex gap-3 items-end">
        <div className="flex-1">
          <label className="block text-[11px] font-medium text-slate-600 mb-1">New DAG Pipeline Name</label>
          <input className="input-ctrl" required value={dagName} onChange={(e) => setDagName(e.target.value)} />
        </div>
        <button type="submit" className="btn-primary"><Plus className="w-3.5 h-3.5" /> Create Multi-Stage DAG</button>
      </form>

      <div className="space-y-4 mb-5">
        {dags.map((d) => (
          <div key={d.id} className="panel p-4">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <GitMerge className="w-4 h-4 text-blue-700" />
                <span className="text-sm font-semibold text-slate-900">{d.name}</span>
                <span className="text-[11px] font-mono text-slate-400">v{d.version}</span>
                <StatusBadge status={d.last_status} />
              </div>
              <button onClick={() => runDag(d.id)} className="btn-primary text-xs"><Play className="w-3 h-3" /> Execute DAG</button>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {d.nodes.map((n: any, idx: number) => (
                <React.Fragment key={n.node_key}>
                  <div className="px-3 py-2 bg-slate-50 border border-slate-200 rounded text-xs">
                    <div className="font-semibold text-slate-800">{n.label}</div>
                    <div className="text-[10px] uppercase text-slate-400">{n.node_type}</div>
                  </div>
                  {idx < d.nodes.length - 1 && <span className="text-slate-400 text-xs">→</span>}
                </React.Fragment>
              ))}
            </div>
          </div>
        ))}
      </div>

      <div className="panel p-4">
        <h3 className="text-sm font-semibold text-slate-800 mb-3">Pipeline Run History</h3>
        <DataTable columns={['id', 'dag_id', 'dag_version', 'status', 'checkpoint_node', 'duration_ms']} rows={runs} emptyText="No DAG runs recorded yet." />
      </div>
    </div>
  );
};
