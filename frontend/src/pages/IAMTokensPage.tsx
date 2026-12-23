import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { KeyRound, Plus } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader } from '../components/UI';

export const IAMTokensPage: React.FC = () => {
  const qc = useQueryClient();
  const [name, setName] = useState('CI Reporting Token');
  const [onceToken, setOnceToken] = useState('');
  const { data: tokens = [] } = useQuery<any[]>({ queryKey: ['iam-tokens'], queryFn: () => apiRequest('/iam/tokens') });
  const { data: dash } = useQuery<any>({ queryKey: ['iam-dash'], queryFn: () => apiRequest('/iam/security-dashboard') });

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiRequest('/iam/tokens', { method: 'POST', body: JSON.stringify({ name }) });
    setOnceToken(res.token_once);
    qc.invalidateQueries({ queryKey: ['iam-tokens'] });
    qc.invalidateQueries({ queryKey: ['iam-dash'] });
  };

  return (
    <div>
      <PageHeader title="Security Administration & API Tokens" subtitle="SHA-256 hashed scoped API tokens (shown once), MFA adoption, active sessions, and IAM event counts." />
      {dash && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-5">
          <MetricCard label="Total Users" value={dash.total_users} />
          <MetricCard label="MFA Enabled" value={dash.mfa_enabled_users} />
          <MetricCard label="Active Tokens" value={dash.active_api_tokens} />
          <MetricCard label="Revoked Tokens" value={dash.revoked_api_tokens} />
          <MetricCard label="IAM Events" value={dash.security_events} />
        </div>
      )}
      <form onSubmit={create} className="panel p-4 mb-5 flex gap-2">
        <input className="input-ctrl flex-1" required value={name} onChange={(e) => setName(e.target.value)} />
        <button type="submit" className="btn-primary"><Plus className="w-3.5 h-3.5" /> Issue Scoped Token</button>
      </form>
      {onceToken && <div className="mb-5 p-3 bg-amber-50 border border-amber-300 rounded text-xs font-mono break-all"><KeyRound className="w-3.5 h-3.5 inline mr-1" /> Copy now (never shown again): <strong>{onceToken}</strong></div>}
      <div className="panel p-4"><DataTable columns={['id', 'name', 'token_prefix', 'is_revoked', 'expires_at']} rows={tokens} emptyText="No API tokens issued yet." /></div>
    </div>
  );
};
