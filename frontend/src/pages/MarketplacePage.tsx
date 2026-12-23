import React from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Store } from 'lucide-react';
import { apiRequest } from '../api/client';
import { PageHeader, StatusBadge } from '../components/UI';

export const MarketplacePage: React.FC = () => {
  const qc = useQueryClient();
  const { data: connectors = [] } = useQuery<any[]>({ queryKey: ['marketplace'], queryFn: () => apiRequest('/marketplace/connectors') });

  return (
    <div>
      <PageHeader
        title="Integration Marketplace"
        subtitle="Discover, install, and version connectors across cloud warehouses, CRMs, ERPs, billing, marketing, and data lakes."
      />
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {connectors.map((c) => (
          <div key={c.id} className="panel p-4 flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-1">
                <span className="text-sm font-semibold text-slate-900 flex items-center gap-1.5"><Store className="w-4 h-4 text-blue-700" /> {c.name}</span>
                <StatusBadge status={c.is_installed ? 'active' : 'info'} />
              </div>
              <div className="text-[11px] text-slate-500 capitalize mb-2">{c.category} · v{c.version} · {c.provider}</div>
              <p className="text-xs text-slate-600 leading-relaxed">{c.description}</p>
            </div>
            <button
              onClick={async () => {
                await apiRequest(`/marketplace/connectors/${c.id}/toggle-install`, { method: 'POST' });
                qc.invalidateQueries({ queryKey: ['marketplace'] });
              }}
              className={`mt-4 text-xs self-start ${c.is_installed ? 'btn-secondary' : 'btn-primary'}`}
            >
              {c.is_installed ? 'Uninstall' : 'Install Connector'}
            </button>
          </div>
        ))}
      </div>
    </div>
  );
};
