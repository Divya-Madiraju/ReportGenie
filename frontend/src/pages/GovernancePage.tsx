import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, X } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, PageHeader, StatusBadge } from '../components/UI';

export const GovernancePage: React.FC = () => {
  const qc = useQueryClient();
  const [tab, setTab] = useState<'approvals' | 'users' | 'audit'>('approvals');
  const { data: approvals = [] } = useQuery<any[]>({ queryKey: ['approvals'], queryFn: () => apiRequest('/governance/approvals') });
  const { data: users = [] } = useQuery<any[]>({ queryKey: ['users'], queryFn: () => apiRequest('/users') });
  const { data: audit = [] } = useQuery<any[]>({ queryKey: ['audit-logs'], queryFn: () => apiRequest('/governance/audit-logs') });

  const decide = async (id: number, decision: 'approved' | 'rejected') => {
    await apiRequest(`/governance/approvals/${id}/decide`, { method: 'POST', body: JSON.stringify({ decision, comments: `${decision} via Governance console` }) });
    qc.invalidateQueries({ queryKey: ['approvals'] });
    qc.invalidateQueries({ queryKey: ['reports'] });
  };

  return (
    <div>
      <PageHeader
        title="Governance, RBAC & Audit Trail"
        subtitle="Manage report approval workflows, organization users and roles, and immutable security audit logs."
        actions={
          <div className="flex border border-slate-300 rounded-md overflow-hidden">
            {(['approvals', 'users', 'audit'] as const).map((t) => (
              <button key={t} onClick={() => setTab(t)} className={`px-3 py-1.5 text-xs font-medium capitalize ${tab === t ? 'bg-slate-900 text-white' : 'bg-white text-slate-700'}`}>
                {t}
              </button>
            ))}
          </div>
        }
      />

      {tab === 'approvals' && (
        <div className="panel overflow-hidden">
          <table className="w-full text-left text-xs border-collapse">
            <thead className="bg-slate-100 border-b border-slate-200">
              <tr>
                <th className="px-4 py-2.5">Report</th>
                <th className="px-4 py-2.5">Version</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">Comments</th>
                <th className="px-4 py-2.5 text-right">Decision</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {approvals.length === 0 && (
                <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-400">No approval requests in queue.</td></tr>
              )}
              {approvals.map((a) => (
                <tr key={a.id}>
                  <td className="px-4 py-2.5 font-medium">{a.report_name}</td>
                  <td className="px-4 py-2.5 font-mono">v{a.report_version}</td>
                  <td className="px-4 py-2.5"><StatusBadge status={a.status} /></td>
                  <td className="px-4 py-2.5 text-slate-600">{a.comments}</td>
                  <td className="px-4 py-2.5 text-right space-x-1">
                    {a.status === 'pending' && (
                      <>
                        <button onClick={() => decide(a.id, 'approved')} className="btn-secondary text-[11px] px-2 py-1 text-emerald-700"><Check className="w-3 h-3" /> Approve</button>
                        <button onClick={() => decide(a.id, 'rejected')} className="btn-secondary text-[11px] px-2 py-1 text-rose-700"><X className="w-3 h-3" /> Reject</button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'users' && (
        <div className="panel p-4">
          <DataTable columns={['id', 'full_name', 'email', 'role', 'job_title', 'is_active', 'mfa_enabled']} rows={users} />
        </div>
      )}

      {tab === 'audit' && (
        <div className="panel p-4">
          <DataTable columns={['id', 'user_email', 'action', 'resource_type', 'resource_id', 'created_at']} rows={audit} maxHeight="520px" />
        </div>
      )}
    </div>
  );
};
