// Typed API helpers for all backend services
import { API_BASE, apiRequest, setTokens, clearTokens, getRefreshToken, getAccessToken } from "./queryClient";
import type {
  TokenResponse,
  ProfileResponse,
  SecuritiesListResponse,
  SecurityResponse,
  OHLCVResponse,
  DividendResponse,
  MarketIndexResponse,
  CompanyReportSchema,
  ScreenerResultSchema,
  ForecastJobResponse,
  ForecastJobListResponse,
  ForecastResultResponse,
  ForecastHistoryResponse,
  ForecastModelListResponse,
  ForecastModelResponse,
  BacktestAcceptedResponse,
  BacktestRunResponse,
  UserSummaryResponse,
  ForecastRoleResponse,
} from "@shared/schema";

// ── Auth ──────────────────────────────────────────────────

const AUTH = "/api/v1/auth";

export const authApi = {
  register: (data: { email: string; password: string; first_name?: string; last_name?: string }) =>
    apiRequest<TokenResponse>("POST", `${AUTH}/register`, data),

  login: (email: string, password: string) =>
    apiRequest<TokenResponse>("POST", `${AUTH}/login`, { email, password }),

  logout: () => apiRequest<void>("POST", `${AUTH}/logout`),

  me: () => apiRequest<ProfileResponse>("GET", `${AUTH}/me`),

  updateProfile: (data: {
    first_name?: string | null;
    last_name?: string | null;
    bio?: string | null;
    avatar_url?: string | null;
  }) => apiRequest<ProfileResponse>("PATCH", `${AUTH}/me/profile`, data),

  changePassword: (data: { current_password: string; new_password: string }) =>
    apiRequest<void>("POST", `${AUTH}/me/password`, data),

  listUsers: () => apiRequest<UserSummaryResponse[]>("GET", `${AUTH}/users`),

  setRole: (userId: string, role: string) =>
    apiRequest<ProfileResponse>("PATCH", `${AUTH}/users/${userId}/role`, { role }),

  refresh: async () => {
    const rt = getRefreshToken();
    if (!rt) throw new Error("No refresh token");
    const tokens = await apiRequest<TokenResponse>("POST", `${AUTH}/refresh`, { refresh_token: rt });
    setTokens(tokens.access_token, tokens.refresh_token);
    return tokens;
  },
};

// ── OAuth ─────────────────────────────────────────────────
const OAUTH = "/api/v1/oauth";

export const oauthApi = {
  redirectUrl: (provider: "google" | "github") => `${API_BASE}${OAUTH}/${provider}`,
};

// ── Market ────────────────────────────────────────────────

const MARKET = "/api/v1/market";

export const marketApi = {
  searchSecurities: (q: string) =>
    apiRequest<SecuritiesListResponse>("GET", `${MARKET}/securities?q=${encodeURIComponent(q)}`),

  getSecurity: (ticker: string) =>
    apiRequest<SecurityResponse>("GET", `${MARKET}/securities/${ticker}`),

  getLastPrice: (ticker: string) =>
    apiRequest<{ ticker: string; price: string }>("GET", `${MARKET}/securities/${ticker}/price`),

  getOHLCV: (ticker: string, from: string, to: string, interval = "1d") =>
    apiRequest<OHLCVResponse>(
      "GET",
      `${MARKET}/securities/${ticker}/ohlcv?from=${from}&to=${to}&interval=${interval}`,
    ),

  getHistory: (ticker: string, from: string, to: string) =>
    apiRequest<unknown[]>("GET", `${MARKET}/securities/${ticker}/history?from=${from}&to=${to}`),

  getDividends: (ticker: string) =>
    apiRequest<DividendResponse[]>("GET", `${MARKET}/securities/${ticker}/dividends`),

  getIndices: () => apiRequest<MarketIndexResponse[]>("GET", `${MARKET}/indices`),
};

// ── Fundamental ───────────────────────────────────────────

const FUND = "/api/v1/fundamental";

