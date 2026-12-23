import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Link2, MessageSquarePlus, Send } from 'lucide-react';
import { apiRequest } from '../api/client';
import { PageHeader, StatusBadge } from '../components/UI';
import type { ReportDefinition } from '../types';

export const CollaborationPage: React.FC = () => {
  const qc = useQueryClient();
  const [reportId, setReportId] = useState<number>(0);
  const [body, setBody] = useState('');
  const [msg, setMsg] = useState('');

  const { data: reports = [] } = useQuery<ReportDefinition[]>({ queryKey: ['reports'], queryFn: () => apiRequest('/reports') });
  const activeRep = reportId || reports[0]?.id || 0;

  const { data: comments = [] } = useQuery<any[]>({ queryKey: ['collab-comments', activeRep], queryFn: () => apiRequest(`/collaboration/reports/${activeRep}/comments`), enabled: !!activeRep });
  const { data: shares = [] } = useQuery<any[]>({ queryKey: ['collab-shares'], queryFn: () => apiRequest('/collaboration/shares') });
  const { data: subs = [] } = useQuery<any[]>({ queryKey: ['collab-subs'], queryFn: () => apiRequest('/collaboration/subscriptions') });

  const postComment = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/collaboration/comments', { method: 'POST', body: JSON.stringify({ report_id: activeRep, body }) });
    setBody('');
    qc.invalidateQueries({ queryKey: ['collab-comments', activeRep] });
  };

  return (
    <div>
      <PageHeader
        title="Collaboration & Controlled Sharing"
        subtitle="Team annotations, report subscriptions, expiring signed share links, and review discussions."
        actions={
          <select className="input-ctrl w-60" value={activeRep} onChange={(e) => setReportId(Number(e.target.value))}>
            {reports.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        }
      />
      {msg && <div className="mb-4 px-3 py-2 text-xs bg-emerald-50 text-emerald-800 border border-emerald-200 rounded">{msg}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="panel p-4 space-y-3">
          <h3 className="text-sm font-semibold text-slate-800 flex items-center gap-1.5"><MessageSquarePlus className="w-4 h-4 text-blue-700" /> Report Comments ({comments.length})</h3>
          <form onSubmit={postComment} className="flex gap-2">
            <input className="input-ctrl flex-1" required value={body} onChange={(e) => setBody(e.target.value)} placeholder="Add annotation or review note..." />
            <button type="submit" className="btn-primary"><Send className="w-3.5 h-3.5" /></button>
          </form>
          <div className="space-y-2 max-h-72 overflow-auto">
            {comments.map((c) => (
              <div key={c.id} className="p-2.5 bg-slate-50 border border-slate-200 rounded text-xs">
                <div className="flex items-center justify-between mb-1">
                  <span className="font-semibold text-slate-800">{c.author_email}</span>
                  <StatusBadge status={c.resolved ? 'approved' : 'pending'} />
                </div>
                <p className="text-slate-600">{c.body}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="space-y-4">
          <div className="panel p-4 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-800 flex items-center gap-1.5"><Link2 className="w-4 h-4 text-blue-700" /> Controlled Share Links ({shares.length})</h3>
              <button
                onClick={async () => {
                  const res = await apiRequest('/collaboration/shares', { method: 'POST', body: JSON.stringify({ report_id: activeRep, expires_hours: 72 }) });
                  setMsg(`Created expiring share token: ${res.share_token}`);
                  qc.invalidateQueries({ queryKey: ['collab-shares'] });
                }}
                className="btn-secondary text-xs"
              >
                Create 72h Link
              </button>
            </div>
            <div className="space-y-1.5 max-h-40 overflow-auto">
              {shares.map((s) => (
                <div key={s.id} className="flex items-center justify-between text-xs p-2 bg-slate-50 border border-slate-200 rounded">
                  <span className="font-mono text-[10px] truncate max-w-[190px]">{s.share_token}</span>
                  <StatusBadge status={s.is_revoked ? 'rejected' : 'active'} />
                </div>
              ))}
            </div>
          </div>

          <div className="panel p-4 flex items-center justify-between">
            <div>
              <div className="text-sm font-semibold text-slate-800">My Subscriptions ({subs.length})</div>
              <div className="text-xs text-slate-500">Receive automated updates when this report regenerates.</div>
            </div>
            <button
              onClick={async () => {
                await apiRequest('/collaboration/subscriptions', { method: 'POST', body: JSON.stringify({ report_id: activeRep, frequency: 'weekly' }) });
                setMsg('Subscribed to weekly report updates.');
                qc.invalidateQueries({ queryKey: ['collab-subs'] });
              }}
              className="btn-primary text-xs"
            >
              Subscribe
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
