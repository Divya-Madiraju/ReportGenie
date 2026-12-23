import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { BookOpen, GitBranch, Plus, Search } from 'lucide-react';
import { apiRequest } from '../api/client';
import { PageHeader, StatusBadge } from '../components/UI';

export const DataCatalogPage: React.FC = () => {
  const qc = useQueryClient();
  const [query, setQuery] = useState('');
  const [term, setTerm] = useState('');
  const [definition, setDefinition] = useState('');

  const { data: results = [] } = useQuery<any[]>({ queryKey: ['catalog-search', query], queryFn: () => apiRequest(`/catalog/search?q=${encodeURIComponent(query)}`) });
  const { data: lineage } = useQuery<any>({ queryKey: ['catalog-lineage'], queryFn: () => apiRequest('/catalog/lineage') });
  const { data: glossary = [] } = useQuery<any[]>({ queryKey: ['catalog-glossary'], queryFn: () => apiRequest('/catalog/glossary') });

  const addTerm = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/catalog/glossary', { method: 'POST', body: JSON.stringify({ term, definition }) });
    setTerm('');
    setDefinition('');
    qc.invalidateQueries({ queryKey: ['catalog-glossary'] });
  };

  return (
    <div>
      <PageHeader title="Enterprise Data Catalog & Lineage" subtitle="Discover datasets, inspect schemas and sensitivity classifications, trace lineage, and maintain the business glossary." />

      <div className="panel p-3 mb-5 flex items-center gap-2">
        <Search className="w-4 h-4 text-slate-400" />
        <input className="flex-1 text-sm outline-none" placeholder="Search datasets, columns, domains, or owners..." value={query} onChange={(e) => setQuery(e.target.value)} />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mb-6">
        {results.map((r) => (
          <div key={r.dataset_id} className="panel p-4 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-semibold text-slate-900 truncate">{r.business_name}</span>
              <StatusBadge status={r.classification} />
            </div>
            <div className="text-[11px] text-slate-500 capitalize">{r.domain} · {r.row_count} rows · Quality {r.quality_score}%</div>
            <div className="flex flex-wrap gap-1 pt-1">
              {(r.schema || []).slice(0, 6).map((c: any) => (
                <span key={c.name} className="px-1.5 py-0.5 text-[10px] font-mono bg-slate-100 text-slate-600 rounded">{c.name}: {c.type}</span>
              ))}
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="panel p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-1.5"><GitBranch className="w-4 h-4 text-blue-700" /> Data Lineage Graph</h3>
          <div className="space-y-2 max-h-64 overflow-auto">
            {[...(lineage?.derived_edges || []), ...(lineage?.explicit_edges || [])].map((e: any, i: number) => (
              <div key={i} className="text-xs px-3 py-2 bg-slate-50 border border-slate-200 rounded flex items-center justify-between">
                <span className="font-mono text-[11px]">{e.upstream} → {e.downstream}</span>
                <span className="text-[10px] uppercase text-slate-400">{e.transformation}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="panel p-4 space-y-3">
          <h3 className="text-sm font-semibold text-slate-800 flex items-center gap-1.5"><BookOpen className="w-4 h-4 text-blue-700" /> Business Glossary ({glossary.length})</h3>
          <form onSubmit={addTerm} className="grid grid-cols-1 md:grid-cols-3 gap-2">
            <input className="input-ctrl" required placeholder="Term (e.g. ARR)" value={term} onChange={(e) => setTerm(e.target.value)} />
            <input className="input-ctrl" required placeholder="Definition" value={definition} onChange={(e) => setDefinition(e.target.value)} />
            <button type="submit" className="btn-primary"><Plus className="w-3.5 h-3.5" /> Add Term</button>
          </form>
          <div className="space-y-2 max-h-48 overflow-auto">
            {glossary.map((g) => (
              <div key={g.id} className="p-2.5 bg-slate-50 border border-slate-200 rounded text-xs">
                <div className="font-semibold text-slate-900">{g.term}</div>
                <div className="text-slate-600 mt-0.5">{g.definition}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
