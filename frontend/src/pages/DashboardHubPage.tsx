import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus, RefreshCw } from 'lucide-react';
import { apiRequest } from '../api/client';
import { ChartRenderer } from '../components/ChartRenderer';
import { DataTable, MetricCard, PageHeader } from '../components/UI';
import type { Dataset, OverviewStats } from '../types';

export const DashboardHubPage: React.FC = () => {
  const qc = useQueryClient();
  const [selectedDashId, setSelectedDashId] = useState<number | null>(null);
  const [showAddWidget, setShowAddWidget] = useState(false);
  const [wTitle, setWTitle] = useState('');
  const [wType, setWType] = useState('bar');
  const [wDataset, setWDataset] = useState<number>(0);
  const [wX, setWX] = useState('department');
  const [wY, setWY] = useState('revenue');

  const { data: overview } = useQuery<OverviewStats>({
    queryKey: ['overview'],
    queryFn: () => apiRequest('/dashboards/overview'),
  });

  const { data: dashboards = [] } = useQuery<any[]>({
    queryKey: ['dashboards'],
    queryFn: () => apiRequest('/dashboards'),
  });

  const { data: datasets = [] } = useQuery<Dataset[]>({
    queryKey: ['datasets'],
    queryFn: () => apiRequest('/datasets'),
  });

  const activeId = selectedDashId ?? dashboards[0]?.id;

  const { data: activeDash, refetch, isFetching } = useQuery<any>({
    queryKey: ['dashboard-detail', activeId],
    queryFn: () => apiRequest(`/dashboards/${activeId}`),
    enabled: !!activeId,
  });

  const handleAddWidget = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeId || !wDataset) return;
    await apiRequest(`/dashboards/${activeId}/widgets`, {
      method: 'POST',
      body: JSON.stringify({
        dataset_id: wDataset,
        title: wTitle,
        widget_type: wType,
        config: { x_axis: wX, y_axis: wY, metric_column: wY, agg: 'sum' },
        width: wType === 'kpi' ? 3 : 6,
        height: wType === 'kpi' ? 2 : 4,
      }),
    });
    setShowAddWidget(false);
    setWTitle('');
    qc.invalidateQueries({ queryKey: ['dashboard-detail', activeId] });
  };

  return (
    <div>
      <PageHeader
        title="Executive BI Hub"
        subtitle="Interactive KPI monitoring, comparative trends, and custom dashboards powered by live datasets."
        actions={
          <>
            <select
              className="input-ctrl w-56"
              value={activeId ?? ''}
              onChange={(e) => setSelectedDashId(Number(e.target.value))}
            >
              {dashboards.map((d) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </select>
            <button onClick={() => refetch()} className="btn-secondary">
              <RefreshCw className={`w-3.5 h-3.5 ${isFetching ? 'animate-spin' : ''}`} /> Refresh
            </button>
            <button
              onClick={() => {
                setWDataset(datasets[0]?.id || 0);
                setShowAddWidget((v) => !v);
              }}
              className="btn-primary"
            >
              <Plus className="w-3.5 h-3.5" /> Add Widget
            </button>
          </>
        }
      />

      {overview && (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3 mb-5">
          <MetricCard label="Data Sources" value={overview.data_sources} />
          <MetricCard label="Datasets" value={overview.datasets} hint={`${overview.total_records.toLocaleString()} records`} />
          <MetricCard label="Avg Quality" value={`${overview.avg_quality_score}%`} />
          <MetricCard label="Reports" value={overview.reports} hint={`${overview.generated_reports} exports`} />
          <MetricCard label="Active Schedules" value={overview.active_schedules} />
          <MetricCard label="Open Anomalies" value={overview.open_anomalies} hint={`${overview.unread_insights} insights`} />
        </div>
      )}

      {showAddWidget && (
        <form onSubmit={handleAddWidget} className="panel p-4 mb-5 grid grid-cols-1 md:grid-cols-6 gap-3 items-end bg-slate-50">
          <div>
            <label className="block text-[11px] font-medium text-slate-600 mb-1">Widget Title</label>
            <input className="input-ctrl" required value={wTitle} onChange={(e) => setWTitle(e.target.value)} placeholder="e.g. Profit by Dept" />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-600 mb-1">Dataset</label>
            <select className="input-ctrl" value={wDataset} onChange={(e) => setWDataset(Number(e.target.value))}>
              {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-600 mb-1">Chart Type</label>
            <select className="input-ctrl" value={wType} onChange={(e) => setWType(e.target.value)}>
              <option value="bar">Bar Chart</option>
              <option value="line">Line Chart</option>
              <option value="area">Area Chart</option>
              <option value="donut">Donut Chart</option>
              <option value="pie">Pie Chart</option>
              <option value="histogram">Histogram</option>
              <option value="kpi">KPI Card</option>
              <option value="table">Data Table</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-600 mb-1">X-Axis / Group</label>
            <input className="input-ctrl" value={wX} onChange={(e) => setWX(e.target.value)} />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-600 mb-1">Y-Axis / Metric</label>
            <input className="input-ctrl" value={wY} onChange={(e) => setWY(e.target.value)} />
          </div>
          <button type="submit" className="btn-primary">Save Widget</button>
        </form>
      )}

      {activeDash && (
        <div className="grid grid-cols-12 gap-4">
          {activeDash.widgets.map((w: any) => {
            const colSpan =
              w.width >= 7 ? 'col-span-12 lg:col-span-7' :
              w.width === 6 ? 'col-span-12 lg:col-span-6' :
              w.width === 5 ? 'col-span-12 lg:col-span-5' :
              'col-span-12 sm:col-span-6 lg:col-span-3';
            if (w.widget_type === 'kpi') {
              return (
                <div key={w.id} className={colSpan}>
                  <MetricCard
                    label={w.title}
                    value={w.rendered?.formatted ?? '0'}
                    delta={w.rendered?.delta_pct}
                    hint="Half-period comparison"
                  />
                </div>
              );
            }
            return (
              <div key={w.id} className={`${colSpan} panel p-4`}>
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-sm font-semibold text-slate-800">{w.title}</h3>
                  <span className="text-[10px] uppercase tracking-wider text-slate-400">{w.widget_type}</span>
                </div>
                {w.widget_type === 'table' ? (
                  <DataTable columns={w.rendered?.columns || []} rows={w.rendered?.rows || []} maxHeight="240px" />
                ) : (
                  <ChartRenderer type={w.widget_type} data={w.rendered?.data || []} height={240} />
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
