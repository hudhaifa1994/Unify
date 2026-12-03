const TOKEN_KEY = 'akkad_access_token';
const REFRESH_KEY = 'akkad_refresh_token';

// In-memory fallback so sessions still work cleanly inside restricted preview iframes
let memAccessToken: string | null = null;
let memRefreshToken: string | null = null;
let inflightRefresh: Promise<boolean> | null = null;

function safeGet(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function safeSet(key: string, value: string) {
  try {
    localStorage.setItem(key, value);
  } catch {
    // ignore storage restriction
  }
}

function safeRemove(key: string) {
  try {
    localStorage.removeItem(key);
  } catch {
    // ignore
  }
}

export function getAccessToken(): string | null {
  return memAccessToken || safeGet(TOKEN_KEY);
}

export function getRefreshToken(): string | null {
  return memRefreshToken || safeGet(REFRESH_KEY);
}

export function setTokens(access: string, refresh: string) {
  memAccessToken = access;
  memRefreshToken = refresh;
  safeSet(TOKEN_KEY, access);
  safeSet(REFRESH_KEY, refresh);
}

export function clearTokens() {
  memAccessToken = null;
  memRefreshToken = null;
  safeRemove(TOKEN_KEY);
  safeRemove(REFRESH_KEY);
}

export function newIdempotencyKey(): string {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  return `idem-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

async function tryRefresh(): Promise<boolean> {
  if (inflightRefresh) return inflightRefresh;
  inflightRefresh = (async () => {
    const refresh = getRefreshToken();
    if (!refresh) return false;
    try {
      const resp = await fetch('/api/v1/auth/refresh', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refresh }),
      });
      if (!resp.ok) {
        clearTokens();
        return false;
      }
      const data = await resp.json();
      setTokens(data.access_token, data.refresh_token);
      return true;
    } catch {
      return false;
    } finally {
      inflightRefresh = null;
    }
  })();
  return inflightRefresh;
}

export async function apiRequest<T = any>(
  path: string,
  options: {
    method?: string;
    body?: any;
    idempotent?: boolean;
    isFormData?: boolean;
  } = {}
): Promise<T> {
  const method = options.method || 'GET';
  const buildHeaders = () => {
    const headers: Record<string, string> = {};
    const token = getAccessToken();
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
      headers['X-Akkad-Token'] = token;
    }
    if (!options.isFormData && options.body !== undefined) {
      headers['Content-Type'] = 'application/json';
    }
    if (options.idempotent) {
      headers['Idempotency-Key'] = newIdempotencyKey();
    }
    return headers;
  };

  const doFetch = () =>
    fetch(`/api/v1${path}`, {
      method,
      headers: buildHeaders(),
      body: options.isFormData ? options.body : options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });

  let resp = await doFetch();
  if (resp.status === 401 && !path.startsWith('/auth/')) {
    const ok = await tryRefresh();
    if (ok) {
      resp = await doFetch();
    }
  }

  if (!resp.ok) {
    let message = `خطأ في الطلب (${resp.status})`;
    try {
      const errData = await resp.json();
      if (errData?.detail) {
        message = typeof errData.detail === 'string' ? errData.detail : JSON.stringify(errData.detail);
      }
    } catch {
      // ignore
    }
    throw new Error(message);
  }

  if (resp.status === 204) return undefined as T;
  return resp.json();
}

export function buildDownloadUrl(path: string): string {
  const token = getAccessToken() || '';
  const sep = path.includes('?') ? '&' : '?';
  return `/api/v1${path}${sep}token=${encodeURIComponent(token)}`;
}
