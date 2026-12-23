import React, { useState } from 'react';
import { BarChart3, Lock, Mail } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export const LoginPage: React.FC = () => {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('admin@reportgenie.local');
  const [password, setPassword] = useState('Admin@ReportGenie2026');
  const [fullName, setFullName] = useState('');
  const [orgName, setOrgName] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      if (mode === 'login') {
        await login(email, password);
      } else {
        await register({ email, full_name: fullName, password, organization_name: orgName });
      }
    } catch (err: any) {
      setError(err.message || 'Authentication failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-100 flex">
      <div className="hidden lg:flex lg:w-5/12 bg-slate-900 text-white p-12 flex-col justify-between">
        <div>
          <div className="flex items-center gap-2.5 text-lg font-semibold tracking-tight">
            <div className="w-8 h-8 rounded bg-blue-600 flex items-center justify-center">
              <BarChart3 className="w-5 h-5" />
            </div>
            ReportGenie
          </div>
          <h2 className="mt-12 text-2xl font-semibold leading-snug text-slate-100">
            Enterprise Automated Reporting & Business Intelligence
          </h2>
          <p className="mt-4 text-sm text-slate-400 leading-relaxed">
            Unify multi-source ingestion, automated ETL transformation, data quality scoring,
            drag-and-drop report building, multi-format scheduling, and local AI/ML analytics
            inside a single governed workspace.
          </p>
        </div>
        <div className="grid grid-cols-2 gap-4 text-xs text-slate-400 border-t border-slate-800 pt-6">
          <div>
            <div className="text-slate-200 font-semibold">12 Connectors</div>
            CSV, Excel, JSON, XML, SQL, REST, Webhook, SFTP & Cloud
          </div>
          <div>
            <div className="text-slate-200 font-semibold">6 Export Formats</div>
            PDF, Excel, CSV, HTML, JSON & Word (DOCX)
          </div>
        </div>
      </div>

      <div className="flex-1 flex items-center justify-center p-6">
        <div className="w-full max-w-md bg-white border border-slate-200 rounded-md p-8 shadow-sm">
          <div className="mb-6">
            <h1 className="text-xl font-semibold text-slate-900">
              {mode === 'login' ? 'Sign in to ReportGenie' : 'Create Enterprise Workspace'}
            </h1>
            <p className="text-xs text-slate-500 mt-1">
              {mode === 'login'
                ? 'Access dashboards, ETL pipelines, report builder, and analytics.'
                : 'Provision an isolated organization with role-based access control.'}
            </p>
          </div>

          {error && (
            <div className="mb-4 px-3 py-2 text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded">
              {error}
            </div>
          )}

          <form onSubmit={submit} className="space-y-4">
            {mode === 'register' && (
              <>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Full Name</label>
                  <input className="input-ctrl" required value={fullName} onChange={(e) => setFullName(e.target.value)} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Organization Name</label>
                  <input className="input-ctrl" required value={orgName} onChange={(e) => setOrgName(e.target.value)} />
                </div>
              </>
            )}
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Work Email</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-2.5 top-2" />
                <input
                  className="input-ctrl pl-8"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-2.5 top-2" />
                <input
                  className="input-ctrl pl-8"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </div>
            </div>
            <button type="submit" disabled={busy} className="btn-primary w-full py-2">
              {busy ? 'Authenticating...' : mode === 'login' ? 'Sign In' : 'Create Workspace'}
            </button>
          </form>

          {mode === 'login' && (
            <div className="mt-5 pt-4 border-t border-slate-100">
              <div className="text-[11px] font-medium text-slate-500 mb-2">Seeded Demo Accounts (local only):</div>
              <div className="flex gap-1.5 flex-wrap">
                <button
                  type="button"
                  onClick={() => { setEmail('admin@reportgenie.local'); setPassword('Admin@ReportGenie2026'); }}
                  className="text-[11px] px-2 py-1 border border-slate-200 rounded hover:bg-slate-50 text-slate-700"
                >
                  Super Admin
                </button>
                <button
                  type="button"
                  onClick={() => { setEmail('analyst@reportgenie.local'); setPassword('Analyst@ReportGenie2026'); }}
                  className="text-[11px] px-2 py-1 border border-slate-200 rounded hover:bg-slate-50 text-slate-700"
                >
                  Data Analyst
                </button>
                <button
                  type="button"
                  onClick={() => { setEmail('viewer@reportgenie.local'); setPassword('Viewer@ReportGenie2026'); }}
                  className="text-[11px] px-2 py-1 border border-slate-200 rounded hover:bg-slate-50 text-slate-700"
                >
                  Viewer
                </button>
              </div>
            </div>
          )}

          <div className="mt-5 text-center text-xs text-slate-500">
            {mode === 'login' ? (
              <button type="button" onClick={() => setMode('register')} className="text-blue-700 hover:underline">
                Need a new organization? Register
              </button>
            ) : (
              <button type="button" onClick={() => setMode('login')} className="text-blue-700 hover:underline">
                Already have an account? Sign in
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
