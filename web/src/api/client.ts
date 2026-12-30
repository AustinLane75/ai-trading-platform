/**
 * Small typed wrapper around fetch for our REST API.
 *
 * - Adds the access token to every request.
 * - If the API says the token expired (401), it uses the refresh token once to get
 *   a new pair and retries the request.
 *
 * Tokens: the access token lives in memory only. The refresh token is an httpOnly
 * cookie set by the API, so no script on the page (ours or an attacker's) can read
 * it. Refresh and logout send an extra header the API requires (CSRF protection).
 */

export const API_BASE = '/api/v1'
const CSRF_HEADERS = { 'X-CSRF-Protection': '1' }
// Older versions kept the refresh token here; remove it if it's still around.
const LEGACY_REFRESH_KEY = 'atp.refresh_token'

export interface AccessToken {
  access_token: string
  token_type: string
  expires_in: number
}

export interface SecurityEvent {
  kind: string
  ip: string | null
  user_agent: string | null
  created_at: string
}

export interface User {
  id: string
  email: string
  created_at: string
}

export interface Health {
  status: string
  database: string
  trading_mode: 'paper'
  broker: 'configured' | 'not_configured'
  version: string
}

export interface Account {
  environment: 'paper'
  status: string
  currency: string
  equity: number
  last_equity: number
  cash: number
  buying_power: number
  long_market_value: number
  day_pl: number
  day_pl_pct: number
  trading_blocked: boolean
  account_blocked: boolean
}

export interface Position {
  symbol: string
  side: string
  qty: number
  avg_entry_price: number
  current_price: number
  market_value: number
  cost_basis: number
  unrealized_pl: number
  unrealized_pl_pct: number
  unrealized_intraday_pl: number
  change_today_pct: number
}

export interface Order {
  id: string
  client_order_id: string
  symbol: string
  side: string
  type: string
  status: string
  time_in_force: string
  qty: number | null
  notional: number | null
  filled_qty: number
  filled_avg_price: number | null
  limit_price: number | null
  stop_price: number | null
  created_at: string
  submitted_at: string | null
  filled_at: string | null
}

export type Period = '1W' | '1M' | '3M' | '6M' | '1A'

export interface EquityHistory {
  period: Period
  timeframe: string
  base_value: number
  points: { timestamp: string; equity: number; profit_loss: number; profit_loss_pct: number }[]
}

export interface MarketClock {
  timestamp: string
  is_open: boolean
  next_open: string
  next_close: string
}

export interface Watchlist {
  id: string
  name: string
  symbols: string[]
}

export interface Bar {
  ts: string
  open: number
  high: number
  low: number
  close: number
  volume: number
  sma_50: number | null
  sma_200: number | null
  ema_20: number | null
  rsi_14: number | null
  macd: number | null
  macd_signal: number | null
  macd_hist: number | null
  atr_14: number | null
}

export interface SymbolSummary {
  symbol: string
  as_of: string | null
  last_close: number | null
  change_pct: number | null
  sma_50: number | null
  sma_200: number | null
  rsi_14: number | null
  macd_hist: number | null
  atr_14: number | null
  above_sma_200: boolean | null
}

export interface SyncResult {
  symbols: number
  bars_written: number
  missing: string[]
}

export interface StrategyConfig {
  template: 'trend_pullback'
  sma_fast: number
  sma_slow: number
  rsi_period: number
  rsi_entry_max: number
  require_macd_rising: boolean
  min_down_days: number
  rsi_exit: number
  exit_below_sma_fast: boolean
  exit_below_sma_slow: boolean
  max_holding_days: number
  stop_atr_multiple: number
  risk_per_trade_pct: number
  max_positions: number
}

export type StrategyStatus = 'draft' | 'active' | 'paused' | 'retired'

export interface Strategy {
  id: string
  name: string
  status: StrategyStatus
  version: number
  config: StrategyConfig
  created_at: string
  updated_at: string
}

export interface Decision {
  id: string
  strategy_id: string
  strategy_name: string
  symbol: string
  action: 'buy' | 'sell'
  as_of: string
  price: number
  reasons: string[]
  status: 'pending' | 'submitted' | 'rejected' | 'skipped' | 'expired'
  qty: number | null
  risk_reasons: string[]
  created_at: string
  executed_at: string | null
}

export interface StrategyPosition {
  id: string
  strategy_id: string
  symbol: string
  qty: number
  status: 'opening' | 'open' | 'closing' | 'closed'
  entry_price: number | null
  entry_date: string | null
  stop_price: number | null
  exit_price: number | null
  exit_reason: string | null
  created_at: string
  closed_at: string | null
}

