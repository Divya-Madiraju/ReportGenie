import React from 'react';

interface PageHeaderProps {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}

export const PageHeader: React.FC<PageHeaderProps> = ({ title, subtitle, actions }) => (
  <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-200 mb-5">
    <div>
      <h1 className="text-lg font-semibold text-slate-900 tracking-tight">{title}</h1>
      {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
    </div>
    {actions && <div className="flex items-center gap-2">{actions}</div>}
  </div>
);

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const s = (status || '').toLowerCase();
  let cls = 'bg-slate-100 text-slate-700 border-slate-200';
  if (['connected', 'completed', 'approved', 'published', 'active', 'healthy', 'passed'].includes(s)) {
    cls = 'bg-emerald-50 text-emerald-700 border-emerald-200';
  } else if (['pending', 'in_review', 'running', 'scheduled', 'medium', 'warning'].includes(s)) {
    cls = 'bg-amber-50 text-amber-700 border-amber-200';
  } else if (['error', 'failed', 'rejected', 'high', 'critical', 'changes_requested'].includes(s)) {
    cls = 'bg-rose-50 text-rose-700 border-rose-200';
  } else if (['draft', 'info', 'idle'].includes(s)) {
    cls = 'bg-blue-50 text-blue-700 border-blue-200';
  }
  return (
    <span className={`inline-flex items-center px-2 py-0.5 text-[11px] font-medium border rounded capitalize ${cls}`}>
      {status.replace(/_/g, ' ')}
    </span>
  );
};

export const MetricCard: React.FC<{
  label: string;
  value: string | number;
  delta?: number;
  hint?: string;
}> = ({ label, value, delta, hint }) => (
  <div className="panel px-4 py-3.5">
    <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500">{label}</div>
    <div className="mt-1.5 flex items-baseline justify-between gap-2">
      <span className="text-xl font-semibold text-slate-900 tabular-nums">{value}</span>
      {delta !== undefined && (
        <span className={`text-xs font-medium tabular-nums ${delta >= 0 ? 'text-emerald-700' : 'text-rose-700'}`}>
          {delta >= 0 ? '+' : ''}
          {delta}%
        </span>
      )}
    </div>
    {hint && <div className="text-[11px] text-slate-400 mt-1">{hint}</div>}
  </div>
);

export const DataTable: React.FC<{
  columns: string[];
  rows: Record<string, any>[];
  emptyText?: string;
  maxHeight?: string;
}> = ({ columns, rows, emptyText = 'No records available.', maxHeight = '420px' }) => {
  if (!columns.length || !rows.length) {
    return (
      <div className="py-10 text-center text-sm text-slate-400 border border-dashed border-slate-200 rounded-md">
        {emptyText}
      </div>
    );
  }
  return (
    <div className="overflow-auto border border-slate-200 rounded-md" style={{ maxHeight }}>
      <table className="w-full text-left border-collapse text-xs">
        <thead className="sticky top-0 bg-slate-100 border-b border-slate-200 z-10">
          <tr>
            {columns.map((c) => (
              <th key={c} className="px-3 py-2 font-semibold text-slate-700 whitespace-nowrap">
                {c.replace(/_/g, ' ')}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 bg-white">
          {rows.map((row, idx) => (
            <tr key={idx} className="hover:bg-slate-50">
              {columns.map((c) => {
                const v = row[c];
                const isNum = typeof v === 'number';
                return (
                  <td
                    key={c}
                    className={`px-3 py-2 text-slate-700 whitespace-nowrap ${isNum ? 'tabular-nums font-medium' : ''}`}
                  >
                    {v === null || v === undefined ? '—' : isNum ? v.toLocaleString() : String(v)}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
