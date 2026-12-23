import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { GitCompareArrows, Play } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, PageHeader } from '../components/UI';
import type { Dataset } from '../types';

export const VisualJoinPage: React.FC = () => {
  const qc = useQueryClient();
  const [name, setName] = useState('Cross-Dataset Join View');
  const [baseId, setBaseId] = useState<number>(0);
  const [rightId, setRightId] = useState<number>(0);
  const [joinType, setJoinType] = useState('left');
  const [leftKey, setLeftKey] = useState('department');
  const [rightKey, setRightKey] = useState('department');
  const [result, setResult] = useState<any>(null);
  const [err, setErr] = useState('');

  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: saved = [] } = useQuery<any[]>({ queryKey: ['saved-joins'], queryFn: () => apiRequest('/joins') });

  const effBase = baseId || datasets[0]?.id || 0;
  const effRight = rightId || datasets[1]?.id || datasets[0]?.id || 0;

  const runJoin = async (save: boolean) => {
    setErr('');
    try {
      const res = await apiRequest('/joins/preview', {
        method: 'POST',
        body: JSON.stringify({
          name, base_dataset_id: effBase, save, limit: 40,
          joins: [{ right_dataset_id: effRight, join_type: joinType, left_key: leftKey, right_key: rightKey }],
        }),
      });
      setResult(res);
      if (save) qc.invalidateQueries({ queryKey: ['saved-joins'] });
    } catch (e: any) {
      setErr(e.message);
    }
  };

  return (
    <div>
      <PageHeader title="Cross-Dataset Visual Join Designer" subtitle="Design inner, left, right, and full outer joins with schema checks, query planning hints, and live previews." />
      {err && <div className="mb-4 px-3 py-2 text-xs bg-rose-50 text-rose-700 border border-rose-200 rounded">{err}</div>}

      <div className="panel p-4 mb-5 grid grid-cols-1 md:grid-cols-6 gap-3 items-end">
        <div>
          <label className="block text-[11px] text-slate-600 mb-1">Join Name</label>
          <input className="input-ctrl" value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <div>
          <label className="block text-[11px] text-slate-600 mb-1">Left Dataset</label>
          <select className="input-ctrl" value={effBase} onChange={(e) => setBaseId(Number(e.target.value))}>
            {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-slate-600 mb-1">Join Type</label>
          <select className="input-ctrl" value={joinType} onChange={(e) => setJoinType(e.target.value)}>
            <option value="inner">INNER JOIN</option>
            <option value="left">LEFT JOIN</option>
            <option value="right">RIGHT JOIN</option>
            <option value="full">FULL OUTER JOIN</option>
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-slate-600 mb-1">Right Dataset</label>
          <select className="input-ctrl" value={effRight} onChange={(e) => setRightId(Number(e.target.value))}>
            {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </div>
        <div className="flex gap-1.5">
          <input className="input-ctrl w-1/2 font-mono text-xs" placeholder="Left key" value={leftKey} onChange={(e) => setLeftKey(e.target.value)} />
          <input className="input-ctrl w-1/2 font-mono text-xs" placeholder="Right key" value={rightKey} onChange={(e) => setRightKey(e.target.value)} />
        </div>
        <div className="flex gap-1.5">
          <button onClick={() => runJoin(false)} className="btn-secondary flex-1"><Play className="w-3 h-3" /> Preview</button>
          <button onClick={() => runJoin(true)} className="btn-primary flex-1">Save</button>
        </div>
      </div>

      {result && (
        <div className="space-y-4 mb-5">
          <div className="panel p-4">
            <h3 className="text-sm font-semibold text-slate-800 mb-2 flex items-center gap-1.5"><GitCompareArrows className="w-4 h-4 text-blue-700" /> Query Execution Plan ({result.duration_ms}ms · {result.total_rows} rows)</h3>
            <DataTable columns={['step', 'action', 'on', 'rows_before', 'right_rows', 'rows_after', 'hint']} rows={result.plan} />
          </div>
          <div className="panel p-4">
            <h3 className="text-sm font-semibold text-slate-800 mb-2">Joined Preview</h3>
            <DataTable columns={result.columns} rows={result.rows} maxHeight="300px" />
          </div>
        </div>
      )}

      <div className="panel p-4">
        <h3 className="text-sm font-semibold text-slate-800 mb-2">Saved Join Configurations ({saved.length})</h3>
        <DataTable columns={['id', 'name', 'base_dataset_id', 'last_row_count', 'last_duration_ms']} rows={saved} emptyText="No saved joins yet." />
      </div>
    </div>
  );
};