export interface PreviewResult {
  symbols_checked: number
  symbols_without_data: string[]
  signals: { symbol: string; action: string; as_of: string; price: number; reasons: string[] }[]
}

export interface RiskLimits {
  max_position_pct: number
  max_exposure_pct: number
  max_daily_loss_pct: number
  max_open_positions: number
}

export interface RiskSettings extends RiskLimits {
  trading_enabled: boolean
}

export interface KillSwitchResult {
  trading_enabled: boolean
  orders_cancelled: number
  positions_closed: number
}

export interface BacktestRequest {
  strategy_id?: string
  config?: Partial<StrategyConfig>
  name?: string
  start: string
  end: string
  initial_cash: number
  slippage_bps: number
  commission_per_share: number
}

export interface BacktestMetrics {
  total_return: number | null
  cagr: number | null
  max_drawdown: number | null
  volatility: number | null
  sharpe: number | null
  trades?: number | null
  open_at_end?: number | null
  win_rate?: number | null
  avg_win?: number | null
  avg_loss?: number | null
  profit_factor?: number | null
  avg_holding_days?: number | null
  time_invested?: number | null
}

export interface BacktestSegment {
  name: 'full' | 'train' | 'validation' | 'test'
  label: string
  start: string
  end: string
  strategy: BacktestMetrics
  benchmark: BacktestMetrics
  signals: number
  rejected: Record<string, number>
}

export interface BacktestTrade {
  symbol: string
  qty: number
  entry_date: string
  entry_price: number
  exit_date: string
  exit_price: number
  exit_reason: string
  held_days: number
  pnl: number
  return_pct: number
  open_at_end: boolean
}

export interface Backtest {
  id: string
  name: string
  strategy_id: string | null
  config: StrategyConfig
  params: {
    start: string
    end: string
    initial_cash: number
    slippage_bps: number
    commission_per_share: number
  }
  results: {
    segments: BacktestSegment[]
    equity: { date: string; strategy: number; benchmark: number | null }[]
    trades: BacktestTrade[]
    symbols: string[]
    symbols_without_data: string[]
    first_bar: string | null
    last_bar: string | null
    benchmark_symbol: string
    notes: string[]
  }
  report_card: ReportCard | null
  created_at: string
}

export type Grade = 'A' | 'B' | 'C' | 'D' | 'F'

export interface ReportCard {
  grade: Grade
  score: number
  summary: string
  checks: {
    key: string
    label: string
    mark: 'pass' | 'partial' | 'fail'
    points: number
    max_points: number
    detail: string
  }[]
}

export type HealthStatus =
  'on_track' | 'watch' | 'off_track' | 'too_early' | 'no_baseline' | 'not_running'

export interface Scorecard {
  strategy_id: string
  strategy_name: string
  strategy_status: StrategyStatus
  report_card: ReportCard | null
  health: {
    status: HealthStatus
    headline: string
    checks: { label: string; live: string; expected: string; status: 'ok' | 'watch' | 'off' }[]
    live_trades: number
    running_since: string | null
    baseline_id: string | null
    baseline_name: string | null
    baseline_same_rules: boolean
  }
  readiness: {
    done: number
    total: number
    items: { label: string; done: boolean; detail: string }[]
  }
}

export interface BacktestSummary {
  id: string
  name: string
  strategy_id: string | null
  start: string
  end: string
  total_return: number | null
  benchmark_return: number | null
  grade: Grade | null
  created_at: string
}

export interface AIStatus {
  configured: boolean
  model: string
  used_today: number
  daily_limit: number
}

export interface StrategyDraft {
  name: string
  summary: string
  reasoning: string[]
  unsupported: string[]
  config: StrategyConfig
  model: string
}

export interface Explanation {
  summary: string
  points: string[]
  model: string
}

export interface NewsArticle {
  id: number
  headline: string
  summary: string
  source: string
  url: string
  symbols: string[]
  published_at: string
}

export interface NewsSyncResult {
  symbols: number
  fetched: number
  new: number
}

export interface Briefing {
  day: string
  headline: string
  account: string[]
  activity: string[]
  news: {
    symbol: string
    note: string
    articles: { id: number; headline: string; source: string; url: string }[]
  }[]
  model: string
  created_at: string
}