export const fundamentalApi = {
  getCompany: (ticker: string) =>
    apiRequest<CompanyReportSchema>("GET", `${FUND}/companies/${ticker}/report`),

  getMetrics: (ticker: string) =>
    apiRequest<unknown>("GET", `${FUND}/companies/${ticker}/metrics`),

  getReports: (ticker: string, limit = 8) =>
    apiRequest<unknown[]>("GET", `${FUND}/companies/${ticker}/reports?limit=${limit}`),

  screener: (params: Record<string, string | number | undefined>) => {
    const qs = Object.entries(params)
      .filter(([, v]) => v !== undefined)
      .map(([k, v]) => `${k}=${v}`)
      .join("&");
    return apiRequest<ScreenerResultSchema>("GET", `${FUND}/screener${qs ? `?${qs}` : ""}`);
  },

  compare: (tickers: string[], includeValuation = true) =>
    apiRequest<CompanyReportSchema[]>("POST", `${FUND}/compare`, {
      tickers,
      include_valuation: includeValuation,
    }),
};

// ── Forecast ──────────────────────────────────────────────
const FORECAST = "/api/v1/forecast";

export const forecastApi = {
  createJob: (data: { ticker: string; model_type: string; horizon: number }) =>
    apiRequest<ForecastJobResponse>("POST", `${FORECAST}/jobs`, data),

  getJob: (id: string) => apiRequest<ForecastJobResponse>("GET", `${FORECAST}/jobs/${id}`),

  listJobs: (limit = 20, offset = 0) =>
    apiRequest<ForecastJobListResponse>("GET", `${FORECAST}/jobs?limit=${limit}&offset=${offset}`),

  getResult: (id: string) => apiRequest<ForecastResultResponse>("GET", `${FORECAST}/results/${id}`),

  getHistory: (params: Record<string, string | number | undefined>) => {
    const qs = Object.entries(params)
      .filter(([, value]) => value !== undefined && value !== "")
      .map(([key, value]) => `${key}=${encodeURIComponent(String(value))}`)
      .join("&");
    return apiRequest<ForecastHistoryResponse>("GET", `${FORECAST}/history?${qs}`);
  },

  getModels: (ticker: string) =>
    apiRequest<ForecastModelListResponse>("GET", `${FORECAST}/models?ticker=${encodeURIComponent(ticker)}&limit=100`),

  getMyRole: () => apiRequest<{ user_id: string; role: string }>("GET", `${FORECAST}/roles/me`),

  listRoleOverrides: () => apiRequest<ForecastRoleResponse[]>("GET", `${FORECAST}/roles`),

  setRoleOverride: (userId: string, role: string) =>
    apiRequest<ForecastRoleResponse>("PUT", `${FORECAST}/roles/${userId}`, { role }),

  clearRoleOverride: (userId: string) =>
    apiRequest<void>("DELETE", `${FORECAST}/roles/${userId}`),

  createBacktest: (data: { ticker: string; model_type: string; horizon: number; origins: number }) =>
    apiRequest<BacktestAcceptedResponse>("POST", `${FORECAST}/backtests`, data),

  getBacktest: (id: string) => apiRequest<BacktestRunResponse>("GET", `${FORECAST}/backtests/${id}`),

  train: (ticker: string, modelType: string) =>
    apiRequest<{ task_id: string; status: string }>("POST", `${FORECAST}/models/train`, {
      ticker,
      model_type: modelType,
    }),

  activate: (id: string) =>
    apiRequest<ForecastModelResponse>("POST", `${FORECAST}/models/${id}/activate`),

  archive: (id: string) =>
    apiRequest<ForecastModelResponse>("POST", `${FORECAST}/models/${id}/archive`),

  exportCsv: async (id: string) => {
    const response = await fetch(`${API_BASE}${FORECAST}/results/${id}/export`, {
      headers: { Authorization: `Bearer ${getAccessToken()}` },
    });
    if (!response.ok) throw new Error(await response.text());
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `forecast_${id}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  },
};
