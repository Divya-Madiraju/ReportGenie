import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Download, Search, ShieldAlert } from 'lucide-react';
import { apiRequest, getStoredToken } from '../api/client';
import { DataTable, MetricCard, PageHeader } from '../components/UI';

export const ComplianceAuditPage: React.FC = () => {
  const [actionFilter, setActionFilter] = useState('');
  const [emailFilter, setEmailFilter] = useState('');

  const { data: summary } = useQuery<any>({ queryKey: ['compliance-summary'], queryFn: () => apiRequest('/compliance/summary') });
  const { data: accessLogs = [] } = useQuery<any[]>({ queryKey: ['data-access-logs'], queryFn: () => apiRequest('/compliance/data-access-logs') });
  const { data: audits = [] } = useQuery<any[]>({
    queryKey: ['audit-search', actionFilter, emailFilter],
    queryFn: () => apiRequest(`/compliance/audit-search?action=${encodeURIComponent(actionFilter)}&user_email=${encodeURIComponent(emailFilter)}`),
  });

  const downloadExport = async (fmt: string) => {
    const token = getStoredToken();
    const res = await fetch(`/api/v1/compliance/export?export_format=${fmt}`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `reportgenie_compliance_audit.${fmt}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <div>
      <PageHeader
        title="Audit & Compliance Center"
        subtitle="Append-only application audit search, data access logs, export tracking, and SHA-256 verified audit bundles."
        actions={
          <>
            <button onClick={() => downloadExport('json')} className="btn-secondary"><Download className="w-3.5 h-3.5" /> Export JSON</button>
            <button onClick={() => downloadExport('csv')} className="btn-primary"><Download className="w-3.5 h-3.5" /> Export CSV</button>
          </>
        }
      />

      {summary && (
        <>
          <div className="mb-4 px-3 py-2 text-[11px] bg-slate-100 text-slate-600 border border-slate-200 rounded flex items-center gap-2">
            <ShieldAlert className="w-3.5 h-3.5 text-slate-500 shrink-0" /> {summary.notice}
          </div>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3 mb-5">
            <MetricCard label="Audit Events" value={summary.total_audit_events} />
            <MetricCard label="Auth Events" value={summary.auth_events} />
            <MetricCard label="Admin Changes" value={summary.admin_events} />
            <MetricCard label="Data Access" value={summary.data_access_events} />
            <MetricCard label="Report Exports" value={summary.exports_generated} />
            <MetricCard label="Audit Bundles" value={summary.compliance_exports_run} />
          </div>
        </>
      )}

      <div className="panel p-4 mb-5 space-y-3">
        <div className="flex flex-wrap gap-2 items-center">
          <Search className="w-4 h-4 text-slate-400" />
          <input className="input-ctrl w-52" placeholder="Filter by action (e.g. auth.)" value={actionFilter} onChange={(e) => setActionFilter(e.target.value)} />
          <input className="input-ctrl w-56" placeholder="Filter by user email" value={emailFilter} onChange={(e) => setEmailFilter(e.target.value)} />
        </div>
        <DataTable columns={['id', 'user_email', 'action', 'resource_type', 'resource_id', 'created_at']} rows={audits} maxHeight="280px" />
      </div>

      <div className="panel p-4">
        <h3 className="text-sm font-semibold text-slate-800 mb-2">Data Access Log ({accessLogs.length})</h3>
        <DataTable columns={['id', 'user_email', 'resource_type', 'resource_id', 'operation', 'row_count', 'created_at']} rows={accessLogs} emptyText="No data access events logged yet." />
      </div>
    </div>
  );
};
