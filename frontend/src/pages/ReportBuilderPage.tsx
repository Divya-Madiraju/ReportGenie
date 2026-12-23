import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, GripVertical, Play, Plus, Save, Trash2 } from 'lucide-react';
import { apiRequest, downloadAuthenticatedFile } from '../api/client';
import { ChartRenderer } from '../components/ChartRenderer';
import { DataTable, MetricCard, PageHeader } from '../components/UI';
import type { Dataset } from '../types';

export const ReportBuilderPage: React.FC = () => {
  const qc = useQueryClient();
  const [name, setName] = useState('Custom Executive Report');
  const [reportType, setReportType] = useState('summary');
  const [datasetId, setDatasetId] = useState<number>(0);
  const [selectedCols, setSelectedCols] = useState<string[]>([]);
  const [groupBy, setGroupBy] = useState('');
  const [aggCol, setAggCol] = useState('');
  const [aggFn, setAggFn] = useState('sum');
  const [chartType, setChartType] = useState('bar');
  const [calcName, setCalcName] = useState('');
  const [calcLeft, setCalcLeft] = useState('');
  const [calcOp, setCalcOp] = useState('sub');
  const [calcRight, setCalcRight] = useState('');
  const [calcFields, setCalcFields] = useState<any[]>([]);
  const [dragCol, setDragCol] = useState<string | null>(null);
  const [preview, setPreview] = useState<any>(null);
  const [savedId, setSavedId] = useState<number | null>(null);
  const [msg, setMsg] = useState('');

  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const activeDsId = datasetId || datasets[0]?.id || 0;

  const { data: dsDetail } = useQuery<Dataset>({
    queryKey: ['dataset-detail', activeDsId],
    queryFn: () => apiRequest(`/datasets/${activeDsId}`),
    enabled: !!activeDsId,
  });

  const availableCols = dsDetail?.schema?.map((s) => s.name) || [];

  const buildConfig = () => ({
    columns: selectedCols.length ? selectedCols : availableCols,
    group_by: groupBy ? [groupBy] : [],
    aggregations: groupBy && aggCol ? { [aggCol]: aggFn } : {},
    calculated_fields: calcFields,
    sort_by: aggCol || availableCols[0] || '',
    sort_asc: false,
    chart: { x_axis: groupBy || availableCols[0] || '', y_axis: aggCol || availableCols[1] || '' },
  });

  const handlePreview = async () => {
    if (!activeDsId) return;
    const res = await apiRequest('/reports/preview', {
      method: 'POST',
      body: JSON.stringify({ dataset_id: activeDsId, config: buildConfig() }),
    });
    setPreview(res);
  };

  const handleSave = async () => {
    if (!activeDsId) return;
    const saved = await apiRequest('/reports', {
      method: 'POST',
      body: JSON.stringify({
        name,
        dataset_id: activeDsId,
        report_type: reportType,
        description: `Built visually from ${dsDetail?.name || 'dataset'}`,
        config: buildConfig(),
      }),
    });
    setSavedId(saved.id);
    setMsg(`Saved report '${saved.name}' (#${saved.id}, v1).`);
    qc.invalidateQueries({ queryKey: ['reports'] });
  };

  const handleExport = async (fmt: string) => {
    let targetId = savedId;
    if (!targetId) {
      const saved = await apiRequest('/reports', {
        method: 'POST',
        body: JSON.stringify({ name, dataset_id: activeDsId, report_type: reportType, config: buildConfig() }),
      });
      targetId = saved.id;
      setSavedId(saved.id);
      qc.invalidateQueries({ queryKey: ['reports'] });
    }
    const gen = await apiRequest(`/reports/${targetId}/generate`, {
      method: 'POST',
      body: JSON.stringify({ output_format: fmt }),
    });
    setMsg(`Generated ${fmt.toUpperCase()} (${(gen.file_size_bytes / 1024).toFixed(1)} KB). Downloading...`);
    await downloadAuthenticatedFile(gen.download_url, `${name.replace(/\s+/g, '_')}.${gen.output_format}`);
  };

  const onDropColumn = (col: string) => {
    if (!selectedCols.includes(col)) setSelectedCols((p) => [...p, col]);
  };

  const chartSeries = (preview?.chart_data || []).map((row: any) => {
    const keys = Object.keys(row);
    return { name: String(row[keys[0]] ?? ''), value: Number(row[keys[1]] ?? 0) };
  });

  return (
    <div>
      <PageHeader
        title="Visual Report Builder"
        subtitle="Drag fields into the report canvas, define calculated metrics and groupings, preview live, and export to 6 formats."
        actions={
          <>
            <button onClick={handlePreview} className="btn-secondary"><Play className="w-3.5 h-3.5" /> Live Preview</button>
            <button onClick={handleSave} className="btn-primary"><Save className="w-3.5 h-3.5" /> Save Report</button>
          </>
        }
      />

      {msg && <div className="mb-4 px-3 py-2 text-xs bg-blue-50 text-blue-800 border border-blue-200 rounded">{msg}</div>}

      <div className="grid grid-cols-12 gap-4">
        {/* Left field palette */}
        <div className="col-span-12 lg:col-span-3 space-y-4">
          <div className="panel p-4 space-y-3">
            <div>
              <label className="block text-[11px] font-medium text-slate-600 mb-1">Report Title</label>
              <input className="input-ctrl" value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-600 mb-1">Data Source Dataset</label>
              <select className="input-ctrl" value={activeDsId} onChange={(e) => { setDatasetId(Number(e.target.value)); setSelectedCols([]); setPreview(null); }}>
                {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-600 mb-1">Report Type</label>
              <select className="input-ctrl" value={reportType} onChange={(e) => setReportType(e.target.value)}>
                <option value="tabular">Tabular</option>
                <option value="summary">Summary</option>
                <option value="financial">Financial</option>
                <option value="sales">Sales</option>
                <option value="operational">Operational</option>
                <option value="marketing">Marketing</option>
              </select>
            </div>
          </div>

          <div className="panel p-4">
            <div className="text-xs font-semibold text-slate-700 mb-2">Available Fields (drag to canvas)</div>
            <div className="space-y-1.5">
              {availableCols.map((col) => (
                <div
                  key={col}
                  draggable
                  onDragStart={() => setDragCol(col)}
                  onClick={() => onDropColumn(col)}
                  className="flex items-center gap-2 px-2.5 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded cursor-grab hover:border-blue-400"
                >
                  <GripVertical className="w-3.5 h-3.5 text-slate-400" />
                  <span className="truncate font-mono text-[11px]">{col}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Center designer + live preview */}
        <div className="col-span-12 lg:col-span-9 space-y-4">
          <div className="panel p-4 space-y-4">
            <div
              onDragOver={(e) => e.preventDefault()}
              onDrop={() => { if (dragCol) { onDropColumn(dragCol); setDragCol(null); } }}
              className="min-h-[60px] p-3 border-2 border-dashed border-slate-300 rounded bg-slate-50 flex flex-wrap gap-2 items-center"
            >
              <span className="text-[11px] font-medium text-slate-500 mr-1">Selected Columns:</span>
              {selectedCols.length === 0 && <span className="text-[11px] text-slate-400">Drag or click fields on the left (defaults to all columns).</span>}
              {selectedCols.map((c) => (
                <span key={c} className="inline-flex items-center gap-1 px-2 py-0.5 text-xs bg-blue-100 text-blue-900 rounded">
                  {c}
                  <button onClick={() => setSelectedCols((p) => p.filter((x) => x !== c))}><Trash2 className="w-3 h-3" /></button>
                </span>
              ))}
            </div>

            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <div>
                <label className="block text-[11px] text-slate-600 mb-1">Group By</label>
                <select className="input-ctrl" value={groupBy} onChange={(e) => setGroupBy(e.target.value)}>
                  <option value="">None (detail rows)</option>
                  {availableCols.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-[11px] text-slate-600 mb-1">Aggregate Column</label>
                <select className="input-ctrl" value={aggCol} onChange={(e) => setAggCol(e.target.value)}>
                  <option value="">Auto</option>
                  {availableCols.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-[11px] text-slate-600 mb-1">Function</label>
                <select className="input-ctrl" value={aggFn} onChange={(e) => setAggFn(e.target.value)}>
                  <option value="sum">SUM</option>
                  <option value="mean">AVG</option>
                  <option value="max">MAX</option>
                  <option value="min">MIN</option>
                  <option value="count">COUNT</option>
                </select>
              </div>
              <div>
                <label className="block text-[11px] text-slate-600 mb-1">Chart Type</label>
                <select className="input-ctrl" value={chartType} onChange={(e) => setChartType(e.target.value)}>
                  <option value="bar">Bar</option>
                  <option value="line">Line</option>
                  <option value="area">Area</option>
                  <option value="donut">Donut</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-5 gap-2 items-end pt-2 border-t border-slate-100">
              <input className="input-ctrl" placeholder="Calc field name" value={calcName} onChange={(e) => setCalcName(e.target.value)} />
              <select className="input-ctrl" value={calcLeft} onChange={(e) => setCalcLeft(e.target.value)}>
                <option value="">Left col...</option>
                {availableCols.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
              <select className="input-ctrl" value={calcOp} onChange={(e) => setCalcOp(e.target.value)}>
                <option value="sub">Subtract (−)</option>
                <option value="add">Add (+)</option>
                <option value="mul">Multiply (×)</option>
                <option value="div">Divide (÷)</option>
                <option value="pct">Percent (%)</option>
              </select>
              <select className="input-ctrl" value={calcRight} onChange={(e) => setCalcRight(e.target.value)}>
                <option value="">Right col...</option>
                {availableCols.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
              <button
                type="button"
                onClick={() => {
                  if (calcName && calcLeft) {
                    setCalcFields((p) => [...p, { name: calcName, left_column: calcLeft, operator: calcOp, right_column: calcRight }]);
                    setCalcName('');
                  }
                }}
                className="btn-secondary"
              >
                <Plus className="w-3.5 h-3.5" /> Add Calc
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100">
              <span className="text-[11px] font-medium text-slate-600 mr-1">Export Report:</span>
              {['pdf', 'xlsx', 'csv', 'html', 'json', 'docx'].map((fmt) => (
                <button key={fmt} onClick={() => handleExport(fmt)} className="btn-secondary text-xs px-2.5 py-1 uppercase">
                  <Download className="w-3 h-3" /> {fmt}
                </button>
              ))}
            </div>
          </div>

          {preview && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                {preview.kpis?.map((k: any, i: number) => (
                  <MetricCard key={i} label={k.label} value={k.value} />
                ))}
              </div>
              <div className="panel p-4">
                <h3 className="text-sm font-semibold text-slate-800 mb-2">Visualization Preview</h3>
                <ChartRenderer type={chartType} data={chartSeries} height={220} />
              </div>
              <div className="panel p-4">
                <h3 className="text-sm font-semibold text-slate-800 mb-2">Data Output ({preview.total_rows} rows)</h3>
                <DataTable columns={preview.columns} rows={preview.rows} maxHeight="300px" />
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
