import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Bell, Play, Plus } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, PageHeader, StatusBadge } from '../components/UI';

export const AutomationPage: React.FC = () => {
  const qc = useQueryClient();
  const [name, setName] = useState('');
  const [trigger, setTrigger] = useState('anomaly_detected');
  const [action, setAction] = useState('notify_team');
  const [msg, setMsg] = useState('');

  const { data: rules = [] } = useQuery<any[]>({ queryKey: ['auto-rules'], queryFn: () => apiRequest('/automation/rules') });
  const { data: logs = [] } = useQuery<any[]>({ queryKey: ['auto-logs'], queryFn: () => apiRequest('/automation/logs') });
  const { data: notifs = [] } = useQuery<any[]>({ queryKey: ['notifications'], queryFn: () => apiRequest('/automation/notifications') });

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/automation/rules', { method: 'POST', body: JSON.stringify({ name, trigger_type: trigger, action_type: action }) });
    setName('');
    qc.invalidateQueries({ queryKey: ['auto-rules'] });
  };

  const runRule = async (id: number) => {
    const res = await apiRequest(`/automation/rules/${id}/trigger`, { method: 'POST' });
    setMsg(res.message);
    qc.invalidateQueries({ queryKey: ['auto-logs'] });
    qc.invalidateQueries({ queryKey: ['notifications'] });
  };

  return (
    <div>
      <PageHeader
        title="Automation Engine & Notifications"
        subtitle="Automate KPI alerts, failed-ingestion notifications, approval reminders, and conditional report execution."
      />
      {msg && <div className="mb-4 px-3 py-2 text-xs bg-blue-50 text-blue-800 border border-blue-200 rounded">{msg}</div>}

      <form onSubmit={create} className="panel p-4 mb-5 grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
        <input className="input-ctrl" required value={name} onChange={(e) => setName(e.target.value)} placeholder="Automation rule name" />
        <select className="input-ctrl" value={trigger} onChange={(e) => setTrigger(e.target.value)}>
          <option value="anomaly_detected">Anomaly Detected</option>
          <option value="quality_drop">Data Quality Drop</option>
          <option value="ingestion_failed">Ingestion Failed</option>
          <option value="kpi_threshold">KPI Threshold Crossed</option>
          <option value="approval_pending">Approval Reminder</option>
        </select>
        <select className="input-ctrl" value={action} onChange={(e) => setAction(e.target.value)}>
          <option value="notify_team">Send In-App Notification</option>
          <option value="generate_report">Generate Report</option>
          <option value="send_webhook">Dispatch Webhook</option>
        </select>
        <button type="submit" className="btn-primary"><Plus className="w-3.5 h-3.5" /> Create Rule</button>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-5">
        <div className="panel overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 text-sm font-semibold text-slate-800">Active Rules ({rules.length})</div>
          <table className="w-full text-left text-xs border-collapse">
            <tbody className="divide-y divide-slate-100">
              {rules.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-2.5">
                    <div className="font-medium text-slate-900">{r.name}</div>
                    <div className="text-[11px] text-slate-500">{r.trigger_type} → {r.action_type}</div>
                  </td>
                  <td className="px-4 py-2.5"><StatusBadge status={r.is_enabled ? 'active' : 'inactive'} /></td>
                  <td className="px-4 py-2.5 text-right">
                    <button onClick={() => runRule(r.id)} className="btn-secondary text-[11px] px-2 py-1"><Play className="w-3 h-3" /> Test</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="panel p-4">
          <div className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-1.5"><Bell className="w-4 h-4 text-blue-700" /> Recent Notifications ({notifs.length})</div>
          <div className="space-y-2 max-h-64 overflow-auto">
            {notifs.map((n) => (
              <div key={n.id} className="p-2.5 border border-slate-200 rounded bg-slate-50 text-xs">
                <div className="flex items-center justify-between"><span className="font-semibold text-slate-900">{n.title}</span><StatusBadge status={n.severity} /></div>
                <p className="text-[11px] text-slate-600 mt-0.5">{n.message}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="panel p-4">
        <h3 className="text-sm font-semibold text-slate-800 mb-3">Automation Execution Logs</h3>
        <DataTable columns={['id', 'rule_id', 'status', 'message', 'created_at']} rows={logs} emptyText="No automation executions logged yet." />
      </div>
    </div>
  );
};
