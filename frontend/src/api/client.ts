const API_BASE = '/api/v1';

export function getStoredToken(): string | null {
  return localStorage.getItem('rg_access_token');
}

export function setStoredTokens(access: string, refresh?: string) {
  localStorage.setItem('rg_access_token', access);
  if (refresh) localStorage.setItem('rg_refresh_token', refresh);
}

export function clearStoredTokens() {
  localStorage.removeItem('rg_access_token');
  localStorage.removeItem('rg_refresh_token');
}

export async function apiRequest<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string>),
  };
  if (!(options.body instanceof FormData)) {
    headers['Content-Type'] = headers['Content-Type'] || 'application/json';
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (res.status === 204) {
    return undefined as unknown as T;
  }
  const text = await res.text();
  let data: any = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text };
  }
  if (!res.ok) {
    const msg =
      typeof data?.detail === 'string'
        ? data.detail
        : data?.detail?.message || `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return data as T;
}

export async function downloadAuthenticatedFile(url: string, filename: string) {
  const token = getStoredToken();
  const res = await fetch(url, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) throw new Error('Download failed');
  const blob = await res.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = objUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objUrl);
}
