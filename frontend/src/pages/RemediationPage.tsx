import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Sparkles, X } from 'lucide-react';
import { apiRequest } from '../api/client';
import { PageHeader, StatusBadge } from '../components/UI';
import type { Dataset } from '../types';

export const RemediationPage: React.FC = () => {
  const qc = useQueryClient();
  const [dsId, setDsId] = useState<number>(0);
  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: proposals = [] } = useQuery<any[]>({ queryKey: ['rem-props'], queryFn: () => apiRequest('/remediation/proposals') });
  const effDs = dsId || datasets[0]?.id || 0;

  return (
    <div>
      <PageHeader
        title="Data Quality Remediation Center"
        subtitle="Propose automated remediation plans with explicit human approval — production datasets are never silently altered."
        actions={
          <div className="flex gap-2">
            <select className="input-ctrl w-56" value={effDs} onChange={(e) => setDsId(Number(e.target.value))}>{datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select>
            <button onClick={async () => { await apiRequest(`/remediation/datasets/${effDs}/propose`, { method: 'POST' }); qc.invalidateQueries({ queryKey: ['rem-props'] }); }} className="btn-primary"><Sparkles className="w-3.5 h-3.5" /> Scan & Propose</button>
          </div>
        }
      />
      <div className="panel p-4 space-y-2">
        {proposals.length === 0 && <div className="text-xs text-slate-400 py-8 text-center">No remediation proposals yet. Run Scan & Propose on a dataset.</div>}
        {proposals.map((p) => (
          <div key={p.id} className="p-3 bg-slate-50 border border-slate-200 rounded flex items-center justify-between text-xs">
            <div><div className="font-semibold text-slate-900">{p.proposed_action}</div><div className="text-[11px] text-slate-500">{p.issue_type} · {p.affected_rows} rows</div></div>
            <div className="flex items-center gap-2">
              <StatusBadge status={p.status} />
              {p.status === 'pending' && (
                <>
                  <button onClick={async () => { await apiRequest(`/remediation/proposals/${p.id}/decide`, { method: 'POST', body: JSON.stringify({ decision: 'approved' }) }); qc.invalidateQueries({ queryKey: ['rem-props'] }); }} className="btn-secondary text-[11px] px-2 py-0.5 text-emerald-700"><Check className="w-3 h-3" /></button>
                  <button onClick={async () => { await apiRequest(`/remediation/proposals/${p.id}/decide`, { method: 'POST', body: JSON.stringify({ decision: 'rejected' }) }); qc.invalidateQueries({ queryKey: ['rem-props'] }); }} className="btn-secondary text-[11px] px-2 py-0.5 text-rose-700"><X className="w-3 h-3" /></button>
                </>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
