import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Archive, Building2 } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader, StatusBadge } from '../components/UI';

export const TenantAdminPage: React.FC = () => {
  const qc = useQueryClient();
  const [msg, setMsg] = useState('');
  const { data: usage } = useQuery<any>({ queryKey: ['tenant-usage'], queryFn: () => apiRequest('/tenants/current/usage') });
  const { data: backups = [] } = useQuery<any[]>({ queryKey: ['v3-backups'], queryFn: () => apiRequest('/ops-v3/backups') });

  const switchPlan = async (plan: string) => {
    await apiRequest('/tenants/current/plan', { method: 'PATCH', body: JSON.stringify({ plan_tier: plan }) });
    setMsg(`Updated subscription tier to ${plan}.`);
    qc.invalidateQueries({ queryKey: ['tenant-usage'] });
  };

  const runBackup = async () => {
    const res = await apiRequest('/ops-v3/backups', { method: 'POST', body: JSON.stringify({ backup_name: 'manual_org_backup' }) });
    setMsg(`Backup #${res.id} created (${res.size_bytes} bytes, SHA-256 ${res.checksum_sha256.slice(0, 12)}...).`);
    qc.invalidateQueries({ queryKey: ['v3-backups'] });
  };

  return (
    <div>
      <PageHeader
        title="Multi-Tenancy, Quotas & Backups"
        subtitle="Tenant subscription tiering, resource quota metering, organization audit rollup, and SHA-256 verified backups."
        actions={<button onClick={runBackup} className="btn-primary"><Archive className="w-3.5 h-3.5" /> Create Backup</button>}
      />
      {msg && <div className="mb-4 px-3 py-2 text-xs bg-emerald-50 text-emerald-800 border border-emerald-200 rounded">{msg}</div>}

      {usage && (
        <>
          <div className="panel p-4 mb-5 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <Building2 className="w-5 h-5 text-blue-700" />
              <div>
                <div className="text-sm font-semibold text-slate-900">{usage.organization.name}</div>
                <div className="text-xs text-slate-500">Slug: {usage.organization.slug} · Audit events: {usage.audit_event_count}</div>
              </div>
              <StatusBadge status={usage.subscription.plan_tier} />
            </div>
            <div className="flex gap-1.5">
              {['starter', 'growth', 'enterprise'].map((tier) => (
                <button key={tier} onClick={() => switchPlan(tier)} className={`text-xs capitalize px-3 py-1.5 rounded border ${usage.subscription.plan_tier === tier ? 'bg-slate-900 text-white border-slate-900' : 'bg-white text-slate-700 border-slate-300'}`}>
                  {tier}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-5">
            <MetricCard label="Users Quota" value={`${usage.quotas.used_users} / ${usage.quotas.max_users}`} />
            <MetricCard label="Datasets Quota" value={`${usage.quotas.used_datasets} / ${usage.quotas.max_datasets}`} />
            <MetricCard label="Reports Quota" value={`${usage.quotas.used_reports} / ${usage.quotas.max_reports}`} />
            <MetricCard label="Storage Cap" value={`${usage.quotas.max_storage_mb} MB`} hint={`${usage.quotas.queued_jobs} queued jobs`} />
          </div>
        </>
      )}

      <div className="panel p-4">
        <h3 className="text-sm font-semibold text-slate-800 mb-2">Backup Snapshots ({backups.length})</h3>
        <DataTable columns={['id', 'backup_name', 'size_bytes', 'checksum_sha256', 'status', 'created_at']} rows={backups} emptyText="No backups captured yet." />
      </div>
    </div>
  );
};
