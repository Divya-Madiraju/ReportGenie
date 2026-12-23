import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader } from '../components/UI';

export const DeveloperIntegrationsPage: React.FC = () => {
  const qc = useQueryClient();
  const [intName, setIntName] = useState('BI Export Partner App');
  const [whUrl, setWhUrl] = useState('https://example.org/webhooks/reportgenie');
  const [lastSecret, setLastSecret] = useState('');
  const [lastDelivery, setLastDelivery] = useState<any>(null);

  const { data: overview } = useQuery<any>({ queryKey: ['dev-ov'], queryFn: () => apiRequest('/developer/overview') });
  const { data: integrations = [] } = useQuery<any[]>({ queryKey: ['dev-int'], queryFn: () => apiRequest('/developer/integrations') });
  const { data: webhooks = [] } = useQuery<any[]>({ queryKey: ['dev-wh'], queryFn: () => apiRequest('/developer/webhooks') });

  const regInt = useMutation({
    mutationFn: () => apiRequest('/developer/integrations', { method: 'POST', body: JSON.stringify({ name: intName, api_version: 'v1', rate_limit_rpm: 120 }) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['dev-int'] }); qc.invalidateQueries({ queryKey: ['dev-ov'] }); },
  });

  const regWh = useMutation({
    mutationFn: () => apiRequest('/developer/webhooks', { method: 'POST', body: JSON.stringify({ url: whUrl, events: ['report.generated', 'dq.incident'] }) }),
    onSuccess: (res: any) => { setLastSecret(res.signing_secret_once); qc.invalidateQueries({ queryKey: ['dev-wh'] }); qc.invalidateQueries({ queryKey: ['dev-ov'] }); },
  });

  const testWh = useMutation({
    mutationFn: (id: number) => apiRequest(`/developer/webhooks/${id}/test-delivery`, { method: 'POST', body: JSON.stringify({ event_type: 'report.generated' }) }),
    onSuccess: (res) => setLastDelivery(res),
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Developer Integrations"
        subtitle="Versioned API integration registry, HMAC-SHA256 signed webhooks, retry policies, and backward-compatible API versioning guidance."
      />
      {overview && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <MetricCard label="Integrations" value={overview.integrations_count} />
          <MetricCard label="Active API Tokens" value={overview.active_tokens} />
          <MetricCard label="Webhooks" value={overview.webhooks_count} />
          <MetricCard label="Stable API" value={overview.api_versioning_policy.current_stable} />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
        <div className="panel p-4 space-y-2.5">
          <div className="font-semibold text-slate-700">Register API Integration</div>
          <div className="flex gap-2">
            <input value={intName} onChange={(e) => setIntName(e.target.value)} className="flex-1 px-2.5 py-1.5 border border-slate-300 rounded" />
            <button onClick={() => regInt.mutate()} className="px-4 py-1.5 bg-blue-700 text-white rounded font-medium">Register</button>
          </div>
          <DataTable columns={['id', 'name', 'api_version', 'rate_limit_rpm', 'status']} rows={integrations} emptyText="No integrations registered." maxHeight="180px" />
        </div>

        <div className="panel p-4 space-y-2.5">
          <div className="font-semibold text-slate-700">Signed Webhooks (No Plaintext Stored)</div>
          <div className="flex gap-2">
            <input value={whUrl} onChange={(e) => setWhUrl(e.target.value)} className="flex-1 px-2.5 py-1.5 border border-slate-300 rounded" />
            <button onClick={() => regWh.mutate()} className="px-4 py-1.5 bg-slate-900 text-white rounded font-medium">Add Webhook</button>
          </div>
          {lastSecret && <div className="p-2 bg-amber-50 border border-amber-200 rounded break-all">One-time signing secret: <code>{lastSecret}</code></div>}
          {lastDelivery && <div className="p-2 bg-emerald-50 border border-emerald-200 rounded">Test signature: <code className="break-all">{lastDelivery.signature_sha256.slice(0, 32)}...</code></div>}
          <div className="space-y-1.5">
            {webhooks.map((w) => (
              <div key={w.id} className="p-2 border border-slate-200 rounded flex items-center justify-between gap-2">
                <span className="truncate">{w.url} ({w.secret_prefix}...)</span>
                <button onClick={() => testWh.mutate(w.id)} className="px-2.5 py-1 bg-emerald-700 text-white rounded shrink-0">Test Delivery</button>
              </div>
            ))}
          </div>
        </div>
      </div>

      {overview && (
        <div className="panel p-4 text-xs space-y-2">
          <div className="font-semibold text-slate-700">API Versioning Policy & Examples</div>
          <div className="text-slate-600">{overview.api_versioning_policy.guideline}</div>
          {overview.examples.map((ex: any) => (
            <pre key={ex.title} className="p-2 bg-slate-900 text-slate-100 rounded overflow-auto text-[11px]">{ex.curl}</pre>
          ))}
        </div>
      )}
    </div>
  );
};
