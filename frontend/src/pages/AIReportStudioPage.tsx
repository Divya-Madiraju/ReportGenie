import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, RefreshCw, Sparkles } from 'lucide-react';
import { apiRequest, getStoredToken } from '../api/client';
import { MetricCard, PageHeader, StatusBadge } from '../components/UI';
import type { Dataset } from '../types';

export const AIReportStudioPage: React.FC = () => {
  const qc = useQueryClient();
  const [title, setTitle] = useState('Executive Performance Brief');
  const [prompt, setPrompt] = useState('Summarize revenue trends, key risks, and actionable recommendations for leadership.');
  const [dsId, setDsId] = useState<number>(0);
  const [provider, setProvider] = useState('local_deterministic');
  const [activeDraft, setActiveDraft] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: providers = [] } = useQuery<any[]>({ queryKey: ['ai-providers'], queryFn: () => apiRequest('/ai-studio/providers') });
  const { data: drafts = [] } = useQuery<any[]>({ queryKey: ['ai-drafts'], queryFn: () => apiRequest('/ai-studio/drafts') });

  const effDs = dsId || datasets[0]?.id || 0;

  const generate = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr('');
    setBusy(true);
    try {
      const created = await apiRequest('/ai-studio/drafts', {
        method: 'POST',
        body: JSON.stringify({ dataset_id: effDs, title, prompt, provider }),
      });
      setActiveDraft(created);
      qc.invalidateQueries({ queryKey: ['ai-drafts'] });
    } catch (ex: any) {
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  };

  const regenerate = async () => {
    if (!activeDraft) return;
    setBusy(true);
    try {
      const upd = await apiRequest(`/ai-studio/drafts/${activeDraft.id}/regenerate`, {
        method: 'POST',
        body: JSON.stringify({ prompt, provider }),
      });
      setActiveDraft(upd);
      qc.invalidateQueries({ queryKey: ['ai-drafts'] });
    } finally {
      setBusy(false);
    }
  };

  const exportDraft = async (fmt: string) => {
    if (!activeDraft) return;
    const token = getStoredToken();
    const res = await fetch(`/api/v1/ai-studio/drafts/${activeDraft.id}/export?output_format=${fmt}`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${activeDraft.title.replace(/\s+/g, '_')}_v${activeDraft.version}.${fmt}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  const shown = activeDraft || drafts[0];

  return (
    <div>
      <PageHeader
        title="AI Report Studio"
        subtitle="Prompt-driven structured reports with KPI interpretations, risk insights, recommendations, versioning, and PDF/XLSX/CSV/HTML export."
      />
      {err && <div className="mb-4 px-3 py-2 text-xs bg-rose-50 text-rose-700 border border-rose-200 rounded">{err}</div>}

      <form onSubmit={generate} className="panel p-4 mb-5 space-y-3">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label className="block text-[11px] text-slate-600 mb-1">Report Title</label>
            <input className="input-ctrl" required value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <div>
            <label className="block text-[11px] text-slate-600 mb-1">Dataset</label>
            <select className="input-ctrl" value={effDs} onChange={(e) => setDsId(Number(e.target.value))}>
              {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-[11px] text-slate-600 mb-1">AI Provider (auto-fallback if no key)</label>
            <select className="input-ctrl" value={provider} onChange={(e) => setProvider(e.target.value)}>
              {providers.map((p) => (
                <option key={p.id} value={p.id}>{p.name}{p.configured ? ' (ready)' : ' (fallback)'}</option>
              ))}
            </select>
          </div>
        </div>
        <textarea className="input-ctrl h-20" required value={prompt} onChange={(e) => setPrompt(e.target.value)} />
        <div className="flex flex-wrap gap-2">
          <button type="submit" disabled={busy} className="btn-primary"><Sparkles className="w-3.5 h-3.5" /> Generate Report</button>
          {shown && (
            <>
              <button type="button" onClick={regenerate} disabled={busy} className="btn-secondary"><RefreshCw className="w-3.5 h-3.5" /> Regenerate v{shown.version + 1}</button>
              {['pdf', 'xlsx', 'csv', 'html'].map((f) => (
                <button key={f} type="button" onClick={() => exportDraft(f)} className="btn-secondary uppercase text-xs"><Download className="w-3 h-3" /> {f}</button>
              ))}
            </>
          )}
        </div>
      </form>

      <div className="grid grid-cols-12 gap-4">
        <div className="col-span-12 lg:col-span-3 space-y-2">
          {drafts.map((d) => (
            <button key={d.id} onClick={() => setActiveDraft(d)} className={`w-full text-left panel p-3 ${shown?.id === d.id ? 'border-blue-600 ring-1 ring-blue-600' : ''}`}>
              <div className="text-xs font-semibold text-slate-900 truncate">{d.title}</div>
              <div className="text-[11px] text-slate-500 mt-1 flex items-center justify-between">
                <span>v{d.version}</span>
                <StatusBadge status={d.provider} />
              </div>
            </button>
          ))}
        </div>

        <div className="col-span-12 lg:col-span-9 space-y-4">
          {shown ? (
            <>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                {(shown.kpis || []).slice(0, 4).map((k: any, i: number) => (
                  <MetricCard key={i} label={k.label} value={k.value} delta={k.period_change_pct} hint={`Avg ${k.mean}`} />
                ))}
              </div>
              <div className="panel p-5 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-200 pb-2">
                  <h2 className="text-sm font-semibold text-slate-900">{shown.title} (v{shown.version})</h2>
                  <span className="text-[11px] text-slate-500">Provider: {shown.provider}</span>
                </div>
                {(shown.sections || []).map((s: any, i: number) => (
                  <div key={i}>
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-blue-800 mb-1">{s.heading}</h3>
                    <p className="text-xs text-slate-700 leading-relaxed">{s.content}</p>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <div className="panel p-10 text-center text-xs text-slate-400">Generate your first AI report draft above.</div>
          )}
        </div>
      </div>
    </div>
  );
};
