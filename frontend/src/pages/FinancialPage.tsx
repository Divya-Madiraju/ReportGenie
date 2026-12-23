import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Play } from 'lucide-react';
import { apiRequest } from '../api/client';
import { ChartRenderer } from '../components/ChartRenderer';
import { DataTable, MetricCard, PageHeader } from '../components/UI';
import type { Dataset } from '../types';

export const FinancialPage: React.FC = () => {
  const qc = useQueryClient();
  const [dsId, setDsId] = useState<number>(0);
  const [res, setRes] = useState<any>(null);
  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: snaps = [] } = useQuery<any[]>({ queryKey: ['fin-snaps'], queryFn: () => apiRequest('/financial/snapshots') });
  const effDs = dsId || datasets.find((d) => d.category === 'financial')?.id || datasets[0]?.id || 0;

  return (
    <div>
      <PageHeader
        title="Financial Intelligence"
        subtitle="P&L totals, profit margin, budget-vs-actual variance, and scenario sensitivity (estimates clearly labeled)."
        actions={
          <div className="flex gap-2">
            <select className="input-ctrl w-56" value={effDs} onChange={(e) => setDsId(Number(e.target.value))}>{datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select>
            <button onClick={async () => { const r = await apiRequest('/financial/analyze', { method: 'POST', body: JSON.stringify({ dataset_id: effDs }) }); setRes(r); qc.invalidateQueries({ queryKey: ['fin-snaps'] }); }} className="btn-primary"><Play className="w-3.5 h-3.5" /> Analyze</button>
          </div>
        }
      />
      {res && (
        <div className="space-y-4 mb-5">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <MetricCard label="Total Revenue" value={`$${res.total_revenue.toLocaleString()}`} />
            <MetricCard label="Total Expense" value={`$${res.total_expense.toLocaleString()}`} />
            <MetricCard label="Net Profit" value={`$${res.net_profit.toLocaleString()}`} />
            <MetricCard label="Profit Margin" value={`${res.profit_margin_pct}%`} />
          </div>
          {res.scenarios && (
            <div className="panel p-4">
              <div className="flex items-center justify-between mb-2"><h3 className="text-sm font-semibold text-slate-800">Revenue Scenarios</h3><span className="text-[11px] text-slate-500">{res.notice}</span></div>
              <ChartRenderer type="bar" data={res.scenarios.scenarios.map((s: any) => ({ name: s.label, value: s.projected_total }))} height={220} />
            </div>
          )}
        </div>
      )}
      <div className="panel p-4"><h3 className="text-sm font-semibold text-slate-800 mb-2">Saved Financial Snapshots ({snaps.length})</h3><DataTable columns={['id', 'name', 'total_revenue', 'total_expense', 'net_profit', 'margin_pct']} rows={snaps} emptyText="Click Analyze to capture a snapshot." /></div>
    </div>
  );
};
