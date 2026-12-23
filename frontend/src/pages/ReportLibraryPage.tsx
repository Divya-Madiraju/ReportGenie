import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Copy, Download, History, RotateCcw } from 'lucide-react';
import { apiRequest, downloadAuthenticatedFile } from '../api/client';
import { DataTable, PageHeader, StatusBadge } from '../components/UI';
import type { ReportDefinition } from '../types';

export const ReportLibraryPage: React.FC = () => {
  const qc = useQueryClient();
  const [tab, setTab] = useState<'reports' | 'templates' | 'history'>('reports');
  const [selectedReport, setSelectedReport] = useState<number | null>(null);
  const [msg, setMsg] = useState('');

  const { data: reports = [] } = useQuery<ReportDefinition[]>({ queryKey: ['reports'], queryFn: () => apiRequest('/reports') });
  const { data: templates = [] } = useQuery<any[]>({ queryKey: ['templates'], queryFn: () => apiRequest('/templates') });
  const { data: history = [] } = useQuery<any[]>({ queryKey: ['report-history'], queryFn: () => apiRequest('/reports/history') });
  const { data: versions = [] } = useQuery<any[]>({
    queryKey: ['report-versions', selectedReport],
    queryFn: () => apiRequest(`/reports/${selectedReport}/versions`),
    enabled: !!selectedReport,
  });

  const generate = async (id: number, name: string, fmt: string) => {
    const gen = await apiRequest(`/reports/${id}/generate`, { method: 'POST', body: JSON.stringify({ output_format: fmt }) });
    setMsg(`Generated ${fmt.toUpperCase()} for '${name}'.`);
    await downloadAuthenticatedFile(gen.download_url, `${name.replace(/\s+/g, '_')}.${gen.output_format}`);
    qc.invalidateQueries({ queryKey: ['report-history'] });
  };

  const duplicate = async (id: number) => {
    await apiRequest(`/reports/${id}/duplicate`, { method: 'POST' });
    qc.invalidateQueries({ queryKey: ['reports'] });
    setMsg('Report duplicated.');
  };

  const restore = async (reportId: number, version: number) => {
    await apiRequest(`/reports/${reportId}/versions/${version}/restore`, { method: 'POST' });
    qc.invalidateQueries({ queryKey: ['report-versions', reportId] });
    qc.invalidateQueries({ queryKey: ['reports'] });
    setMsg(`Restored report #${reportId} from v${version}.`);
  };

  return (
    <div>
      <PageHeader
        title="Reports, Templates & Version Control"
        subtitle="Manage saved reports, multi-industry templates, version history, restoration, and export archives."
        actions={
          <div className="flex border border-slate-300 rounded-md overflow-hidden">
            {(['reports', 'templates', 'history'] as const).map((t) => (
              <button key={t} onClick={() => setTab(t)} className={`px-3 py-1.5 text-xs font-medium capitalize ${tab === t ? 'bg-slate-900 text-white' : 'bg-white text-slate-700'}`}>
                {t}
              </button>
            ))}
          </div>
        }
      />

      {msg && <div className="mb-4 px-3 py-2 text-xs bg-emerald-50 text-emerald-800 border border-emerald-200 rounded">{msg}</div>}

      {tab === 'reports' && (
        <div className="space-y-4">
          <div className="panel overflow-hidden">
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-slate-100 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-2.5">Report Name</th>
                  <th className="px-4 py-2.5">Type</th>
                  <th className="px-4 py-2.5">Version</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {reports.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50">
                    <td className="px-4 py-2.5">
                      <div className="font-medium text-slate-900">{r.name}</div>
                      <div className="text-[11px] text-slate-500">{r.description}</div>
                    </td>
                    <td className="px-4 py-2.5 capitalize text-slate-600">{r.report_type}</td>
                    <td className="px-4 py-2.5 tabular-nums font-mono">v{r.current_version}</td>
                    <td className="px-4 py-2.5"><StatusBadge status={r.status} /></td>
                    <td className="px-4 py-2.5 text-right space-x-1">
                      <button onClick={() => generate(r.id, r.name, 'pdf')} className="btn-secondary text-[11px] px-2 py-1"><Download className="w-3 h-3" /> PDF</button>
                      <button onClick={() => generate(r.id, r.name, 'xlsx')} className="btn-secondary text-[11px] px-2 py-1">XLSX</button>
                      <button onClick={() => setSelectedReport(r.id)} className="btn-secondary text-[11px] px-2 py-1"><History className="w-3 h-3" /> Versions</button>
                      <button onClick={() => duplicate(r.id)} className="btn-secondary text-[11px] px-2 py-1"><Copy className="w-3 h-3" /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {selectedReport && (
            <div className="panel p-4">
              <h3 className="text-sm font-semibold text-slate-800 mb-3">Version History — Report #{selectedReport}</h3>
              <div className="space-y-2">
                {versions.map((v) => (
                  <div key={v.version} className="flex items-center justify-between text-xs p-2.5 border border-slate-200 rounded bg-slate-50">
                    <div>
                      <span className="font-mono font-semibold mr-2">v{v.version}</span>
                      <span className="text-slate-700">{v.change_note}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={v.approval_status} />
                      <button onClick={() => restore(selectedReport, v.version)} className="btn-secondary text-[11px] px-2 py-1">
                        <RotateCcw className="w-3 h-3" /> Restore
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {tab === 'templates' && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {templates.map((t) => (
            <div key={t.id} className="panel p-4 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-1">
                  <span className="text-sm font-semibold text-slate-900">{t.name}</span>
                  {t.is_prebuilt && <span className="text-[10px] uppercase bg-blue-50 text-blue-700 border border-blue-200 px-1.5 py-0.5 rounded">Prebuilt</span>}
                </div>
                <div className="text-[11px] text-slate-500 capitalize mb-2">{t.industry} · {t.category}</div>
                <p className="text-xs text-slate-600">{t.description}</p>
              </div>
              <button
                onClick={async () => {
                  await apiRequest(`/templates/${t.id}/duplicate`, { method: 'POST' });
                  qc.invalidateQueries({ queryKey: ['templates'] });
                  setMsg(`Cloned template '${t.name}'.`);
                }}
                className="btn-secondary text-xs mt-4 self-start"
              >
                <Copy className="w-3 h-3" /> Duplicate to Workspace
              </button>
            </div>
          ))}
        </div>
      )}

      {tab === 'history' && (
        <div className="panel p-4">
          <DataTable
            columns={['id', 'report_id', 'report_version', 'output_format', 'period_label', 'row_count', 'file_size_bytes', 'status']}
            rows={history}
            emptyText="No generated exports yet. Run a report export to populate history."
          />
        </div>
      )}
    </div>
  );
};
