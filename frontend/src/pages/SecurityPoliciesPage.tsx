import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Eye, Plus, Shield } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, PageHeader } from '../components/UI';
import type { Dataset } from '../types';

export const SecurityPoliciesPage: React.FC = () => {
  const qc = useQueryClient();
  const [dsId, setDsId] = useState<number>(0);
  const [role, setRole] = useState('viewer');
  const [col, setCol] = useState('revenue');
  const [mask, setMask] = useState('partial');
  const [preview, setPreview] = useState<any>(null);

  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: rls = [] } = useQuery<any[]>({ queryKey: ['sec-rls'], queryFn: () => apiRequest('/security-policies/rls') });
  const { data: colPerms = [] } = useQuery<any[]>({ queryKey: ['sec-cols'], queryFn: () => apiRequest('/security-policies/columns') });
  const { data: retention = [] } = useQuery<any[]>({ queryKey: ['sec-ret'], queryFn: () => apiRequest('/security-policies/retention') });
  const activeDs = dsId || datasets[0]?.id || 0;

  return (
    <div>
      <PageHeader
        title="Security Policies: RLS, Masking & Retention"
        subtitle="Enforce row-level filters, column-level permissions, PII data masking, and retention lifecycle policies."
        actions={
          <select className="input-ctrl w-56" value={activeDs} onChange={(e) => setDsId(Number(e.target.value))}>
            {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        }
      />

      <div className="panel p-4 mb-5 flex flex-wrap gap-3 items-end">
        <div>
          <label className="block text-[11px] text-slate-600 mb-1">Role</label>
          <select className="input-ctrl w-36" value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="viewer">viewer</option>
            <option value="data_analyst">data_analyst</option>
            <option value="business_manager">business_manager</option>
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-slate-600 mb-1">Column to Mask</label>
          <input className="input-ctrl w-36" value={col} onChange={(e) => setCol(e.target.value)} />
        </div>
        <div>
          <label className="block text-[11px] text-slate-600 mb-1">Strategy</label>
          <select className="input-ctrl w-32" value={mask} onChange={(e) => setMask(e.target.value)}>
            <option value="partial">Partial</option>
            <option value="redact">Redact</option>
            <option value="hash">SHA-256 Hash</option>
            <option value="email">Email Mask</option>
          </select>
        </div>
        <button
          onClick={async () => {
            await apiRequest('/security-policies/columns', { method: 'POST', body: JSON.stringify({ dataset_id: activeDs, role_name: role, column_name: col, access_mode: 'mask', mask_strategy: mask }) });
            qc.invalidateQueries({ queryKey: ['sec-cols'] });
          }}
          className="btn-primary"
        >
          <Plus className="w-3.5 h-3.5" /> Add Mask Rule
        </button>
        <button onClick={async () => setPreview(await apiRequest(`/security-policies/preview/${activeDs}?role_name=${role}`))} className="btn-secondary">
          <Eye className="w-3.5 h-3.5" /> Preview as {role}
        </button>
      </div>

      {preview && (
        <div className="panel p-4 mb-5">
          <div className="text-sm font-semibold text-slate-800 mb-2">Role Preview: {preview.role} ({preview.visible_rows}/{preview.input_rows} rows visible)</div>
          <DataTable columns={preview.preview[0] ? Object.keys(preview.preview[0]) : []} rows={preview.preview} maxHeight="240px" />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="panel p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-2 flex items-center gap-1.5"><Shield className="w-4 h-4 text-blue-700" /> Row-Level Policies ({rls.length})</h3>
          <DataTable columns={['name', 'role_name', 'column_name', 'filter_value']} rows={rls} emptyText="No RLS rules configured." />
        </div>
        <div className="panel p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-2">Column Mask Rules ({colPerms.length})</h3>
          <DataTable columns={['role_name', 'column_name', 'access_mode', 'mask_strategy']} rows={colPerms} emptyText="No mask rules configured." />
        </div>
        <div className="panel p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-2">Data Retention ({retention.length})</h3>
          <DataTable columns={['resource_type', 'retain_days', 'action']} rows={retention} emptyText="No retention rules yet." />
        </div>
      </div>
    </div>
  );
};
