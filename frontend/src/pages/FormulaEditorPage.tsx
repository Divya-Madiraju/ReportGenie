import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Play, Save, Sigma } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, PageHeader } from '../components/UI';
import type { Dataset } from '../types';

export const FormulaEditorPage: React.FC = () => {
  const qc = useQueryClient();
  const [name, setName] = useState('NetMarginPct');
  const [expr, setExpr] = useState('MARGIN(revenue, expense)');
  const [dsId, setDsId] = useState<number>(0);
  const [validation, setValidation] = useState<any>(null);
  const [evalRes, setEvalRes] = useState<any>(null);
  const [err, setErr] = useState('');

  const { data: funcs = [] } = useQuery<any[]>({ queryKey: ['formula-funcs'], queryFn: () => apiRequest('/formulas/functions') });
  const { data: savedData } = useQuery<any>({ queryKey: ['saved-formulas'], queryFn: () => apiRequest('/formulas') });
  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const activeDs = dsId || datasets[0]?.id || 0;

  const validate = async () => {
    setErr('');
    const res = await apiRequest('/formulas/validate', { method: 'POST', body: JSON.stringify({ expression: expr }) });
    setValidation(res);
  };

  const evaluate = async () => {
    setErr('');
    try {
      const res = await apiRequest('/formulas/evaluate', { method: 'POST', body: JSON.stringify({ expression: expr, dataset_id: activeDs, limit: 15 }) });
      setEvalRes(res);
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const save = async () => {
    setErr('');
    try {
      await apiRequest('/formulas', { method: 'POST', body: JSON.stringify({ name, expression: expr, dataset_id: activeDs }) });
      qc.invalidateQueries({ queryKey: ['saved-formulas'] });
    } catch (e: any) {
      setErr(e.message);
    }
  };

  return (
    <div>
      <PageHeader
        title="Formula & AST Expression Editor"
        subtitle="Sandboxed expression engine with zero eval(), financial/date/logical functions, syntax validation, and circular dependency checks."
        actions={
          <select className="input-ctrl w-56" value={activeDs} onChange={(e) => setDsId(Number(e.target.value))}>
            {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        }
      />
      {err && <div className="mb-4 px-3 py-2 text-xs bg-rose-50 text-rose-700 border border-rose-200 rounded">{err}</div>}

      <div className="grid grid-cols-12 gap-4">
        <div className="col-span-12 lg:col-span-8 space-y-4">
          <div className="panel p-4 space-y-3">
            <div className="flex gap-3">
              <input className="input-ctrl w-48 font-mono" value={name} onChange={(e) => setName(e.target.value)} placeholder="Formula name" />
              <div className="flex-1 flex gap-2">
                <button onClick={validate} className="btn-secondary"><CheckCircle2 className="w-3.5 h-3.5" /> Validate AST</button>
                <button onClick={evaluate} className="btn-secondary"><Play className="w-3.5 h-3.5" /> Evaluate</button>
                <button onClick={save} className="btn-primary"><Save className="w-3.5 h-3.5" /> Save</button>
              </div>
            </div>
            <textarea className="input-ctrl font-mono h-24" value={expr} onChange={(e) => setExpr(e.target.value)} placeholder="e.g. IF(revenue > 0, MARGIN(revenue, expense), 0)" />
            {validation && (
              <div className={`text-xs p-2.5 rounded border ${validation.valid ? 'bg-emerald-50 border-emerald-200 text-emerald-800' : 'bg-rose-50 border-rose-200 text-rose-800'}`}>
                {validation.valid
                  ? `Valid AST (depth ${validation.ast_depth}) · Dependencies: ${(validation.dependencies || []).join(', ') || 'none'} · Functions: ${(validation.functions_used || []).join(', ') || 'none'}`
                  : validation.error}
              </div>
            )}
          </div>

          {evalRes?.results && (
            <div className="panel p-4">
              <h3 className="text-sm font-semibold text-slate-800 mb-2">Evaluated Sample Results</h3>
              <DataTable columns={['row', 'value']} rows={evalRes.results} maxHeight="260px" />
            </div>
          )}

          <div className="panel p-4">
            <h3 className="text-sm font-semibold text-slate-800 mb-2">Saved Formulas ({savedData?.formulas?.length || 0})</h3>
            <DataTable columns={['name', 'expression', 'dependencies']} rows={(savedData?.formulas || []).map((f: any) => ({ ...f, dependencies: (f.dependencies || []).join(', ') }))} emptyText="No formulas saved yet." />
          </div>
        </div>

        <div className="col-span-12 lg:col-span-4 panel p-4 max-h-[600px] overflow-auto">
          <h3 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-1.5"><Sigma className="w-4 h-4 text-blue-700" /> Function Catalog ({funcs.length})</h3>
          <div className="space-y-2">
            {funcs.map((f) => (
              <button
                key={f.name}
                type="button"
                onClick={() => setExpr((prev) => `${prev ? prev + ' ' : ''}${f.signature}`)}
                className="w-full text-left p-2 bg-slate-50 hover:bg-blue-50 border border-slate-200 rounded transition-colors"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono font-semibold text-blue-800">{f.signature}</span>
                  <span className="text-[10px] uppercase text-slate-400">{f.category}</span>
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5">{f.description}</div>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
