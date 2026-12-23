import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader, StatusBadge } from '../components/UI';

export const ResiliencePage: React.FC = () => {
  const qc = useQueryClient();
  const [rpo, setRpo] = useState(60);
  const [rto, setRto] = useState(120);
  const [drillTitle, setDrillTitle] = useState('Quarterly DR Readiness Drill');
  const [verifyRes, setVerifyRes] = useState<any>(null);

  const { data: cfg } = useQuery<any>({ queryKey: ['res-cfg'], queryFn: () => apiRequest('/resilience/config') });
  const { data: drills = [] } = useQuery<any[]>({ queryKey: ['res-drills'], queryFn: () => apiRequest('/resilience/drills') });

  const saveCfg = useMutation({
    mutationFn: () => apiRequest('/resilience/config', { method: 'PUT', body: JSON.stringify({ rpo_minutes: rpo, rto_minutes: rto }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['res-cfg'] }),
  });

  const verify = useMutation({
    mutationFn: () => apiRequest('/resilience/backups/verify'),
    onSuccess: (res) => setVerifyRes(res),
  });

  const runDrill = useMutation({
    mutationFn: () => apiRequest('/resilience/drills', { method: 'POST', body: JSON.stringify({ title: drillTitle, estimated_rto_minutes: 45 }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['res-drills'] }),
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Resilience & Recovery"
        subtitle="Backup SHA-256 integrity verification, RPO/RTO policy, DR runbooks, and non-destructive simulated recovery drills."
      />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <MetricCard label="Target RPO" value={`${cfg?.rpo_minutes ?? rpo} min`} />
        <MetricCard label="Target RTO" value={`${cfg?.rto_minutes ?? rto} min`} />
        <MetricCard label="Verified Backups" value={verifyRes?.verified_backups ?? '—'} />
        <MetricCard label="DR Drills Logged" value={drills.length} />
      </div>

      <div className="panel p-4 flex flex-wrap items-center gap-2 text-xs">
        <label className="flex items-center gap-1">RPO (min) <input type="number" value={rpo} onChange={(e) => setRpo(Number(e.target.value))} className="w-20 px-2 py-1 border border-slate-300 rounded" /></label>
        <label className="flex items-center gap-1">RTO (min) <input type="number" value={rto} onChange={(e) => setRto(Number(e.target.value))} className="w-20 px-2 py-1 border border-slate-300 rounded" /></label>
        <button onClick={() => saveCfg.mutate()} className="px-3 py-1.5 bg-slate-900 text-white rounded">Save Targets</button>
        <button onClick={() => verify.mutate()} className="px-3 py-1.5 bg-emerald-700 text-white rounded">Verify Backups</button>
        <input value={drillTitle} onChange={(e) => setDrillTitle(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded w-56" />
        <button onClick={() => runDrill.mutate()} className="px-3 py-1.5 bg-blue-700 text-white rounded">Run Simulated Drill</button>
      </div>

      {verifyRes && (
        <div className="panel p-4 space-y-2 text-xs">
          <div className="flex items-center gap-2 font-semibold text-slate-700">
            Backup Integrity Audit <StatusBadge status={verifyRes.readiness_status === 'ready' ? 'active' : 'warning'} />
          </div>
          <DataTable columns={['id', 'backup_name', 'size_bytes', 'file_present', 'checksum_verified', 'status']} rows={verifyRes.results} emptyText="No backups created yet." />
        </div>
      )}

      <div className="panel p-4">
        <div className="text-xs font-semibold text-slate-700 mb-2">Simulated Recovery Drill History (Non-Destructive)</div>
        <DataTable columns={['id', 'title', 'is_simulated', 'status', 'estimated_rto_minutes', 'executed_by']} rows={drills} emptyText="No recovery drills recorded." />
      </div>
    </div>
  );
};
