import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader, StatusBadge } from '../components/UI';

export const ZeroTrustPage: React.FC = () => {
  const qc = useQueryClient();
  const [action, setAction] = useState('export_financial_report');
  const [reqPerm, setReqPerm] = useState('reports:export');
  const [unusualIp, setUnusualIp] = useState(false);
  const [bulkExport, setBulkExport] = useState(false);
  const [mfaVerified, setMfaVerified] = useState(true);
  const [lastEval, setLastEval] = useState<any>(null);

  const { data: posture } = useQuery<any>({ queryKey: ['zt-posture'], queryFn: () => apiRequest('/zero-trust/posture') });
  const { data: events = [] } = useQuery<any[]>({ queryKey: ['zt-events'], queryFn: () => apiRequest('/zero-trust/events') });

  const evaluate = useMutation({
    mutationFn: () =>
      apiRequest('/zero-trust/evaluate', {
        method: 'POST',
        body: JSON.stringify({
          action,
          resource: 'report',
          required_permission: reqPerm,
          unusual_ip: unusualIp,
          bulk_export: bulkExport,
          mfa_verified: mfaVerified,
        }),
      }),
    onSuccess: (res) => {
      setLastEval(res);
      qc.invalidateQueries({ queryKey: ['zt-posture'] });
      qc.invalidateQueries({ queryKey: ['zt-events'] });
    },
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Zero-Trust Security Center"
        subtitle="Continuous authorization checks, session risk scoring, API credential lifecycle monitoring, and audit-integrated policy evaluation."
      />
      {posture && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          <MetricCard label="Policy Evals" value={posture.total_policy_evaluations} />
          <MetricCard label="Denied" value={posture.denied_count} />
          <MetricCard label="Challenged" value={posture.challenged_count} />
          <MetricCard label="Avg Risk" value={posture.avg_risk_score} />
          <MetricCard label="Active Tokens" value={posture.api_tokens.active} />
        </div>
      )}

      <div className="panel p-4 space-y-3 text-xs">
        <div className="font-semibold text-slate-700">Continuous Authorization & Risk Evaluator</div>
        <div className="flex flex-wrap items-center gap-3">
          <input value={action} onChange={(e) => setAction(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded w-56" />
          <input value={reqPerm} onChange={(e) => setReqPerm(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded w-44" />
          <label className="flex items-center gap-1"><input type="checkbox" checked={unusualIp} onChange={(e) => setUnusualIp(e.target.checked)} /> Unusual IP</label>
          <label className="flex items-center gap-1"><input type="checkbox" checked={bulkExport} onChange={(e) => setBulkExport(e.target.checked)} /> Bulk Export</label>
          <label className="flex items-center gap-1"><input type="checkbox" checked={mfaVerified} onChange={(e) => setMfaVerified(e.target.checked)} /> MFA Verified</label>
          <button onClick={() => evaluate.mutate()} className="px-4 py-1.5 bg-slate-900 text-white rounded font-medium">Evaluate</button>
        </div>
        {lastEval && (
          <div className="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded">
            <StatusBadge status={lastEval.decision === 'allow' ? 'active' : lastEval.decision === 'challenge' ? 'warning' : 'failed'} />
            <span>Decision: <strong>{lastEval.decision}</strong> | Risk Score: <strong>{lastEval.risk_score}</strong> ({lastEval.risk_level})</span>
            <span className="text-slate-500">Signals: {(lastEval.signals || []).join(', ') || 'none'}</span>
          </div>
        )}
      </div>

      <div className="panel p-4">
        <div className="text-xs font-semibold text-slate-700 mb-2">Recent Session Risk Events</div>
        <DataTable columns={['id', 'user_email', 'action', 'risk_score', 'risk_level', 'decision']} rows={events} emptyText="No policy evaluations yet." />
      </div>
    </div>
  );
};
