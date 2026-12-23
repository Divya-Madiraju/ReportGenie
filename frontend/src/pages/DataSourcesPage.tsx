import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Database, Play, Plus, Trash2, Upload } from 'lucide-react';
import { apiRequest } from '../api/client';
import { PageHeader, StatusBadge } from '../components/UI';
import type { ConnectorCatalogItem, DataSource } from '../types';

export const DataSourcesPage: React.FC = () => {
  const qc = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState('');
  const [sourceType, setSourceType] = useState('csv');
  const [desc, setDesc] = useState('');
  const [configVals, setConfigVals] = useState<Record<string, string>>({});
  const [message, setMessage] = useState('');

  const { data: catalog = [] } = useQuery<ConnectorCatalogItem[]>({
    queryKey: ['connector-catalog'],
    queryFn: () => apiRequest('/datasources/catalog'),
  });

  const { data: sources = [] } = useQuery<DataSource[]>({
    queryKey: ['datasources'],
    queryFn: () => apiRequest('/datasources'),
  });

  const selectedMeta = catalog.find((c) => c.source_type === sourceType);

  const handleUpload = async (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    const res = await apiRequest('/datasources/upload-file', { method: 'POST', body: fd });
    setConfigVals((prev) => ({ ...prev, file_path: res.stored_path }));
    setMessage(`Uploaded ${res.filename} (${res.size_bytes} bytes). Ready to save connector.`);
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/datasources', {
      method: 'POST',
      body: JSON.stringify({
        name,
        source_type: sourceType,
        description: desc,
        config: configVals,
      }),
    });
    setShowCreate(false);
    setName('');
    setDesc('');
    setConfigVals({});
    setMessage('Data source registered.');
    qc.invalidateQueries({ queryKey: ['datasources'] });
  };

  const handleTest = async (id: number) => {
    const res = await apiRequest(`/datasources/${id}/test`, { method: 'POST' });
    setMessage(res.ok ? `Connection OK (${res.latency_ms}ms, ${res.sample_row_count} sample rows)` : `Test Failed: ${res.message}`);
    qc.invalidateQueries({ queryKey: ['datasources'] });
  };

  const handleDelete = async (id: number) => {
    await apiRequest(`/datasources/${id}`, { method: 'DELETE' });
    qc.invalidateQueries({ queryKey: ['datasources'] });
  };

  return (
    <div>
      <PageHeader
        title="Data Sources & Connector SDK"
        subtitle="Manage file uploads, relational databases, MongoDB, REST APIs, webhooks, SFTP, and cloud buckets."
        actions={
          <button onClick={() => setShowCreate((v) => !v)} className="btn-primary">
            <Plus className="w-3.5 h-3.5" /> Add Data Source
          </button>
        }
      />

      {message && (
        <div className="mb-4 px-3 py-2 text-xs bg-blue-50 text-blue-800 border border-blue-200 rounded">
          {message}
        </div>
      )}

      {showCreate && (
        <form onSubmit={handleCreate} className="panel p-5 mb-5 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Source Name</label>
              <input className="input-ctrl" required value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Regional Sales CSV" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Connector Type</label>
              <select className="input-ctrl" value={sourceType} onChange={(e) => { setSourceType(e.target.value); setConfigVals({}); }}>
                {catalog.map((c) => (
                  <option key={c.source_type} value={c.source_type}>
                    {c.display_name} ({c.category})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Description</label>
              <input className="input-ctrl" value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Optional notes" />
            </div>
          </div>

          {selectedMeta && (
            <div className="bg-slate-50 border border-slate-200 rounded p-4">
              <div className="text-xs font-semibold text-slate-700 mb-3">
                {selectedMeta.display_name} Configuration
              </div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                {selectedMeta.config_fields.map((f) => (
                  <div key={f.name}>
                    <label className="block text-[11px] text-slate-600 mb-1">{f.label}</label>
                    <input
                      className="input-ctrl"
                      type={f.type === 'password' ? 'password' : 'text'}
                      value={configVals[f.name] ?? String(f.default ?? '')}
                      onChange={(e) => setConfigVals((p) => ({ ...p, [f.name]: e.target.value }))}
                    />
                  </div>
                ))}
              </div>
              {['csv', 'excel', 'json', 'xml'].includes(sourceType) && (
                <div className="mt-3 flex items-center gap-2">
                  <label className="btn-secondary cursor-pointer">
                    <Upload className="w-3.5 h-3.5" /> Upload Local File
                    <input
                      type="file"
                      className="hidden"
                      onChange={(e) => e.target.files?.[0] && handleUpload(e.target.files[0])}
                    />
                  </label>
                  <span className="text-[11px] text-slate-500">Uploads securely to backend storage and populates file_path.</span>
                </div>
              )}
            </div>
          )}

          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowCreate(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Register Connector</button>
          </div>
        </form>
      )}

      <div className="panel overflow-hidden mb-6">
        <table className="w-full text-left text-xs border-collapse">
          <thead className="bg-slate-100 border-b border-slate-200">
            <tr>
              <th className="px-4 py-2.5 font-semibold text-slate-700">Name</th>
              <th className="px-4 py-2.5 font-semibold text-slate-700">Type</th>
              <th className="px-4 py-2.5 font-semibold text-slate-700">Status</th>
              <th className="px-4 py-2.5 font-semibold text-slate-700">Refresh</th>
              <th className="px-4 py-2.5 font-semibold text-slate-700">Failures</th>
              <th className="px-4 py-2.5 font-semibold text-slate-700 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {sources.map((s) => (
              <tr key={s.id} className="hover:bg-slate-50">
                <td className="px-4 py-2.5">
                  <div className="font-medium text-slate-900">{s.name}</div>
                  <div className="text-[11px] text-slate-500">{s.description}</div>
                </td>
                <td className="px-4 py-2.5 uppercase font-mono text-[11px] text-slate-600">{s.source_type}</td>
                <td className="px-4 py-2.5"><StatusBadge status={s.status} /></td>
                <td className="px-4 py-2.5 tabular-nums text-slate-600">Every {s.refresh_interval_minutes}m</td>
                <td className="px-4 py-2.5 tabular-nums text-slate-600">{s.failure_count}</td>
                <td className="px-4 py-2.5 text-right space-x-1.5">
                  <button onClick={() => handleTest(s.id)} className="btn-secondary text-xs px-2 py-1">
                    <Play className="w-3 h-3" /> Test
                  </button>
                  <button onClick={() => handleDelete(s.id)} className="btn-secondary text-xs px-2 py-1 text-rose-700">
                    <Trash2 className="w-3 h-3" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-1.5">
        <Database className="w-4 h-4 text-blue-700" /> Available Connector Catalog ({catalog.length})
      </h2>
      <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-4 gap-3">
        {catalog.map((c) => (
          <div key={c.source_type} className="panel p-3.5">
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs font-semibold text-slate-900">{c.display_name}</span>
              <span className="text-[10px] uppercase bg-slate-100 text-slate-600 px-1.5 py-0.5 rounded">{c.category}</span>
            </div>
            <p className="text-[11px] text-slate-500 leading-relaxed">{c.description}</p>
          </div>
        ))}
      </div>
    </div>
  );
};
