import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader, StatusBadge } from '../components/UI';

export const DataContractsPage: React.FC = () => {
  const qc = useQueryClient();
  const [datasetId, setDatasetId] = useState('');
  const [name, setName] = useState('Financial Core SLA Contract');
  const [colName, setColName] = useState('revenue');
  const [colType, setColType] = useState('number');
  const [nullable, setNullable] = useState(false);
  const [unique, setUnique] = useState(false);
  const [valResult, setValResult] = useState<any>(null);

  const { data: datasets = [] } = useQuery<any[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: contracts = [], isLoading } = useQuery<any[]>({ queryKey: ['v8-contracts'], queryFn: () => apiRequest('/contracts') });

  const create = useMutation({
    mutationFn: () =>
      apiRequest('/contracts', {
        method: 'POST',
        body: JSON.stringify({
          dataset_id: Number(datasetId || datasets[0]?.id),
          name,
          schema_rules: [{ column: colName, type: colType, nullable, unique }],
          sla_freshness_hours: 24,
        }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['v8-contracts'] }),
  });

  const validate = useMutation({
    mutationFn: (id: number) => apiRequest(`/contracts/${id}/validate`, { method: 'POST' }),
    onSuccess: (res) => setValResult(res),
  });

  const approve = useMutation({
    mutationFn: (id: number) => apiRequest(`/contracts/${id}/approve`, { method: 'POST', body: JSON.stringify({ decision: 'approve' }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['v8-contracts'] }),
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Data Contracts"
        subtitle="Versioned schema, nullability, uniqueness, and SLA contracts with breaking-change detection and governance approval."
      />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <MetricCard label="Total Contracts" value={contracts.length} />
        <MetricCard label="Published" value={contracts.filter((c) => c.status === 'published').length} />
        <MetricCard label="Pending Approval" value={contracts.filter((c) => c.status === 'pending_approval').length} />
        <MetricCard label="Breaking Changes" value={contracts.filter((c) => c.has_breaking_change).length} />
      </div>

      <div className="panel p-4 flex flex-wrap items-center gap-2 text-xs">
        <select value={datasetId} onChange={(e) => setDatasetId(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white">
          {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <input value={name} onChange={(e) => setName(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded w-56" placeholder="Contract name" />
        <input value={colName} onChange={(e) => setColName(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded w-32" placeholder="Column" />
        <select value={colType} onChange={(e) => setColType(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white">
          <option value="number">number</option><option value="string">string</option><option value="boolean">boolean</option><option value="any">any</option>
        </select>
        <label className="flex items-center gap-1"><input type="checkbox" checked={nullable} onChange={(e) => setNullable(e.target.checked)} /> Nullable</label>
        <label className="flex items-center gap-1"><input type="checkbox" checked={unique} onChange={(e) => setUnique(e.target.checked)} /> Unique</label>
        <button onClick={() => create.mutate()} disabled={!datasets.length || create.isPending} className="px-4 py-1.5 bg-blue-700 text-white rounded font-medium disabled:opacity-50">
          Create Version
        </button>
      </div>
      {create.isError && <div className="text-xs text-rose-700">{(create.error as Error).message}</div>}

      {valResult && (
        <div className={`p-3 rounded border text-xs ${valResult.passed ? 'bg-emerald-50 border-emerald-200 text-emerald-900' : 'bg-rose-50 border-rose-200 text-rose-900'}`}>
          <strong>Validation {valResult.passed ? 'PASSED' : 'FAILED'}</strong> — Checked {valResult.rows_checked} rows, {valResult.violation_count} violation(s).
          {(valResult.violations || []).length > 0 && (
            <div className="mt-1">{valResult.violations.map((v: any, i: number) => <span key={i} className="mr-3">[{v.column}: {v.rule} ×{v.count}]</span>)}</div>
          )}
        </div>
      )}

      <div className="panel p-4 space-y-3">
        <div className="text-xs font-semibold text-slate-700">Contract Versions</div>
        {isLoading ? <div className="text-xs text-slate-400">Loading contracts...</div> : (
          <div className="space-y-2">
            {contracts.map((c) => (
              <div key={c.id} className="p-3 border border-slate-200 rounded flex flex-wrap items-center justify-between gap-2 text-xs">
                <div>
                  <span className="font-semibold text-slate-900">{c.name}</span> <span className="text-slate-500">v{c.version} (DS #{c.dataset_id})</span>
                  {c.has_breaking_change && <div className="text-rose-700 text-[11px]">Breaking: {c.breaking_summary}</div>}
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={c.status} />
                  <button onClick={() => validate.mutate(c.id)} className="px-2.5 py-1 bg-slate-900 text-white rounded">Validate</button>
                  {c.status !== 'published' && (
                    <button onClick={() => approve.mutate(c.id)} className="px-2.5 py-1 bg-emerald-700 text-white rounded">Approve & Publish</button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
        <DataTable columns={['id', 'name', 'version', 'status', 'owner_email', 'sla_freshness_hours']} rows={contracts} emptyText="No contracts defined yet." />
      </div>
    </div>
  );
};
