import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertOctagon, CheckCircle2, Plus } from 'lucide-react';
import { apiRequest } from '../api/client';
import { PageHeader, StatusBadge } from '../components/UI';

export const IncidentsPage: React.FC = () => {
  const qc = useQueryClient();
  const [title, setTitle] = useState('Warehouse load latency spike');
  const [severity, setSeverity] = useState('high');
  const { data: incidents = [] } = useQuery<any[]>({ queryKey: ['incidents'], queryFn: () => apiRequest('/incidents') });

  return (
    <div>
      <PageHeader title="Incident Management & Escalation" subtitle="Track operational and data incidents with severity classification, acknowledgement, escalation, and resolution logs." />
      <div className="panel p-4 mb-5 flex gap-2">
        <input className="input-ctrl flex-1" value={title} onChange={(e) => setTitle(e.target.value)} />
        <select className="input-ctrl w-32" value={severity} onChange={(e) => setSeverity(e.target.value)}><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select>
        <button onClick={async () => { await apiRequest('/incidents', { method: 'POST', body: JSON.stringify({ title, severity }) }); qc.invalidateQueries({ queryKey: ['incidents'] }); }} className="btn-primary"><Plus className="w-3.5 h-3.5" /> Open Incident</button>
      </div>
      <div className="panel p-4 space-y-2">
        {incidents.length === 0 && <div className="text-xs text-slate-400 text-center py-8">No incidents logged.</div>}
        {incidents.map((inc) => (
          <div key={inc.id} className="p-3 bg-slate-50 border border-slate-200 rounded flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex items-center gap-2"><AlertOctagon className="w-4 h-4 text-rose-600" /><span className="font-semibold text-slate-900">{inc.title}</span><StatusBadge status={inc.severity} /><StatusBadge status={inc.status} /><span className="text-slate-400">L{inc.escalation_level}</span></div>
            <div className="flex gap-1.5">
              {inc.status !== 'resolved' && (
                <>
                  <button onClick={async () => { await apiRequest(`/incidents/${inc.id}/acknowledge`, { method: 'POST' }); qc.invalidateQueries({ queryKey: ['incidents'] }); }} className="btn-secondary text-[11px] px-2 py-0.5">Ack</button>
                  <button onClick={async () => { await apiRequest(`/incidents/${inc.id}/escalate`, { method: 'POST' }); qc.invalidateQueries({ queryKey: ['incidents'] }); }} className="btn-secondary text-[11px] px-2 py-0.5">Escalate</button>
                  <button onClick={async () => { await apiRequest(`/incidents/${inc.id}/resolve`, { method: 'POST', body: JSON.stringify({ resolution_note: 'Resolved via Command Center' }) }); qc.invalidateQueries({ queryKey: ['incidents'] }); }} className="btn-secondary text-[11px] px-2 py-0.5 text-emerald-700"><CheckCircle2 className="w-3 h-3" /> Resolve</button>
                </>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
