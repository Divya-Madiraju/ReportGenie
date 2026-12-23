import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader } from '../components/UI';

export const PrivacyCenterPage: React.FC = () => {
  const qc = useQueryClient();
  const [datasetId, setDatasetId] = useState('');
  const [colName, setColName] = useState('email');
  const [classification, setClassification] = useState('pii');
  const [strategy, setStrategy] = useState('email');
  const [minK, setMinK] = useState(5);
  const [dpOn, setDpOn] = useState(true);
  const [epsilon, setEpsilon] = useState(1.0);
  const [preview, setPreview] = useState<any>(null);

  const { data: datasets = [] } = useQuery<any[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: tags = [] } = useQuery<any[]>({ queryKey: ['priv-tags'], queryFn: () => apiRequest('/privacy/tags') });
  const { data: policies = [] } = useQuery<any[]>({ queryKey: ['priv-policies'], queryFn: () => apiRequest('/privacy/policies') });
  const activeDs = Number(datasetId || datasets[0]?.id || 0);

  const addTag = useMutation({
    mutationFn: () => apiRequest('/privacy/tags', { method: 'POST', body: JSON.stringify({ dataset_id: activeDs, column_name: colName, classification, mask_strategy: strategy }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['priv-tags'] }),
  });

  const savePolicy = useMutation({
    mutationFn: () => apiRequest('/privacy/policies', { method: 'POST', body: JSON.stringify({ dataset_id: activeDs, min_cohort_size: minK, dp_enabled: dpOn, dp_epsilon: epsilon, dp_sensitivity: 1.0 }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['priv-policies'] }),
  });

  const runPreview = useMutation({
    mutationFn: () => apiRequest(`/privacy/preview/${activeDs}?role_name=viewer&limit=10`),
    onSuccess: (res) => setPreview(res),
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Privacy Center"
        subtitle="Sensitive-column classification, masking/pseudonymization, cohort-size suppression, and optional Laplace differential privacy."
      />
      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
        <MetricCard label="Tagged Columns" value={tags.length} />
        <MetricCard label="Privacy Policies" value={policies.length} />
        <MetricCard label="DP Enabled Policies" value={policies.filter((p) => p.dp_enabled).length} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
        <div className="panel p-4 space-y-2.5">
          <div className="font-semibold text-slate-700">Tag Sensitive Column</div>
          <div className="flex flex-wrap gap-2">
            <select value={datasetId} onChange={(e) => setDatasetId(e.target.value)} className="px-2 py-1.5 border border-slate-300 rounded bg-white">
              {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
            <input value={colName} onChange={(e) => setColName(e.target.value)} className="px-2 py-1.5 border border-slate-300 rounded w-32" />
            <select value={classification} onChange={(e) => setClassification(e.target.value)} className="px-2 py-1.5 border border-slate-300 rounded bg-white">
              <option value="pii">PII</option><option value="financial">Financial</option><option value="health">Health</option><option value="confidential">Confidential</option>
            </select>
            <select value={strategy} onChange={(e) => setStrategy(e.target.value)} className="px-2 py-1.5 border border-slate-300 rounded bg-white">
              <option value="partial">Partial</option><option value="redact">Redact</option><option value="hash">Hash</option><option value="email">Email</option>
            </select>
            <button onClick={() => addTag.mutate()} disabled={!activeDs} className="px-3 py-1.5 bg-blue-700 text-white rounded">Save Tag</button>
          </div>
          <DataTable columns={['dataset_id', 'column_name', 'classification', 'mask_strategy']} rows={tags} emptyText="No sensitive columns tagged." maxHeight="180px" />
        </div>

        <div className="panel p-4 space-y-2.5">
          <div className="font-semibold text-slate-700">Cohort & Differential Privacy Policy</div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="flex items-center gap-1">Min Cohort <input type="number" value={minK} onChange={(e) => setMinK(Number(e.target.value))} className="w-16 px-2 py-1 border border-slate-300 rounded" /></label>
            <label className="flex items-center gap-1"><input type="checkbox" checked={dpOn} onChange={(e) => setDpOn(e.target.checked)} /> Laplace DP</label>
            <label className="flex items-center gap-1">ε <input type="number" step="0.1" value={epsilon} onChange={(e) => setEpsilon(Number(e.target.value))} className="w-16 px-2 py-1 border border-slate-300 rounded" /></label>
            <button onClick={() => savePolicy.mutate()} disabled={!activeDs} className="px-3 py-1.5 bg-slate-900 text-white rounded">Save Policy</button>
            <button onClick={() => runPreview.mutate()} disabled={!activeDs} className="px-3 py-1.5 bg-emerald-700 text-white rounded">Preview Masked</button>
          </div>
          <DataTable columns={['dataset_id', 'min_cohort_size', 'dp_enabled', 'dp_epsilon']} rows={policies} emptyText="No privacy policies defined." maxHeight="180px" />
        </div>
      </div>

      {preview && (
        <div className="panel p-4">
          <div className="text-xs font-semibold text-slate-700 mb-2">Masked Preview (effective role: {preview.effective_role})</div>
          <DataTable columns={preview.rows?.[0] ? Object.keys(preview.rows[0]) : []} rows={preview.rows || []} maxHeight="240px" />
        </div>
      )}
    </div>
  );
};
