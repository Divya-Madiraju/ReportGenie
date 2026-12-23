import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Play, Plus, Power } from 'lucide-react';
import { apiRequest } from '../api/client';
import { PageHeader, StatusBadge } from '../components/UI';
import type { ReportDefinition } from '../types';

export const SchedulingPage: React.FC = () => {
  const qc = useQueryClient();
  const [name, setName] = useState('');
  const [reportId, setReportId] = useState<number>(0);
  const [frequency, setFrequency] = useState('weekly');
  const [tz, setTz] = useState('UTC');
  const [email, setEmail] = useState('stakeholders@meridian.local');
  const [msg, setMsg] = useState('');

  const { data: reports = [] } = useQuery<ReportDefinition[]>({ queryKey: ['reports'], queryFn: () => apiRequest('/reports') });
  const { data: schedules = [] } = useQuery<any[]>({ queryKey: ['schedules'], queryFn: () => apiRequest('/schedules') });

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    const target = reportId || reports[0]?.id;
    if (!target) return;
    await apiRequest('/schedules', {
      method: 'POST',
      body: JSON.stringify({
        report_id: target,
        name,
        frequency,
        timezone: tz,
        output_formats: ['pdf', 'xlsx'],
        channels: ['in_app', 'email'],
        recipients: email ? [{ email, recipient_name: 'Distribution Group', channel: 'email' }] : [],
      }),
    });
    setName('');
    setMsg('Report schedule created.');
    qc.invalidateQueries({ queryKey: ['schedules'] });
  };

  const trigger = async (id: number) => {
    const res = await apiRequest(`/schedules/${id}/run`, { method: 'POST' });
    setMsg(`Schedule executed (${res.status}): ${(res.delivery || []).join(', ')}`);
    qc.invalidateQueries({ queryKey: ['schedules'] });
    qc.invalidateQueries({ queryKey: ['report-history'] });
  };

  return (
    <div>
      <PageHeader
        title="Scheduling & Automated Distribution"
        subtitle="Configure timezone-aware recurring reports, conditional triggers, SMTP email recipients, and webhooks."
      />

      {msg && <div className="mb-4 px-3 py-2 text-xs bg-blue-50 text-blue-800 border border-blue-200 rounded">{msg}</div>}

      <form onSubmit={create} className="panel p-4 mb-5 grid grid-cols-1 md:grid-cols-6 gap-3 items-end">
        <div className="md:col-span-2">
          <label className="block text-[11px] font-medium text-slate-600 mb-1">Schedule Name</label>
          <input className="input-ctrl" required value={name} onChange={(e) => setName(e.target.value)} placeholder="Monday Executive Briefing" />
        </div>
        <div>
          <label className="block text-[11px] font-medium text-slate-600 mb-1">Report</label>
          <select className="input-ctrl" value={reportId || reports[0]?.id || ''} onChange={(e) => setReportId(Number(e.target.value))}>
            {reports.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-[11px] font-medium text-slate-600 mb-1">Frequency</label>
          <select className="input-ctrl" value={frequency} onChange={(e) => setFrequency(e.target.value)}>
            <option value="hourly">Hourly</option>
            <option value="daily">Daily</option>
            <option value="weekly">Weekly</option>
            <option value="monthly">Monthly</option>
            <option value="quarterly">Quarterly</option>
          </select>
        </div>
        <div>
          <label className="block text-[11px] font-medium text-slate-600 mb-1">Recipient Email</label>
          <input className="input-ctrl" value={email} onChange={(e) => setEmail(e.target.value)} />
        </div>
        <button type="submit" className="btn-primary"><Plus className="w-3.5 h-3.5" /> Add Schedule</button>
      </form>

      <div className="panel overflow-hidden">
        <table className="w-full text-left text-xs border-collapse">
          <thead className="bg-slate-100 border-b border-slate-200">
            <tr>
              <th className="px-4 py-2.5">Schedule</th>
              <th className="px-4 py-2.5">Frequency / TZ</th>
              <th className="px-4 py-2.5">Formats</th>
              <th className="px-4 py-2.5">Channels</th>
              <th className="px-4 py-2.5">Status</th>
              <th className="px-4 py-2.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {schedules.map((s) => (
              <tr key={s.id} className="hover:bg-slate-50">
                <td className="px-4 py-2.5 font-medium text-slate-900">{s.name}</td>
                <td className="px-4 py-2.5 capitalize">{s.frequency} · {s.timezone}</td>
                <td className="px-4 py-2.5 uppercase font-mono text-[11px]">{(s.output_formats || []).join(', ')}</td>
                <td className="px-4 py-2.5 text-slate-600">{(s.channels || []).join(', ')}</td>
                <td className="px-4 py-2.5"><StatusBadge status={s.is_active ? s.last_status : 'inactive'} /></td>
                <td className="px-4 py-2.5 text-right space-x-1.5">
                  <button onClick={() => trigger(s.id)} className="btn-secondary text-[11px] px-2 py-1"><Play className="w-3 h-3" /> Run Now</button>
                  <button onClick={async () => { await apiRequest(`/schedules/${s.id}/toggle`, { method: 'POST' }); qc.invalidateQueries({ queryKey: ['schedules'] }); }} className="btn-secondary text-[11px] px-2 py-1">
                    <Power className="w-3 h-3" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
