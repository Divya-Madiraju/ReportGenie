import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { MessageSquare, Plus, Send } from 'lucide-react';
import { apiRequest } from '../api/client';
import { PageHeader } from '../components/UI';
import type { Dataset } from '../types';

export const CopilotPage: React.FC = () => {
  const qc = useQueryClient();
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [dsId, setDsId] = useState<number>(0);
  const [msg, setMsg] = useState('');
  const { data: datasets = [] } = useQuery<Dataset[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: convs = [] } = useQuery<any[]>({ queryKey: ['copilot-convs'], queryFn: () => apiRequest('/copilot/conversations') });
  const activeId = selectedId ?? convs[0]?.id ?? null;
  const { data: messages = [] } = useQuery<any[]>({ queryKey: ['copilot-msgs', activeId], queryFn: () => apiRequest(`/copilot/conversations/${activeId}/messages`), enabled: !!activeId });
  const effDs = dsId || datasets[0]?.id || 0;

  const startConv = async () => {
    const c = await apiRequest('/copilot/conversations', { method: 'POST', body: JSON.stringify({ title: `Analysis Thread ${convs.length + 1}`, dataset_id: effDs }) });
    qc.invalidateQueries({ queryKey: ['copilot-convs'] });
    setSelectedId(c.id);
  };

  const ask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeId || !msg.trim()) return;
    await apiRequest(`/copilot/conversations/${activeId}/ask`, { method: 'POST', body: JSON.stringify({ message: msg }) });
    setMsg('');
    qc.invalidateQueries({ queryKey: ['copilot-msgs', activeId] });
  };

  return (
    <div>
      <PageHeader
        title="AI Business Copilot"
        subtitle="Multi-turn conversational analytics grounded in authorized datasets and semantic KPIs — zero paid API keys required."
        actions={
          <div className="flex gap-2">
            <select className="input-ctrl w-52" value={effDs} onChange={(e) => setDsId(Number(e.target.value))}>{datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select>
            <button onClick={startConv} className="btn-primary"><Plus className="w-3.5 h-3.5" /> New Thread</button>
          </div>
        }
      />
      <div className="grid grid-cols-12 gap-4">
        <div className="col-span-12 lg:col-span-3 space-y-2">
          {convs.map((c) => (
            <button key={c.id} onClick={() => setSelectedId(c.id)} className={`w-full text-left panel p-3 text-xs ${activeId === c.id ? 'border-blue-600 ring-1 ring-blue-600' : ''}`}>
              <div className="font-semibold text-slate-900 flex items-center gap-1.5"><MessageSquare className="w-3.5 h-3.5 text-blue-700" /> {c.title}</div>
            </button>
          ))}
        </div>
        <div className="col-span-12 lg:col-span-9 panel p-4 flex flex-col h-[500px]">
          <div className="flex-1 overflow-auto space-y-2.5 mb-3">
            {messages.length === 0 && <div className="text-xs text-slate-400 text-center py-12">Ask e.g. &ldquo;Summarize this dataset&rdquo;, &ldquo;What is the average revenue?&rdquo;, or &ldquo;Show key insights&rdquo;.</div>}
            {messages.map((m) => (
              <div key={m.id} className={`p-3 rounded text-xs max-w-2xl ${m.role === 'user' ? 'ml-auto bg-blue-700 text-white' : 'bg-slate-100 text-slate-800 border border-slate-200'}`}>
                {m.content}
              </div>
            ))}
          </div>
          <form onSubmit={ask} className="flex gap-2 border-t border-slate-200 pt-3">
            <input className="input-ctrl flex-1" value={msg} onChange={(e) => setMsg(e.target.value)} placeholder="Ask the Business Copilot..." disabled={!activeId} />
            <button type="submit" className="btn-primary" disabled={!activeId}><Send className="w-3.5 h-3.5" /> Send</button>
          </form>
        </div>
      </div>
    </div>
  );
};
