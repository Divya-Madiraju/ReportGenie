import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Cpu, Play, Plus } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, PageHeader } from '../components/UI';

export const JobQueuePage: React.FC = () => {
  const qc = useQueryClient();
  const [name, setName] = useState('Nightly Executive Export');
  const [priority, setPriority] = useState(2);
  const [msg, setMsg] = useState('');

  const { data: jobs = [] } = useQuery<any[]>({ queryKey: ['v3-jobs'], queryFn: () => apiRequest('/jobs') });
  const { data: workers = [] } = useQuery<any[]>({ queryKey: ['v3-workers'], queryFn: () => apiRequest('/jobs/workers') });

  const enqueue = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/jobs', { method: 'POST', body: JSON.stringify({ name, priority, job_type: 'report_generation' }) });
    setMsg(`Enqueued '${name}' (priority ${priority}).`);
    qc.invalidateQueries({ queryKey: ['v3-jobs'] });
  };

  const dispatch = async () => {
    const res = await apiRequest('/jobs/dispatch', { method: 'POST' });
    setMsg(`Worker ${res.worker_id} processed ${res.dispatched.length} job(s).`);
    qc.invalidateQueries({ queryKey: ['v3-jobs'] });
    qc.invalidateQueries({ queryKey: ['v3-workers'] });
  };

  return (
    <div>
      <PageHeader
        title="Distributed Job Queue & Workers"
        subtitle="Priority-ordered job queue, dependency tracking, checkpoints, retries, and worker heartbeat monitoring."
        actions={<button onClick={dispatch} className="btn-primary"><Play className="w-3.5 h-3.5" /> Dispatch Queue</button>}
      />
      {msg && <div className="mb-4 px-3 py-2 text-xs bg-blue-50 text-blue-800 border border-blue-200 rounded">{msg}</div>}

      <form onSubmit={enqueue} className="panel p-4 mb-5 flex gap-3 items-end">
        <div className="flex-1">
          <label className="block text-[11px] text-slate-600 mb-1">Job Name</label>
          <input className="input-ctrl" required value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <div>
          <label className="block text-[11px] text-slate-600 mb-1">Priority (1=high)</label>
          <input className="input-ctrl w-24" type="number" min={1} max={10} value={priority} onChange={(e) => setPriority(Number(e.target.value))} />
        </div>
        <button type="submit" className="btn-secondary"><Plus className="w-3.5 h-3.5" /> Enqueue Job</button>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="panel p-4 lg:col-span-2">
          <h3 className="text-sm font-semibold text-slate-800 mb-2">Job Queue ({jobs.length})</h3>
          <DataTable columns={['id', 'name', 'priority', 'status', 'attempts', 'worker_id', 'duration_ms']} rows={jobs} emptyText="No jobs queued yet." />
        </div>
        <div className="panel p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-2 flex items-center gap-1.5"><Cpu className="w-4 h-4 text-blue-700" /> Workers ({workers.length})</h3>
          <DataTable columns={['worker_id', 'status', 'jobs_completed', 'jobs_failed']} rows={workers} emptyText="Click Dispatch Queue to start a worker." />
        </div>
      </div>
    </div>
  );
};
