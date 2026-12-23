import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { DataTable, MetricCard, PageHeader, StatusBadge } from '../components/UI';

export const DataMarketplacePage: React.FC = () => {
  const qc = useQueryClient();
  const [search, setSearch] = useState('');
  const [datasetId, setDatasetId] = useState('');
  const [title, setTitle] = useState('');
  const [visibility, setVisibility] = useState('public_org');

  const { data: datasets = [] } = useQuery<any[]>({ queryKey: ['datasets'], queryFn: () => apiRequest('/datasets') });
  const { data: listings = [] } = useQuery<any[]>({
    queryKey: ['dmkt-listings', search],
    queryFn: () => apiRequest(`/data-marketplace/listings?q=${encodeURIComponent(search)}`),
  });
  const { data: requests = [] } = useQuery<any[]>({
    queryKey: ['dmkt-requests'],
    queryFn: () => apiRequest('/data-marketplace/access-requests'),
  });

  const publish = useMutation({
    mutationFn: () =>
      apiRequest('/data-marketplace/listings', {
        method: 'POST',
        body: JSON.stringify({ dataset_id: Number(datasetId || datasets[0]?.id), title, visibility, category: 'analytics' }),
      }),
    onSuccess: () => {
      setTitle('');
      qc.invalidateQueries({ queryKey: ['dmkt-listings'] });
    },
  });

  const useItem = useMutation({
    mutationFn: (id: number) => apiRequest(`/data-marketplace/listings/${id}/use`, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dmkt-listings'] }),
  });

  const rateItem = useMutation({
    mutationFn: ({ id, rating }: { id: number; rating: number }) =>
      apiRequest(`/data-marketplace/listings/${id}/rate`, { method: 'POST', body: JSON.stringify({ rating }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dmkt-listings'] }),
  });

  const review = useMutation({
    mutationFn: ({ id, decision }: { id: number; decision: 'approved' | 'rejected' }) =>
      apiRequest(`/data-marketplace/access-requests/${id}/review`, { method: 'POST', body: JSON.stringify({ decision }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dmkt-requests'] }),
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Data Marketplace"
        subtitle="Discover governed datasets, track usage and ratings, and manage access requests. Restricted listings are hidden from unauthorized users."
      />
      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
        <MetricCard label="Visible Listings" value={listings.length} />
        <MetricCard label="Total Usage" value={listings.reduce((s, l) => s + (l.usage_count || 0), 0)} />
        <MetricCard label="Pending Requests" value={requests.filter((r) => r.status === 'pending').length} />
      </div>

      <div className="panel p-4 flex flex-wrap gap-2 text-xs">
        <select value={datasetId} onChange={(e) => setDatasetId(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white">
          {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Marketplace listing title..." className="flex-1 min-w-[200px] px-2.5 py-1.5 border border-slate-300 rounded" />
        <select value={visibility} onChange={(e) => setVisibility(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white">
          <option value="public_org">Public (Org)</option>
          <option value="restricted">Restricted</option>
          <option value="private">Private</option>
        </select>
        <button onClick={() => publish.mutate()} disabled={!title || !datasets.length} className="px-4 py-1.5 bg-blue-700 text-white rounded font-medium disabled:opacity-50">
          Publish Dataset
        </button>
      </div>

      <div className="panel p-4 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-semibold text-slate-700">Dataset Catalog</span>
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search listings..." className="px-2.5 py-1 text-xs border border-slate-300 rounded w-56" />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {listings.map((item) => (
            <div key={item.id} className="p-3 border border-slate-200 rounded bg-white text-xs space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-slate-900 truncate">{item.title}</span>
                <StatusBadge status={item.visibility} />
              </div>
              <div className="text-slate-500">v{item.version} | Rating: {item.rating_avg} ({item.rating_count}) | Uses: {item.usage_count}</div>
              <div className="flex gap-1.5">
                <button onClick={() => useItem.mutate(item.id)} className="px-2.5 py-1 bg-slate-900 text-white rounded">Use</button>
                <button onClick={() => rateItem.mutate({ id: item.id, rating: 5 })} className="px-2.5 py-1 border border-slate-300 rounded hover:bg-slate-50">Rate 5★</button>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="panel p-4 space-y-2">
        <div className="text-xs font-semibold text-slate-700">Access Request Queue</div>
        {requests.filter((r) => r.status === 'pending').length > 0 && (
          <div className="flex flex-wrap gap-2 mb-2">
            {requests.filter((r) => r.status === 'pending').map((r) => (
              <div key={r.id} className="flex items-center gap-2 p-2 border border-amber-200 bg-amber-50 rounded text-xs">
                <span>#{r.id} ({r.requester_email})</span>
                <button onClick={() => review.mutate({ id: r.id, decision: 'approved' })} className="px-2 py-0.5 bg-emerald-700 text-white rounded">Approve</button>
                <button onClick={() => review.mutate({ id: r.id, decision: 'rejected' })} className="px-2 py-0.5 bg-rose-700 text-white rounded">Reject</button>
              </div>
            ))}
          </div>
        )}
        <DataTable columns={['id', 'listing_id', 'requester_email', 'status', 'reviewed_by']} rows={requests} emptyText="No access requests recorded." />
      </div>
    </div>
  );
};
