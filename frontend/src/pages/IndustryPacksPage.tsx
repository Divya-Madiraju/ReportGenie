import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Building2, Rocket } from 'lucide-react';
import { apiRequest } from '../api/client';
import { PageHeader } from '../components/UI';

export const IndustryPacksPage: React.FC = () => {
  const qc = useQueryClient();
  const [msg, setMsg] = useState('');
  const { data: packs = [] } = useQuery<any[]>({ queryKey: ['industry-packs'], queryFn: () => apiRequest('/industry/packs') });

  const provision = async (id: string, name: string) => {
    const res = await apiRequest(`/industry/packs/${id}/provision`, { method: 'POST' });
    setMsg(`Provisioned '${name}': created dataset '${res.dataset_name}' (${res.rows_created} synthetic rows) and starter report '${res.starter_report_name}'.`);
    qc.invalidateQueries({ queryKey: ['datasets'] });
    qc.invalidateQueries({ queryKey: ['reports'] });
  };

  return (
    <div>
      <PageHeader
        title="Industry Reporting Packs"
        subtitle="One-click provisioning of privacy-safe synthetic datasets and vertical KPI report templates across 7 business sectors."
      />
      {msg && <div className="mb-4 px-3 py-2 text-xs bg-emerald-50 text-emerald-800 border border-emerald-200 rounded">{msg}</div>}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {packs.map((p) => (
          <div key={p.id} className="panel p-5 flex flex-col justify-between">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <Building2 className="w-4 h-4 text-blue-700" />
                <h3 className="text-sm font-semibold text-slate-900">{p.name}</h3>
              </div>
              <p className="text-xs text-slate-600 mb-3 leading-relaxed">{p.description}</p>
              <div className="text-[11px] font-medium text-slate-500 mb-1.5">Included Reports:</div>
              <ul className="space-y-1 text-xs text-slate-700 list-disc pl-4">
                {p.reports.map((r: string) => <li key={r}>{r}</li>)}
              </ul>
            </div>
            <button onClick={() => provision(p.id, p.name)} className="btn-primary text-xs mt-5 self-start">
              <Rocket className="w-3.5 h-3.5" /> Provision Synthetic Pack
            </button>
          </div>
        ))}
      </div>
    </div>
  );
};
