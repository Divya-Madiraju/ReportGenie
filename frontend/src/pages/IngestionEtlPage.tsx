import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Play, Plus, Trash2 } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, PageHeader, StatusBadge } from '../components/UI';
import type { DataSource, Dataset } from '../types';

interface StepDraft {
  operation: string;
  configText: string;
}

export const IngestionEtlPage: React.FC = () => {
  const qc = useQueryClient();
  const [tab, setTab] = useState<'ingestion' | 'etl'>('etl');
  const [srcId, setSrcId] = useState<number>(0);
  const [jobName, setJobName] = useState('');
  const [mode, setMode] = useState('full');
  const [msg, setMsg] = useState('');

  // ETL builder state
  const [dsId, setDsId] = useState<number>(0);
  const [wfName, setWfName] = useState('Clean & Enrich Pipeline');
  const [steps, setSteps] = useState<StepDraft[]>([
    { operation: 'drop_duplicates', configText: '{}' },
    { operation: 'trim_normalize', configText: '{"casing":"title"}' },
  ]);
  const [preview, setPreview] = useState<any>(null);

  const { data: sources = [] } = useQuery<DataSource[]>({ queryKey: ['datasources'], queryFn: () => apiRequest('/datasources') });
  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: jobs = [] } = useQuery<any[]>({ queryKey: ['ingestion-jobs'], queryFn: () => apiRequest('/ingestion/jobs') });
  const { data: logs = [] } = useQuery<any[]>({ queryKey: ['ingestion-logs'], queryFn: () => apiRequest('/ingestion/logs') });
  const { data: ops = [] } = useQuery<any[]>({ queryKey: ['etl-ops'], queryFn: () => apiRequest('/etl/operations') });
  const { data: workflows = [] } = useQuery<any[]>({ queryKey: ['etl-workflows'], queryFn: () => apiRequest('/etl/workflows') });

  const effectiveDsId = dsId || datasets[0]?.id || 0;
  const effectiveSrcId = srcId || sources[0]?.id || 0;

  const createJob = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/ingestion/jobs', {
      method: 'POST',
      body: JSON.stringify({ data_source_id: effectiveSrcId, name: jobName, mode, deduplicate: true }),
    });
    setJobName('');
    setMsg('Ingestion job created.');
    qc.invalidateQueries({ queryKey: ['ingestion-jobs'] });
  };

  const runJob = async (id: number) => {
    const res = await apiRequest(`/ingestion/jobs/${id}/run`, { method: 'POST' });
    setMsg(`Job ${res.status}: ${res.rows_loaded} loaded, ${res.duplicates_skipped} deduped, ${res.rows_rejected} rejected.`);
    qc.invalidateQueries({ queryKey: ['ingestion-jobs'] });
    qc.invalidateQueries({ queryKey: ['ingestion-logs'] });
    qc.invalidateQueries({ queryKey: ['datasets'] });
  };

  const runPreview = async () => {
    if (!effectiveDsId) return;
    const parsedSteps = steps.map((s) => ({
      operation: s.operation,
      config: JSON.parse(s.configText || '{}'),
      is_enabled: true,
    }));
    const res = await apiRequest('/etl/preview', {
      method: 'POST',
      body: JSON.stringify({ dataset_id: effectiveDsId, steps: parsedSteps, limit: 25 }),
    });
    setPreview(res);
  };

  const saveAndRunWorkflow = async () => {
    if (!effectiveDsId) return;
    const parsedSteps = steps.map((s) => ({
      operation: s.operation,
      config: JSON.parse(s.configText || '{}'),
      is_enabled: true,
    }));
    const wf = await apiRequest('/etl/workflows', {
      method: 'POST',
      body: JSON.stringify({ name: wfName, source_dataset_id: effectiveDsId, steps: parsedSteps }),
    });
    const run = await apiRequest(`/etl/workflows/${wf.id}/run`, { method: 'POST' });
    setMsg(`Workflow '${wfName}' completed: ${run.input_rows} → ${run.output_rows} rows (dataset #${run.target_dataset_id}).`);
    qc.invalidateQueries({ queryKey: ['etl-workflows'] });
    qc.invalidateQueries({ queryKey: ['datasets'] });
  };

  return (
    <div>
      <PageHeader
        title="Data Ingestion & ETL Pipelines"
        subtitle="Automate multi-source ingestion with retries and deduplication, and build reusable transformation workflows."
        actions={
          <div className="flex border border-slate-300 rounded-md overflow-hidden">
            <button onClick={() => setTab('etl')} className={`px-3 py-1.5 text-xs font-medium ${tab === 'etl' ? 'bg-slate-900 text-white' : 'bg-white text-slate-700'}`}>
              ETL Pipeline Builder
            </button>
            <button onClick={() => setTab('ingestion')} className={`px-3 py-1.5 text-xs font-medium ${tab === 'ingestion' ? 'bg-slate-900 text-white' : 'bg-white text-slate-700'}`}>
              Ingestion Jobs & Logs
            </button>
          </div>
        }
      />

      {msg && <div className="mb-4 px-3 py-2 text-xs bg-emerald-50 text-emerald-800 border border-emerald-200 rounded">{msg}</div>}

      {tab === 'etl' ? (
        <div className="space-y-5">
          <div className="panel p-4 space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div>
                <label className="block text-[11px] font-medium text-slate-600 mb-1">Workflow Name</label>
                <input className="input-ctrl" value={wfName} onChange={(e) => setWfName(e.target.value)} />
              </div>
              <div>
                <label className="block text-[11px] font-medium text-slate-600 mb-1">Source Dataset</label>
                <select className="input-ctrl" value={effectiveDsId} onChange={(e) => setDsId(Number(e.target.value))}>
                  {datasets.map((d) => <option key={d.id} value={d.id}>{d.name} ({d.row_count} rows)</option>)}
                </select>
              </div>
              <div className="flex items-end gap-2">
                <button onClick={runPreview} className="btn-secondary flex-1">Preview Pipeline</button>
                <button onClick={saveAndRunWorkflow} className="btn-primary flex-1"><Play className="w-3.5 h-3.5" /> Save & Run</button>
              </div>
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-700">Transformation Steps ({steps.length})</span>
                <button onClick={() => setSteps((s) => [...s, { operation: 'fill_missing', configText: '{"strategy":"median"}' }])} className="btn-secondary text-xs px-2 py-1">
                  <Plus className="w-3 h-3" /> Add Step
                </button>
              </div>
              {steps.map((st, idx) => (
                <div key={idx} className="grid grid-cols-12 gap-2 items-center bg-slate-50 p-2 rounded border border-slate-200">
                  <div className="col-span-1 text-center text-xs font-semibold text-slate-500">#{idx + 1}</div>
                  <div className="col-span-4">
                    <select className="input-ctrl" value={st.operation} onChange={(e) => setSteps((arr) => arr.map((x, i) => i === idx ? { ...x, operation: e.target.value } : x))}>
                      {ops.map((o) => <option key={o.operation} value={o.operation}>{o.label}</option>)}
                    </select>
                  </div>
                  <div className="col-span-6">
                    <input className="input-ctrl font-mono text-xs" value={st.configText} onChange={(e) => setSteps((arr) => arr.map((x, i) => i === idx ? { ...x, configText: e.target.value } : x))} />
                  </div>
                  <div className="col-span-1 text-right">
                    <button onClick={() => setSteps((arr) => arr.filter((_, i) => i !== idx))} className="text-slate-400 hover:text-rose-600"><Trash2 className="w-4 h-4" /></button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {preview && (
            <div className="panel p-4">
              <div className="flex items-center justify-between mb-3">
                <h3 className="text-sm font-semibold text-slate-800">Live ETL Preview</h3>
                <span className="text-xs text-slate-500 tabular-nums">{preview.input_rows} input rows → {preview.output_rows} output rows</span>
              </div>
              <DataTable columns={preview.columns} rows={preview.preview} maxHeight="320px" />
            </div>
          )}

          <div className="panel p-4">
            <h3 className="text-sm font-semibold text-slate-800 mb-3">Saved Workflows ({workflows.length})</h3>
            <DataTable
              columns={['id', 'name', 'source_dataset_id', 'target_dataset_id', 'last_run_status']}
              rows={workflows}
              emptyText="No ETL workflows saved yet."
            />
          </div>
        </div>
      ) : (
        <div className="space-y-5">
          <form onSubmit={createJob} className="panel p-4 grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
            <div>
              <label className="block text-[11px] font-medium text-slate-600 mb-1">Job Name</label>
              <input className="input-ctrl" required value={jobName} onChange={(e) => setJobName(e.target.value)} placeholder="Hourly ERP Sync" />
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-600 mb-1">Data Source</label>
              <select className="input-ctrl" value={effectiveSrcId} onChange={(e) => setSrcId(Number(e.target.value))}>
                {sources.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.source_type})</option>)}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-600 mb-1">Mode</label>
              <select className="input-ctrl" value={mode} onChange={(e) => setMode(e.target.value)}>
                <option value="full">Full Refresh</option>
                <option value="incremental">Incremental (Dedup)</option>
              </select>
            </div>
            <button type="submit" className="btn-primary"><Plus className="w-3.5 h-3.5" /> Create Job</button>
          </form>

          <div className="panel overflow-hidden">
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-slate-100 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-2.5">Job</th>
                  <th className="px-4 py-2.5">Mode</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {jobs.map((j) => (
                  <tr key={j.id}>
                    <td className="px-4 py-2.5 font-medium">{j.name}</td>
                    <td className="px-4 py-2.5 capitalize">{j.mode}</td>
                    <td className="px-4 py-2.5"><StatusBadge status={j.last_status} /></td>
                    <td className="px-4 py-2.5 text-right">
                      <button onClick={() => runJob(j.id)} className="btn-secondary text-xs px-2 py-1"><Play className="w-3 h-3" /> Run Now</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="panel p-4">
            <h3 className="text-sm font-semibold text-slate-800 mb-3">Execution History</h3>
            <DataTable
              columns={['id', 'job_id', 'status', 'rows_read', 'rows_loaded', 'duplicates_skipped', 'rows_rejected', 'duration_ms']}
              rows={logs}
              emptyText="No ingestion runs recorded yet."
            />
          </div>
        </div>
      )}
    </div>
  );
};
