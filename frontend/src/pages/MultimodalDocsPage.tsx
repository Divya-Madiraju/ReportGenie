import React, { useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { PageHeader, StatusBadge } from '../components/UI';

export const MultimodalDocsPage: React.FC = () => {
  const [text, setText] = useState('Invoice Date: 2026-12-01\nVendor: Northwind Analytics\nTotal: $14,850.00\nMargin: 32.5%\nContact: billing@northwind.example');
  const [extracted, setExtracted] = useState<any>(null);
  const [docA, setDocA] = useState('');
  const [docB, setDocB] = useState('');
  const [comparison, setComparison] = useState<any>(null);
  const [createdReport, setCreatedReport] = useState<any>(null);

  const { data: caps } = useQuery<any>({ queryKey: ['mm-caps'], queryFn: () => apiRequest('/multimodal/capabilities') });
  const { data: docs = [] } = useQuery<any[]>({ queryKey: ['v6-docs'], queryFn: () => apiRequest('/documents') });

  const extract = useMutation({
    mutationFn: () => apiRequest('/multimodal/extract', { method: 'POST', body: JSON.stringify({ text }) }),
    onSuccess: (res) => setExtracted(res),
  });

  const compare = useMutation({
    mutationFn: () => apiRequest('/multimodal/compare', { method: 'POST', body: JSON.stringify({ doc_a_id: Number(docA), doc_b_id: Number(docB) }) }),
    onSuccess: (res) => setComparison(res),
  });

  const toReport = useMutation({
    mutationFn: (docId: number) => apiRequest('/multimodal/to-report', { method: 'POST', body: JSON.stringify({ doc_id: docId }) }),
    onSuccess: (res) => setCreatedReport(res),
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Multimodal Document Intelligence"
        subtitle="Structured key-value & entity extraction, document comparison, OCR capability status, and document-to-report conversion."
      />
      {caps && (
        <div className="panel p-3 flex flex-wrap items-center gap-3 text-xs">
          <span className="font-semibold text-slate-700">Local Capabilities:</span>
          <StatusBadge status={caps.text_extraction ? 'active' : 'disabled'} /><span>Text</span>
          <StatusBadge status={caps.csv_table_extraction ? 'active' : 'disabled'} /><span>CSV Tables</span>
          <StatusBadge status={caps.ocr_tesseract_installed ? 'active' : 'warning'} /><span>Optional OCR</span>
          <StatusBadge status={caps.pdf_parser_installed ? 'active' : 'warning'} /><span>Optional PDF Parser</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="panel p-4 space-y-2.5">
          <div className="text-xs font-semibold text-slate-700">Structured Entity Extractor</div>
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={6} className="w-full px-3 py-2 text-xs font-mono border border-slate-300 rounded" />
          <button onClick={() => extract.mutate()} className="px-4 py-1.5 text-xs font-medium bg-blue-700 text-white rounded hover:bg-blue-800">
            Extract Structured Fields
          </button>
          {extracted && (
            <pre className="p-2.5 text-[11px] bg-slate-900 text-slate-100 rounded overflow-auto max-h-48">
              {JSON.stringify(extracted, null, 2)}
            </pre>
          )}
        </div>

        <div className="panel p-4 space-y-3 text-xs">
          <div className="font-semibold text-slate-700">Compare Documents & Convert to Report</div>
          <div className="flex flex-wrap gap-2">
            <select value={docA} onChange={(e) => setDocA(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white">
              <option value="">Document A...</option>
              {docs.map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}
            </select>
            <select value={docB} onChange={(e) => setDocB(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white">
              <option value="">Document B...</option>
              {docs.map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}
            </select>
            <button onClick={() => compare.mutate()} disabled={!docA || !docB} className="px-3 py-1.5 bg-slate-900 text-white rounded disabled:opacity-50">
              Compare
            </button>
            <button onClick={() => toReport.mutate(Number(docA))} disabled={!docA} className="px-3 py-1.5 bg-emerald-700 text-white rounded disabled:opacity-50">
              Convert A to Report
            </button>
          </div>
          {createdReport && (
            <div className="p-2.5 bg-emerald-50 border border-emerald-200 rounded">
              Created draft report #{createdReport.report_id}: <strong>{createdReport.name}</strong>
            </div>
          )}
          {comparison && (
            <div className="space-y-2">
              <div className="font-medium text-slate-800">Similarity: {comparison.similarity_pct}%</div>
              <pre className="p-2 bg-slate-50 border border-slate-200 rounded overflow-auto max-h-48 text-[11px]">
                {(comparison.diff_preview || []).join('\n') || 'Documents are identical.'}
              </pre>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
