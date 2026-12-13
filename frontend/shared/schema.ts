// Shared types matching the backend API schemas

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface ProfileResponse {
  id: string;
  email: string;
  role: string;
  first_name: string | null;
  last_name: string | null;
  bio: string | null;
  avatar_url: string | null;
  is_verified: boolean;
  full_name: string | null;
}

export interface SecurityResponse {
  ticker: string;
  name: string;
  exchange: string | null;
  sector: string | null;
  is_active: boolean;
}

export interface SecuritiesListResponse {
  items: SecurityResponse[];
  total: number;
}

export interface PriceBarResponse {
  time: string;
  ticker: string;
  open: number | null;
  high: number | null;
  low: number | null;
  close: number;
  volume: number | null;
  source: string | null;
}

export interface OHLCVResponse {
  ticker: string;
  interval: string;
  bars: PriceBarResponse[];
}

export interface DividendResponse {
  ticker: string;
  ex_date: string;
  pay_date: string | null;
  amount: number;
  currency: string;
}

export interface MarketIndexResponse {
  index_code: string;
  name: string;
  description: string | null;
  is_active: boolean;
  price: string | null;
}

export interface CompanySchema {
  ticker: string;
  name: string;
  sector: string;
  industry: string;
  market_cap: number | null;
  country: string;
}

export interface FinancialMetricsSchema {
  ticker: string;
  calculated_at: string;
  pe: number | null;
  pb: number | null;
  ps: number | null;
  ev_ebitda: number | null;
  roe: number | null;
  roa: number | null;
  roic: number | null;
  gross_margin: number | null;
  net_margin: number | null;
  ebitda_margin: number | null;
  debt_equity: number | null;
  dividend_yield: number | null;
}

export interface ValuationSchema {
  model_name: string;
  estimated_value: number;
  current_price: number;
  confidence_score: number;
  is_undervalued: boolean;
  upside_pct: number;
}

export interface FinancialReportSchema {
  period: string;
  period_type: string;
  fiscal_year: number;
  fiscal_quarter: number | null;
  revenue: number | null;
  net_income: number | null;
  ebitda: number | null;
  free_cash_flow: number | null;
  eps_diluted: number | null;
  source: string;
}

export interface AnalystRatingSchema {
  analyst_firm: string;
  rating: string;
  target_price: number | null;
  rating_date: string;
}

export interface CompanyReportSchema {
  ticker: string;
  company: CompanySchema | null;
  current_price: number;
  metrics: FinancialMetricsSchema | null;
  reports: FinancialReportSchema[];
  valuations: ValuationSchema[];
  analyst_ratings: AnalystRatingSchema[];
}

export interface ScreenerResultSchema {
  items: FinancialMetricsSchema[];
  total: number;
  limit: number;
  offset: number;
}

export interface ForecastJobResponse {
  id: string;
  ticker: string;
  model_type: string;
  horizon: number;
  status: "PENDING" | "RUNNING" | "COMPLETED" | "FAILED";
  forecast_id: string | null;
  error: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface ForecastJobListResponse {
  items: ForecastJobResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface ForecastPointResponse {
  step: number;
  target_date: string;
  price: number;
  lower: number;
  upper: number;
}

export interface ForecastResultResponse {
  id: string;
  job_id: string;
  ticker: string;
  model_type: string;
  horizon: number;
  base_date: string;
  base_price: number;
  final_price: number;
  absolute_change: number;
  percent_change: number;
  points: ForecastPointResponse[];
  created_at: string;
}

export interface ForecastHistoryItem {
  id: string;
  job_id: string;
  ticker: string;
  model_type: string;
  horizon: number;
  base_date: string;
  base_price: number;
  final_price: number;
  percent_change: number;
  created_at: string;
}

export interface ForecastHistoryResponse {
  items: ForecastHistoryItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface ModelMetricResponse {
  split: string;
  horizon: number;
  mae: number;
  rmse: number;
  mape: number;
  direction_accuracy: number;
}

export interface ForecastModelResponse {
  id: string;
  ticker: string;
  model_type: string;
  version: number;
  parameters: Record<string, unknown>;
  training_start: string;
  training_end: string;
  status: "TRAINED" | "ACTIVE" | "ARCHIVED";
  validation_score: number | null;
  created_at: string;
  metrics: ModelMetricResponse[];
}

export interface ForecastModelListResponse {
  items: ForecastModelResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface BacktestAcceptedResponse {
  id: string;
  task_id: string;
  status: string;
}

export interface BacktestRunResponse {
  id: string;
  ticker: string;
  model_type: string;
  horizon: number;
  origins: number;
  status: "PENDING" | "RUNNING" | "COMPLETED" | "FAILED";
  error: string | null;
  period_start: string | null;
  period_end: string | null;
  created_at: string;
  completed_at: string | null;
  metrics: ModelMetricResponse[];
}

export interface UserSummaryResponse {
  id: string;
  email: string;
  role: string;
  is_active: boolean;
  is_verified: boolean;
  full_name: string | null;
}

export interface ForecastRoleResponse {
  user_id: string;
  role: string;
}
