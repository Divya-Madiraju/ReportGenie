import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Bot, Check, Play } from 'lucide-react';
import { apiRequest } from '../api/client';
import { PageHeader, StatusBadge } from '../components/UI';
import type { Dataset } from '../types';

export const AIAgentsPage: React.FC = () => {
  const qc = useQueryClient();
  const [agentType, setAgentType] = useState('dataset_analyst');
  const [goal, setGoal] = useState('Audit quality, summarize KPIs, and detect outliers.');
  const [dsId, setDsId] = useState<number>(0);
  const [reqApproval, setReqApproval] = useState(true);
  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: tools = [] } = useQuery<any[]>({ queryKey: ['agent-tools'], queryFn: () => apiRequest('/agents/tools') });
  const { data: runs = [] } = useQuery<any[]>({ queryKey: ['agent-runs'], queryFn: () => apiRequest('/agents/runs') });
  const effDs = dsId || datasets[0]?.id || 0;

  const run = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/agents/runs', { method: 'POST', body: JSON.stringify({ agent_type: agentType, dataset_id: effDs, goal, requires_approval: reqApproval }) });
    qc.invalidateQueries({ queryKey: ['agent-runs'] });
  };

  return (
    <div>
      <PageHeader title="AI Agent Studio" subtitle="Bounded, permission-checked multi-step analytics agents with human approval checkpoints and zero paid API keys." />
      <form onSubmit={run} className="panel p-4 mb-5 grid grid-cols-1 md:grid-cols-5 gap-3 items-end">
        <select className="input-ctrl" value={agentType} onChange={(e) => setAgentType(e.target.value)}>
          <option value="dataset_analyst">Dataset Analyst Agent</option>
          <option value="report_builder">Report Builder Agent</option>
          <option value="dashboard_advisor">Dashboard Advisor Agent</option>
        </select>
        <select className="input-ctrl" value={effDs} onChange={(e) => setDsId(Number(e.target.value))}>
          {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <input className="input-ctrl" required value={goal} onChange={(e) => setGoal(e.target.value)} />
        <label className="text-xs flex items-center gap-2 text-slate-700"><input type="checkbox" checked={reqApproval} onChange={(e) => setReqApproval(e.target.checked)} /> Require human approval</label>
        <button type="submit" className="btn-primary"><Play className="w-3.5 h-3.5" /> Run Agent</button>
      </form>
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="panel p-4 lg:col-span-2 space-y-2">
          <h3 className="text-sm font-semibold text-slate-800 flex items-center gap-1.5"><Bot className="w-4 h-4 text-blue-700" /> Execution Runs ({runs.length})</h3>
          {runs.map((r) => (
            <div key={r.id} className="p-3 border border-slate-200 rounded bg-slate-50 text-xs">
              <div className="flex items-center justify-between mb-1">
                <span className="font-semibold text-slate-900">{r.agent_type} · {r.goal}</span>
                <div className="flex items-center gap-2">
                  <StatusBadge status={r.status} />
                  {r.status === 'awaiting_approval' && (
                    <button onClick={async () => { await apiRequest(`/agents/runs/${r.id}/approve`, { method: 'POST' }); qc.invalidateQueries({ queryKey: ['agent-runs'] }); }} className="btn-secondary text-[11px] px-2 py-0.5 text-emerald-700"><Check className="w-3 h-3" /> Approve</button>
                  )}
                </div>
              </div>
              <div className="text-[11px] text-slate-500">Steps: {(r.steps_trace || []).map((s: any) => `${s.tool}(${s.status})`).join(' → ')} · {r.duration_ms}ms</div>
            </div>
          ))}
        </div>
        <div className="panel p-4 space-y-2">
          <h3 className="text-sm font-semibold text-slate-800">Tool Registry ({tools.length})</h3>
          {tools.map((t) => (
            <div key={t.tool} className="p-2.5 bg-slate-50 border border-slate-200 rounded text-xs">
              <div className="font-mono font-semibold text-blue-800">{t.tool}</div>
              <div className="text-[10px] text-slate-400">perm: {t.permission}</div>
              <div className="text-[11px] text-slate-600 mt-0.5">{t.description}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
