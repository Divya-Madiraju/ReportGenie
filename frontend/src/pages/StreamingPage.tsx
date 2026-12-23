import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Activity, Plus, Send } from 'lucide-react';
import { apiRequest } from '../api/client';
import { MetricCard, PageHeader } from '../components/UI';

export const StreamingPage: React.FC = () => {
  const qc = useQueryClient();
  const [name, setName] = useState('Live Orders Stream');
  const [val, setVal] = useState('249.50');
  const [win, setWin] = useState<any>(null);
  const { data: channels = [] } = useQuery<any[]>({ queryKey: ['stream-channels'], queryFn: () => apiRequest('/streaming/channels') });

  return (
    <div>
      <PageHeader title="Real-Time Streaming Analytics" subtitle="Local event ingestion bus with tumbling window aggregations, backpressure caps, dead-letter queue, and replay." />
      <div className="panel p-4 mb-5 flex gap-2">
        <input className="input-ctrl flex-1" value={name} onChange={(e) => setName(e.target.value)} />
        <button onClick={async () => { await apiRequest('/streaming/channels', { method: 'POST', body: JSON.stringify({ name, metric_key: 'amount', window_seconds: 60 }) }); qc.invalidateQueries({ queryKey: ['stream-channels'] }); }} className="btn-primary"><Plus className="w-3.5 h-3.5" /> Create Channel</button>
      </div>
      <div className="space-y-3 mb-5">
        {channels.map((c) => (
          <div key={c.id} className="panel p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div><div className="font-semibold text-sm text-slate-900">{c.name}</div><div className="text-slate-500">Metric: {c.metric_key} · Window: {c.window_seconds}s · Events: {c.event_count} · DLQ: {c.dead_letters}</div></div>
            <div className="flex gap-2 items-center">
              <input className="input-ctrl w-24" value={val} onChange={(e) => setVal(e.target.value)} />
              <button onClick={async () => { await apiRequest(`/streaming/channels/${c.id}/events`, { method: 'POST', body: JSON.stringify({ payload: { amount: Number(val) } }) }); qc.invalidateQueries({ queryKey: ['stream-channels'] }); }} className="btn-secondary"><Send className="w-3 h-3" /> Push</button>
              <button onClick={async () => setWin(await apiRequest(`/streaming/channels/${c.id}/window`))} className="btn-primary"><Activity className="w-3 h-3" /> Window Stats</button>
            </div>
          </div>
        ))}
      </div>
      {win && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <MetricCard label="Events in Window" value={win.count} />
          <MetricCard label="Window Sum" value={win.sum} />
          <MetricCard label="Window Avg" value={win.avg} />
          <MetricCard label="Window Max" value={win.max} />
        </div>
      )}
    </div>
  );
};
