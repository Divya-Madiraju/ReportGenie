import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { BellRing, Play, Plus, Radio } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, PageHeader } from '../components/UI';
import type { Dataset, ReportDefinition } from '../types';

export const AlertsPresencePage: React.FC = () => {
  const qc = useQueryClient();
  const [ruleName, setRuleName] = useState('Revenue Spike Threshold');
  const [dsId, setDsId] = useState<number>(0);
  const [metric, setMetric] = useState('revenue');
  const [threshold, setThreshold] = useState(1.5);
  const [msg, setMsg] = useState('');

  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: reports = [] } = useQuery<ReportDefinition[]>({ queryKey: ['reports'], queryFn: () => apiRequest('/reports') });
  const { data: rules = [] } = useQuery<any[]>({ queryKey: ['alert-rules-v4'], queryFn: () => apiRequest('/alerts-v4/rules') });
  const { data: events = [] } = useQuery<any[]>({ queryKey: ['alert-events-v4'], queryFn: () => apiRequest('/alerts-v4/events') });

  const repId = reports[0]?.id ? String(reports[0].id) : '1';
  const { data: presence } = useQuery<any>({
    queryKey: ['presence-active', repId],
    queryFn: () => apiRequest(`/presence/active?resource_type=report&resource_id=${repId}`),
  });

  const effDs = dsId || datasets[0]?.id || 0;

  const createRule = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/alerts-v4/rules', {
      method: 'POST',
      body: JSON.stringify({ dataset_id: effDs, name: ruleName, metric_column: metric, method: 'zscore', threshold_score: threshold, severity: 'high' }),
    });
    setMsg(`Created alert rule '${ruleName}'.`);
    qc.invalidateQueries({ queryKey: ['alert-rules-v4'] });
  };

  const evalRule = async (id: number) => {
    const res = await apiRequest(`/alerts-v4/rules/${id}/evaluate`, { method: 'POST' });
    setMsg(res.triggered ? `ALERT TRIGGERED: ${res.anomaly_count} anomalies (max score ${res.max_score}).` : `No threshold breach (max score ${res.max_score}).`);
    qc.invalidateQueries({ queryKey: ['alert-events-v4'] });
  };

  const pingPresence = async () => {
    await apiRequest('/presence/heartbeat', { method: 'POST', body: JSON.stringify({ resource_type: 'report', resource_id: repId, active_section: 'executive_summary' }) });
    qc.invalidateQueries({ queryKey: ['presence-active', repId] });
  };

  return (
    <div>
      <PageHeader
        title="Anomaly Alerts & Live Presence"
        subtitle="Configure statistical anomaly alert thresholds and inspect active collaborators across shared reports."
        actions={<button onClick={pingPresence} className="btn-secondary"><Radio className="w-3.5 h-3.5 text-emerald-700" /> Broadcast Presence</button>}
      />
      {msg && <div className="mb-4 px-3 py-2 text-xs bg-amber-50 text-amber-800 border border-amber-200 rounded">{msg}</div>}

      <form onSubmit={createRule} className="panel p-4 mb-5 grid grid-cols-1 md:grid-cols-5 gap-3 items-end">
        <input className="input-ctrl" required value={ruleName} onChange={(e) => setRuleName(e.target.value)} placeholder="Alert rule name" />
        <select className="input-ctrl" value={effDs} onChange={(e) => setDsId(Number(e.target.value))}>
          {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <input className="input-ctrl" value={metric} onChange={(e) => setMetric(e.target.value)} placeholder="Metric column" />
        <input className="input-ctrl" type="number" step="0.1" value={threshold} onChange={(e) => setThreshold(Number(e.target.value))} />
        <button type="submit" className="btn-primary"><Plus className="w-3.5 h-3.5" /> Add Alert Rule</button>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-5">
        <div className="panel p-4 lg:col-span-2">
          <h3 className="text-sm font-semibold text-slate-800 mb-2 flex items-center gap-1.5"><BellRing className="w-4 h-4 text-blue-700" /> Threshold Rules ({rules.length})</h3>
          <div className="space-y-2">
            {rules.map((r) => (
              <div key={r.id} className="flex items-center justify-between text-xs p-2.5 bg-slate-50 border border-slate-200 rounded">
                <div>
                  <span className="font-semibold text-slate-900">{r.name}</span>
                  <span className="text-slate-500 ml-2">{r.metric_column} ({r.method} ≥ {r.threshold_score})</span>
                </div>
                <button onClick={() => evalRule(r.id)} className="btn-secondary text-[11px] px-2 py-1"><Play className="w-3 h-3" /> Evaluate</button>
              </div>
            ))}
          </div>
        </div>
        <div className="panel p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-2">Active Presence (Report #{repId})</h3>
          <DataTable columns={['user_name', 'user_email', 'active_section']} rows={presence?.active_users || []} emptyText="No active sessions — click Broadcast Presence." />
        </div>
      </div>

      <div className="panel p-4">
        <h3 className="text-sm font-semibold text-slate-800 mb-2">Triggered Alert History ({events.length})</h3>
        <DataTable columns={['id', 'rule_id', 'anomaly_count', 'max_score', 'severity', 'summary', 'created_at']} rows={events} emptyText="No alert breaches recorded yet." />
      </div>
    </div>
  );
};
