import { QueryClient } from "@tanstack/react-query";

const defaultApiBase = window.location.hostname.startsWith("app.")
  ? `${window.location.protocol}//api.${window.location.hostname.slice(4)}`
  : "https://api.localhost";

const API_BASE = (window as any).__PORT_5000__ ?? defaultApiBase;

export { API_BASE };

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
    },
  },
});

// ---------- auth token helpers ----------
const REFRESH_KEY = "__sa_refresh_token__";

// Access token lives in memory only; refresh token persists in sessionStorage
// so a page reload (Ctrl+R) restores the session within the same tab.
function readStoredRefresh(): string | null {
  try {
    return sessionStorage.getItem(REFRESH_KEY);
  } catch {
    return null;
  }
}

let _accessToken: string | null = null;
let _refreshToken: string | null = readStoredRefresh();

export function setTokens(access: string, refresh: string) {
  _accessToken = access;
  _refreshToken = refresh;
  try {
    sessionStorage.setItem(REFRESH_KEY, refresh);
  } catch {
    /* storage unavailable (sandboxed iframe) — session stays in-memory */
  }
}

export function getAccessToken(): string | null {
  return _accessToken;
}

export function getRefreshToken(): string | null {
  return _refreshToken;
}

export function clearTokens() {
  _accessToken = null;
  _refreshToken = null;
  try {
    sessionStorage.removeItem(REFRESH_KEY);
  } catch {
    /* ignore */
  }
}

async function refreshTokens(): Promise<boolean> {
  const refresh = getRefreshToken();
  if (!refresh) return false;
  try {
    const res = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh }),
    });
    if (!res.ok) return false;
    const tokens = await res.json();
    setTokens(tokens.access_token, tokens.refresh_token);
    return true;
  } catch {
    return false;
  }
}

// ---------- fetch wrapper ----------
export async function apiRequest<T = unknown>(
  method: string,
  path: string,
  body?: unknown,
  options?: RequestInit,
  retried = false,
): Promise<T> {
  const token = getAccessToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options?.headers as Record<string, string>),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const url = `${API_BASE}${path}`;
  const res = await fetch(url, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    ...options,
  });

  if (res.status === 401 && !retried && getRefreshToken() && (await refreshTokens())) {
    return apiRequest<T>(method, path, body, options, true);
  }

  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(text || `HTTP ${res.status}`);
  }

  if (res.status === 204) return undefined as T;

  const contentType = res.headers.get("Content-Type") ?? "";
  if (!contentType.includes("application/json")) {
    throw new Error(`API returned ${contentType || "unknown content"} instead of JSON: ${url}`);
  }

  return res.json() as Promise<T>;
}

// Default query function for tanstack-query (used only when no queryFn is provided inline)
queryClient.setDefaultOptions({
  queries: {
    queryFn: async ({ queryKey }) => {
      const [path] = queryKey as string[];
      return apiRequest("GET", path as string);
    },
  },
});