export interface CoachReview {
  period_start: string
  period_end: string
  headline: string
  stats: {
    account_change: number | null
    benchmark_change: number | null
    bought: number
    completed: number
    winners: number
    realized_pl: number
    blocked: number
  }
  recap: string[]
  lesson_title: string
  lesson: string
  suggestion: {
    kind: 'experiment' | 'create_strategy' | 'run_backtest' | 'keep_going'
    title: string
    why: string
    strategy_id: string | null
    strategy_name: string | null
    setting: keyof StrategyConfig | null
    setting_label: string | null
    current: number | boolean | null
    proposed: number | boolean | null
    config: StrategyConfig | null
  }
  model: string
  created_at: string
}

export class ApiError extends Error {
  readonly status: number
  readonly code?: string

  constructor(status: number, message: string, code?: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

let accessToken: string | null = null

export const tokens = {
  set(token: AccessToken) {
    accessToken = token.access_token
  },
  clear() {
    accessToken = null
    localStorage.removeItem(LEGACY_REFRESH_KEY)
  },
  hasAccessToken(): boolean {
    return accessToken !== null
  },
}

async function errorFrom(response: Response): Promise<ApiError> {
  let message = `Request failed (${response.status})`
  let code: string | undefined
  try {
    const body = await response.json()
    if (typeof body.detail === 'string') message = body.detail
    else if (Array.isArray(body.detail) && body.detail[0]?.msg) message = body.detail[0].msg
    if (typeof body.code === 'string') code = body.code
  } catch {
    // Body was not JSON; keep the generic message.
  }
  return new ApiError(response.status, message, code)
}

async function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers)
  if (init.body) headers.set('Content-Type', 'application/json')
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`)
  return fetch(`${API_BASE}${path}`, { ...init, headers })
}

let refreshing: Promise<boolean> | null = null

/** Use the sign-in cookie to get a new access token. Concurrent callers share one request. */
export function refreshSession(): Promise<boolean> {
  refreshing ??= (async () => {
    try {
      const response = await fetch(`${API_BASE}/auth/refresh`, {
        method: 'POST',
        credentials: 'same-origin',
        headers: CSRF_HEADERS,
      })
      if (!response.ok) {
        tokens.clear()
        return false
      }
      tokens.set(await response.json())
      return true
    } finally {
      refreshing = null
    }
  })()
  return refreshing
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response = await send(path, init)
  if (response.status === 401 && tokens.hasAccessToken() && (await refreshSession())) {
    response = await send(path, init)
  }
  if (!response.ok) throw await errorFrom(response)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export type WaitlistInterest = 'learning' | 'automating' | 'testing_ideas' | 'other'

export interface WaitlistSignup {
  email: string
  interest: WaitlistInterest | null
  created_at: string
}

export interface WaitlistSummary {
  total: number
  last_7_days: number
  by_interest: Record<string, number>
  signups: WaitlistSignup[]
}

export interface BrokerConnection {
  connected: boolean
  /** "own": connected in Settings. "server": the site owner using the keys in .env. */
  source: 'own' | 'server' | null
  account_number: string | null
  key_hint: string | null
  verified_at: string | null
}

/** Fired after the Alpaca connection changes, so balances elsewhere reload. */
export const BROKER_CHANGED = 'lanex:broker-changed'

export const api = {
  health: () => request<Health>('/health'),
  me: () => request<User>('/me'),
  login: (email: string, password: string) =>
    request<AccessToken>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  register: (email: string, password: string) =>
    request<{ message: string }>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  changePassword: (currentPassword: string, newPassword: string) =>
    request<AccessToken>('/auth/password', {
      method: 'POST',
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    }),
  deleteAccount: (password: string) =>
    request<void>('/auth/delete-account', { method: 'POST', body: JSON.stringify({ password }) }),
  securityEvents: () => request<SecurityEvent[]>('/me/security-events'),
  brokerConnection: () => request<BrokerConnection>('/me/broker'),
  connectBroker: (apiKeyId: string, secretKey: string) =>
    request<BrokerConnection>('/me/broker', {
      method: 'PUT',
      body: JSON.stringify({ api_key_id: apiKeyId, secret_key: secretKey }),
    }),
  disconnectBroker: () =>
    request<{ paused_strategies: number }>('/me/broker', { method: 'DELETE' }),
  account: () => request<Account>('/account'),
  positions: () => request<Position[]>('/portfolio/positions'),
  equityHistory: (period: Period) =>
    request<EquityHistory>(`/portfolio/equity-history?period=${period}`),
  orders: (status: 'open' | 'closed' | 'all', limit = 50) =>
    request<Order[]>(`/orders?status=${status}&limit=${limit}`),
  clock: () => request<MarketClock>('/market/clock'),
  watchlists: () => request<Watchlist[]>('/watchlists'),
  addSymbol: (watchlistId: string, symbol: string) =>
    request<Watchlist>(`/watchlists/${watchlistId}/symbols`, {
      method: 'POST',
      body: JSON.stringify({ symbol }),
    }),
  removeSymbol: (watchlistId: string, symbol: string) =>
    request<Watchlist>(`/watchlists/${watchlistId}/symbols/${encodeURIComponent(symbol)}`, {
      method: 'DELETE',
    }),
  bars: (symbol: string, limit = 250) =>
    request<Bar[]>(`/market/bars/${encodeURIComponent(symbol)}?limit=${limit}`),
  watchlistSummary: () => request<SymbolSummary[]>('/market/watchlist-summary'),
  syncBars: () => request<SyncResult>('/market/sync', { method: 'POST' }),
  strategies: () => request<Strategy[]>('/strategies'),
  createStrategy: (
    name: string,
    config: Partial<StrategyConfig> = {},
    source: 'template' | 'ai' = 'template',
  ) =>
    request<Strategy>('/strategies', {
      method: 'POST',
      body: JSON.stringify({ name, config, source }),
    }),
  updateStrategy: (id: string, changes: { name?: string; config?: StrategyConfig }) =>
    request<Strategy>(`/strategies/${id}`, { method: 'PATCH', body: JSON.stringify(changes) }),
  setStrategyStatus: (id: string, action: 'activate' | 'pause' | 'retire') =>
    request<Strategy>(`/strategies/${id}/${action}`, { method: 'POST' }),
  previewStrategy: (config: StrategyConfig) =>
    request<PreviewResult>('/strategies/preview', {
      method: 'POST',
      body: JSON.stringify(config),
    }),
  decisions: (strategyId?: string) =>
    request<Decision[]>(`/decisions${strategyId ? `?strategy_id=${strategyId}` : ''}`),
  strategyPositions: (strategyId?: string) =>
    request<StrategyPosition[]>(
      `/strategy-positions${strategyId ? `?strategy_id=${strategyId}` : ''}`,
    ),
  runBacktest: (body: BacktestRequest) =>
    request<Backtest>('/backtests', { method: 'POST', body: JSON.stringify(body) }),
  backtests: () => request<BacktestSummary[]>('/backtests'),
  backtest: (id: string) => request<Backtest>(`/backtests/${id}`),
  deleteBacktest: (id: string) => request<void>(`/backtests/${id}`, { method: 'DELETE' }),
  aiStatus: () => request<AIStatus>('/ai/status'),
  draftStrategy: (prompt: string) =>
    request<StrategyDraft>('/ai/strategy-draft', {
      method: 'POST',
      body: JSON.stringify({ prompt }),
    }),
  explainDecision: (id: string) =>
    request<Explanation>(`/ai/explain/decisions/${id}`, { method: 'POST' }),
  latestBriefing: () => request<Briefing | null>('/ai/briefings/latest'),
  writeBriefing: () => request<Briefing>('/ai/briefings', { method: 'POST' }),
  latestCoachReview: () => request<CoachReview | null>('/ai/coach/latest'),
  writeCoachReview: () => request<CoachReview>('/ai/coach', { method: 'POST' }),
  news: (symbol?: string, limit = 40) =>
    request<NewsArticle[]>(
      `/news?limit=${limit}${symbol ? `&symbol=${encodeURIComponent(symbol)}` : ''}`,
    ),
  refreshNews: () => request<NewsSyncResult>('/news/refresh', { method: 'POST' }),
  scorecards: () => request<Scorecard[]>('/scorecards'),
  scorecard: (strategyId: string) => request<Scorecard>(`/scorecards/${strategyId}`),
  riskSettings: () => request<RiskSettings>('/risk/settings'),
  updateRiskSettings: (limits: RiskLimits) =>
    request<RiskSettings>('/risk/settings', { method: 'PUT', body: JSON.stringify(limits) }),
  killSwitch: (engaged: boolean, closePositions = false) =>
    request<KillSwitchResult>('/risk/kill-switch', {
      method: 'POST',
      body: JSON.stringify({ engaged, close_positions: closePositions }),
    }),
  joinWaitlist: (email: string, interest: WaitlistInterest | null, website = '') =>
    request<{ ok: boolean; message: string }>('/waitlist', {
      method: 'POST',
      body: JSON.stringify({ email, interest, website }),
    }),
  waitlistAccess: () => request<{ owner: boolean }>('/waitlist/access'),
  waitlist: () => request<WaitlistSummary>('/waitlist'),
  logout: () => request<void>('/auth/logout', { method: 'POST', headers: CSRF_HEADERS }),
}
