import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Play, ShieldCheck, Terminal } from 'lucide-react';
import { apiRequest } from '../api/client';
import { ChartRenderer } from '../components/ChartRenderer';
import { DataTable, PageHeader } from '../components/UI';
import type { Dataset } from '../types';

export const NLSQLPage: React.FC = () => {
  const qc = useQueryClient();
  const [dsId, setDsId] = useState<number>(0);
  const [question, setQuestion] = useState('Show top 10 revenue by department');
  const [customSql, setCustomSql] = useState('');
  const [result, setResult] = useState<any>(null);
  const [err, setErr] = useState('');

  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: history = [] } = useQuery<any[]>({ queryKey: ['nl-sql-history'], queryFn: () => apiRequest('/nl-sql/history') });
  const effDs = dsId || datasets[0]?.id || 0;

  const run = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr('');
    try {
      const res = await apiRequest('/nl-sql/query', {
        method: 'POST',
        body: JSON.stringify({ dataset_id: effDs, question, custom_sql: customSql, max_rows: 100 }),
      });
      setResult(res);
      qc.invalidateQueries({ queryKey: ['nl-sql-history'] });
    } catch (ex: any) {
      setErr(ex.message);
      qc.invalidateQueries({ queryKey: ['nl-sql-history'] });
    }
  };

  const chartData = (result?.rows || []).slice(0, 15).map((r: any) => {
    const keys = Object.keys(r);
    return { name: String(r[keys[0]] ?? ''), value: Number(r[keys[1]] ?? 0) };
  });

  return (
    <div>
      <PageHeader
        title="Natural Language to SQL"
        subtitle="Schema-aware read-only SELECT generation with SQL injection protection, tenant table allowlisting, hard timeouts, and row caps."
        actions={
          <select className="input-ctrl w-56" value={effDs} onChange={(e) => setDsId(Number(e.target.value))}>
            {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        }
      />

      {err && <div className="mb-4 px-3 py-2 text-xs bg-rose-50 text-rose-700 border border-rose-200 rounded">{err}</div>}

      <form onSubmit={run} className="panel p-4 mb-5 space-y-3">
        <div className="flex gap-2">
          <input className="input-ctrl flex-1" value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Ask in plain English e.g. 'Average profit by department'" />
          <button type="submit" className="btn-primary"><Play className="w-3.5 h-3.5" /> Generate & Run</button>
        </div>
        <div>
          <label className="text-[11px] text-slate-500 flex items-center gap-1 mb-1">
            <ShieldCheck className="w-3 h-3 text-emerald-700" /> Optional Read-Only SQL Override (validated against DDL/DML & comments)
          </label>
          <input className="input-ctrl font-mono text-xs" value={customSql} onChange={(e) => setCustomSql(e.target.value)} placeholder="Leave blank to auto-generate SQL from your question" />
        </div>
      </form>

      {result && (
        <div className="space-y-4 mb-5">
          <div className="panel p-4 bg-slate-900 text-slate-100">
            <div className="text-[11px] text-slate-400 flex items-center gap-1 mb-1"><Terminal className="w-3 h-3" /> Validated SQL · {result.row_count} rows · {result.duration_ms}ms</div>
            <pre className="text-xs font-mono whitespace-pre-wrap">{result.sql}</pre>
            <div className="text-[11px] text-slate-300 mt-2">{result.explanation}</div>
          </div>
          {result.columns?.length >= 2 && (
            <div className="panel p-4">
              <h3 className="text-sm font-semibold text-slate-800 mb-2">Result Visualization</h3>
              <ChartRenderer type="bar" data={chartData} height={220} />
            </div>
          )}
          <div className="panel p-4">
            <DataTable columns={result.columns || []} rows={result.rows || []} maxHeight="280px" />
          </div>
        </div>
      )}

      <div className="panel p-4">
        <h3 className="text-sm font-semibold text-slate-800 mb-2">Query History ({history.length})</h3>
        <DataTable columns={['id', 'question', 'generated_sql', 'status', 'row_count', 'duration_ms']} rows={history} emptyText="No NL-to-SQL queries executed yet." maxHeight="260px" />
      </div>
    </div>
  );
};
