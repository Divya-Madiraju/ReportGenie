import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, ShieldCheck, Upload } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader, StatusBadge } from '../components/UI';
import type { Dataset } from '../types';

export const DatasetsQualityPage: React.FC = () => {
  const qc = useQueryClient();
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [ruleName, setRuleName] = useState('');
  const [ruleType, setRuleType] = useState('not_null');
  const [ruleCol, setRuleCol] = useState('');
  const [qcResult, setQcResult] = useState<any>(null);

  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const activeId = selectedId ?? datasets[0]?.id;

  const { data: detail } = useQuery<Dataset>({
    queryKey: ['dataset-detail', activeId],
    queryFn: () => apiRequest(`/datasets/${activeId}`),
    enabled: !!activeId,
  });

  const { data: recordsResp } = useQuery<{ records: Record<string, any>[]; total: number }>({
    queryKey: ['dataset-records', activeId],
    queryFn: () => apiRequest(`/datasets/${activeId}/records?page=1&page_size=40`),
    enabled: !!activeId,
  });

  const { data: profile } = useQuery<any>({
    queryKey: ['quality-profile', activeId],
    queryFn: () => apiRequest(`/quality/datasets/${activeId}/profile`),
    enabled: !!activeId,
  });

  const { data: rules = [] } = useQuery<any[]>({
    queryKey: ['quality-rules', activeId],
    queryFn: () => apiRequest(`/quality/rules?dataset_id=${activeId}`),
    enabled: !!activeId,
  });

  const uploadDataset = async (file: File) => {
    const fd = new FormData();
    fd.append('name', file.name.replace(/\.(csv|json)$/i, ''));
    fd.append('category', 'uploaded');
    fd.append('file', file);
    const created = await apiRequest<Dataset>('/datasets/upload', { method: 'POST', body: fd });
    qc.invalidateQueries({ queryKey: ['datasets'] });
    setSelectedId(created.id);
  };

  const addRule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeId) return;
    await apiRequest('/quality/rules', {
      method: 'POST',
      body: JSON.stringify({ dataset_id: activeId, name: ruleName, rule_type: ruleType, column_name: ruleCol, severity: 'high' }),
    });
    setRuleName('');
    qc.invalidateQueries({ queryKey: ['quality-rules', activeId] });
  };

  const runChecks = async () => {
    if (!activeId) return;
    const res = await apiRequest(`/quality/datasets/${activeId}/run`, { method: 'POST' });
    setQcResult(res);
    qc.invalidateQueries({ queryKey: ['datasets'] });
  };

  const cols = detail?.schema?.map((s) => s.name) || (recordsResp?.records?.[0] ? Object.keys(recordsResp.records[0]) : []);

  return (
    <div>
      <PageHeader
        title="Datasets & Data Quality"
        subtitle="Explore versioned datasets, inspect inferred schemas, configure quality rules, and track quality dimensions."
        actions={
          <label className="btn-primary cursor-pointer">
            <Upload className="w-3.5 h-3.5" /> Upload CSV/JSON
            <input type="file" accept=".csv,.json" className="hidden" onChange={(e) => e.target.files?.[0] && uploadDataset(e.target.files[0])} />
          </label>
        }
      />

      <div className="grid grid-cols-12 gap-4">
        <div className="col-span-12 lg:col-span-3 space-y-2">
          {datasets.map((d) => (
            <button
              key={d.id}
              onClick={() => { setSelectedId(d.id); setQcResult(null); }}
              className={`w-full text-left panel p-3 transition-colors ${d.id === activeId ? 'border-blue-600 ring-1 ring-blue-600 bg-blue-50/30' : 'hover:bg-slate-50'}`}
            >
              <div className="text-xs font-semibold text-slate-900 truncate">{d.name}</div>
              <div className="mt-1 flex items-center justify-between text-[11px] text-slate-500">
                <span className="tabular-nums">{d.row_count} rows · v{d.current_version}</span>
                <span className="font-medium text-emerald-700 tabular-nums">{d.quality_score}%</span>
              </div>
            </button>
          ))}
        </div>

        <div className="col-span-12 lg:col-span-9 space-y-4">
          {profile && (
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
              <MetricCard label="Overall Quality" value={`${profile.overall_score}%`} />
              <MetricCard label="Completeness" value={`${profile.dimensions.completeness}%`} />
              <MetricCard label="Uniqueness" value={`${profile.dimensions.uniqueness}%`} />
              <MetricCard label="Validity" value={`${profile.dimensions.validity}%`} />
              <MetricCard label="Freshness" value={`${profile.dimensions.freshness}%`} />
            </div>
          )}

          <div className="panel p-4">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-semibold text-slate-800">{detail?.name} — Records Preview ({recordsResp?.total ?? 0})</h3>
              <button onClick={runChecks} className="btn-secondary text-xs">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-700" /> Run Quality Rules
              </button>
            </div>
            <DataTable columns={cols} rows={recordsResp?.records || []} maxHeight="300px" />
          </div>

          <div className="panel p-4 space-y-3">
            <h3 className="text-sm font-semibold text-slate-800">Quality Rules ({rules.length})</h3>
            <form onSubmit={addRule} className="grid grid-cols-1 md:grid-cols-4 gap-2">
              <input className="input-ctrl" required placeholder="Rule name" value={ruleName} onChange={(e) => setRuleName(e.target.value)} />
              <select className="input-ctrl" value={ruleType} onChange={(e) => setRuleType(e.target.value)}>
                <option value="not_null">Not Null</option>
                <option value="unique">Unique</option>
                <option value="range">Numeric Range</option>
                <option value="drift_check">Data Drift Check</option>
              </select>
              <select className="input-ctrl" value={ruleCol} onChange={(e) => setRuleCol(e.target.value)}>
                <option value="">Select column...</option>
                {cols.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
              <button type="submit" className="btn-primary"><CheckCircle2 className="w-3.5 h-3.5" /> Add Rule</button>
            </form>
            {qcResult?.rule_results?.length > 0 && (
              <div className="space-y-1.5 pt-2">
                {qcResult.rule_results.map((r: any) => (
                  <div key={r.rule_id} className="flex items-center justify-between text-xs px-3 py-2 bg-slate-50 rounded border border-slate-200">
                    <span className="font-medium">{r.name}</span>
                    <div className="flex items-center gap-3">
                      <span className="tabular-nums text-slate-600">{r.score}% ({r.failing_records} failing)</span>
                      <StatusBadge status={r.passed ? 'passed' : 'failed'} />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
