import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Database, Layers, Play, Plus } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, PageHeader, StatusBadge } from '../components/UI';
import type { Dataset } from '../types';

export const WarehousePage: React.FC = () => {
  const qc = useQueryClient();
  const [name, setName] = useState('');
  const [schemaType, setSchemaType] = useState('star');
  const [msg, setMsg] = useState('');

  const { data: schemas = [] } = useQuery<any[]>({ queryKey: ['wh-schemas'], queryFn: () => apiRequest('/warehouse/schemas') });
  const { data: marts = [] } = useQuery<any[]>({ queryKey: ['wh-marts'], queryFn: () => apiRequest('/warehouse/marts') });
  const { data: logs = [] } = useQuery<any[]>({ queryKey: ['wh-logs'], queryFn: () => apiRequest('/warehouse/load-logs') });
  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });

  const createSchema = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiRequest('/warehouse/schemas', {
      method: 'POST',
      body: JSON.stringify({ name, schema_type: schemaType, description: `${schemaType} warehouse model` }),
    });
    if (datasets[0]) {
      await apiRequest(`/warehouse/schemas/${res.id}/dimensions`, {
        method: 'POST',
        body: JSON.stringify({ name: 'dim_department', source_dataset_id: datasets[0].id, natural_key: 'department', attributes: ['department'], scd_type: 2 }),
      });
      await apiRequest(`/warehouse/schemas/${res.id}/facts`, {
        method: 'POST',
        body: JSON.stringify({ name: 'fact_metrics', source_dataset_id: datasets[0].id, measures: ['revenue', 'profit'], dimension_keys: ['department', 'period'] }),
      });
    }
    setName('');
    setMsg(`Created ${schemaType} warehouse '${name}' with starter dimension & fact tables.`);
    qc.invalidateQueries({ queryKey: ['wh-schemas'] });
  };

  return (
    <div>
      <PageHeader
        title="Enterprise Data Warehouse"
        subtitle="Star & Snowflake schemas, Slowly Changing Dimensions (SCD Type 1/2), fact tables, data marts, and index optimization hints."
      />
      {msg && <div className="mb-4 px-3 py-2 text-xs bg-emerald-50 text-emerald-800 border border-emerald-200 rounded">{msg}</div>}

      <form onSubmit={createSchema} className="panel p-4 mb-5 grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
        <div className="md:col-span-2">
          <label className="block text-[11px] font-medium text-slate-600 mb-1">Warehouse Schema Name</label>
          <input className="input-ctrl" required value={name} onChange={(e) => setName(e.target.value)} placeholder="Enterprise Financial DW" />
        </div>
        <div>
          <label className="block text-[11px] font-medium text-slate-600 mb-1">Architecture</label>
          <select className="input-ctrl" value={schemaType} onChange={(e) => setSchemaType(e.target.value)}>
            <option value="star">Star Schema</option>
            <option value="snowflake">Snowflake Schema</option>
          </select>
        </div>
        <button type="submit" className="btn-primary"><Plus className="w-3.5 h-3.5" /> Create Schema</button>
      </form>

      <div className="space-y-4 mb-5">
        {schemas.map((w) => (
          <div key={w.id} className="panel p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Database className="w-4 h-4 text-blue-700" />
                <span className="text-sm font-semibold text-slate-900">{w.name}</span>
                <StatusBadge status={w.schema_type} />
              </div>
              <span className="text-[11px] text-slate-500">Refresh cron: {w.refresh_cron}</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div className="bg-slate-50 p-3 rounded border border-slate-200">
                <div className="text-xs font-semibold text-slate-700 mb-2 flex items-center gap-1"><Layers className="w-3.5 h-3.5" /> Dimensions ({w.dimensions.length})</div>
                {w.dimensions.map((d: any) => (
                  <div key={d.id} className="flex items-center justify-between text-xs py-1 border-b border-slate-200 last:border-0">
                    <span>{d.name} <span className="text-slate-400">(SCD-{d.scd_type}, {d.row_count} rows)</span></span>
                    <button
                      onClick={async () => {
                        const r = await apiRequest(`/warehouse/dimensions/${d.id}/load`, { method: 'POST' });
                        setMsg(`Loaded ${d.name}: +${r.inserted} inserted, ${r.updated} versioned.`);
                        qc.invalidateQueries({ queryKey: ['wh-schemas'] });
                        qc.invalidateQueries({ queryKey: ['wh-logs'] });
                      }}
                      className="btn-secondary text-[11px] px-2 py-0.5"
                    >
                      <Play className="w-3 h-3" /> Load
                    </button>
                  </div>
                ))}
              </div>
              <div className="bg-slate-50 p-3 rounded border border-slate-200">
                <div className="text-xs font-semibold text-slate-700 mb-2">Fact Tables ({w.facts.length})</div>
                {w.facts.map((f: any) => (
                  <div key={f.id} className="flex items-center justify-between text-xs py-1 border-b border-slate-200 last:border-0">
                    <span>{f.name} <span className="text-slate-400">({f.row_count} rows)</span></span>
                    <button
                      onClick={async () => {
                        const r = await apiRequest(`/warehouse/facts/${f.id}/load?mode=incremental`, { method: 'POST' });
                        setMsg(`Fact ${f.name} loaded (+${r.inserted} rows). Index hints generated.`);
                        qc.invalidateQueries({ queryKey: ['wh-schemas'] });
                        qc.invalidateQueries({ queryKey: ['wh-logs'] });
                      }}
                      className="btn-secondary text-[11px] px-2 py-0.5"
                    >
                      <Play className="w-3 h-3" /> Load
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="panel p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-3">Data Marts ({marts.length})</h3>
          <DataTable columns={['id', 'name', 'domain', 'row_count']} rows={marts} emptyText="No data marts materialized yet." />
        </div>
        <div className="panel p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-3">Warehouse Load History</h3>
          <DataTable columns={['target_name', 'load_mode', 'rows_inserted', 'rows_updated', 'duration_ms', 'status']} rows={logs} emptyText="No warehouse loads yet." />
        </div>
      </div>
    </div>
  );
};
