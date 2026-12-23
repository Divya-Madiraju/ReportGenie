import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { MetricCard, PageHeader, StatusBadge } from '../components/UI';

export const AIWorkflowsPage: React.FC = () => {
  const qc = useQueryClient();
  const [name, setName] = useState('Revenue Anomaly Escalation');
  const [templateType, setTemplateType] = useState('anomaly_escalation');
  const [triggerType, setTriggerType] = useState('anomaly');
  const [hint, setHint] = useState('');

  const { data: templates = [] } = useQuery<any[]>({ queryKey: ['ai-wf-templates'], queryFn: () => apiRequest('/ai-workflows/templates') });
  const { data: blueprints = [] } = useQuery<any[]>({ queryKey: ['ai-wf-blueprints'], queryFn: () => apiRequest('/ai-workflows/blueprints') });

  const create = useMutation({
    mutationFn: () =>
      apiRequest('/ai-workflows/blueprints', {
        method: 'POST',
        body: JSON.stringify({ name, template_type: templateType, trigger_type: triggerType, requires_approval: true, prompt_hint: hint }),
      }),
    onSuccess: () => {
      setHint('');
      qc.invalidateQueries({ queryKey: ['ai-wf-blueprints'] });
    },
  });

  const approve = useMutation({
    mutationFn: (id: number) => apiRequest(`/ai-workflows/blueprints/${id}/approve`, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['ai-wf-blueprints'] }),
  });

  const execute = useMutation({
    mutationFn: (id: number) => apiRequest(`/ai-workflows/blueprints/${id}/execute`, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['ai-wf-blueprints'] }),
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="AI Process Automation"
        subtitle="AI-assisted workflow blueprints with reusable templates, conditional triggers, human approval gates, and execution analytics."
      />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <MetricCard label="Templates" value={templates.length} />
        <MetricCard label="Blueprints" value={blueprints.length} />
        <MetricCard label="Active" value={blueprints.filter((b) => b.status === 'active').length} />
        <MetricCard label="Total Executions" value={blueprints.reduce((s, b) => s + (b.run_count || 0), 0)} />
      </div>

      <div className="panel p-4 flex flex-wrap gap-2 text-xs">
        <input value={name} onChange={(e) => setName(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded w-56" />
        <select value={templateType} onChange={(e) => setTemplateType(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white">
          {templates.map((t) => <option key={t.template_type} value={t.template_type}>{t.template_type}</option>)}
        </select>
        <select value={triggerType} onChange={(e) => setTriggerType(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white">
          <option value="anomaly">Anomaly</option>
          <option value="schedule">Schedule</option>
          <option value="quality_drop">Quality Drop</option>
          <option value="manual">Manual</option>
        </select>
        <input value={hint} onChange={(e) => setHint(e.target.value)} placeholder="Intent hint (optional)..." className="flex-1 min-w-[180px] px-2.5 py-1.5 border border-slate-300 rounded" />
        <button onClick={() => create.mutate()} className="px-4 py-1.5 bg-blue-700 text-white rounded font-medium">Create Blueprint</button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {blueprints.map((bp) => (
          <div key={bp.id} className="panel p-4 space-y-2 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-slate-900">{bp.name}</span>
              <StatusBadge status={bp.status} />
            </div>
            <div className="text-slate-500">Trigger: {bp.trigger_type} | Runs: {bp.run_count} | Last: {bp.last_status}</div>
            <div className="flex flex-wrap gap-1.5">
              {(bp.steps || []).map((s: any, idx: number) => (
                <span key={idx} className="px-2 py-0.5 bg-slate-100 border border-slate-200 rounded">{idx + 1}. {s.name}</span>
              ))}
            </div>
            <div className="flex gap-2 pt-1">
              {bp.status !== 'active' && (
                <button onClick={() => approve.mutate(bp.id)} className="px-3 py-1 bg-emerald-700 text-white rounded">Approve Gate</button>
              )}
              <button onClick={() => execute.mutate(bp.id)} disabled={bp.status !== 'active'} className="px-3 py-1 bg-slate-900 text-white rounded disabled:opacity-40">
                Execute
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
