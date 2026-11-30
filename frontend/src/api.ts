// Thin fetch wrapper: bearer auth, one silent refresh on 401, typed error codes.
// shortcut: tokens live in sessionStorage (cleared when the tab closes); move the refresh
// token to an HttpOnly cookie with CSRF protection before production (SECURITY.md section 3).

const KEY = 'pw.tokens'

type Tokens = { access_token: string; refresh_token: string }

export class ApiError extends Error {
  status: number
  code: string
  fields?: { loc: (string | number)[]; msg: string }[]
  constructor(status: number, code: string, message: string, fields?: ApiError['fields']) {
    super(message)
    this.status = status
    this.code = code
    this.fields = fields
  }
}

export const tokens = {
  get: (): Tokens | null => JSON.parse(sessionStorage.getItem(KEY) ?? 'null'),
  set: (t: Tokens | null) => (t ? sessionStorage.setItem(KEY, JSON.stringify(t)) : sessionStorage.removeItem(KEY)),
}

let lang = 'id'
export const setApiLang = (l: string) => (lang = l)
let onUnauthenticated = () => {}
export const setOnUnauthenticated = (fn: () => void) => (onUnauthenticated = fn)

async function raw(method: string, path: string, body?: unknown, extra?: Record<string, string>): Promise<Response> {
  const t = tokens.get()
  const form = body instanceof FormData // multipart: the browser sets Content-Type with the boundary
  return fetch(`/api/v1${path}`, {
    method,
    headers: {
      ...(form ? {} : { 'Content-Type': 'application/json' }),
      'Accept-Language': lang,
      ...(t ? { Authorization: `Bearer ${t.access_token}` } : {}),
      ...extra,
    },
    body: body === undefined ? undefined : form ? body : JSON.stringify(body),
  })
}

let refreshing: Promise<boolean> | null = null
function refresh(): Promise<boolean> {
  const t = tokens.get()
  if (!t) return Promise.resolve(false)
  // Concurrent 401s share one refresh request.
  refreshing ??= fetch('/api/v1/auth/refresh', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh_token: t.refresh_token }),
  })
    .then(async (r) => {
      tokens.set(r.ok ? await r.json() : null)
      return r.ok
    })
    .finally(() => (refreshing = null))
  return refreshing
}

async function request(method: string, path: string, body?: unknown, headers?: Record<string, string>): Promise<Response> {
  let r = await raw(method, path, body, headers)
  if (r.status === 401 && !path.startsWith('/auth/') && (await refresh())) r = await raw(method, path, body, headers)
  if (r.status === 401 && !path.startsWith('/auth/')) {
    tokens.set(null)
    onUnauthenticated()
  }
  if (!r.ok) {
    const e = (await r.json().catch(() => null))?.error
    throw new ApiError(r.status, e?.code ?? 'NETWORK', e?.message ?? r.statusText, e?.fields)
  }
  return r
}

export async function api<T = unknown>(method: string, path: string, body?: unknown, headers?: Record<string, string>): Promise<T> {
  const r = await request(method, path, body, headers)
  return (r.status === 204 ? null : await r.json()) as T
}

/** POSTs and saves the response as a file (the server names it via Content-Disposition). */
export async function download(path: string, body: unknown, fallbackName: string) {
  const r = await request('POST', path, body)
  const name = /filename="([^"]+)"/.exec(r.headers.get('Content-Disposition') ?? '')?.[1] ?? fallbackName
  const url = URL.createObjectURL(await r.blob())
  const a = Object.assign(document.createElement('a'), { href: url, download: name })
  a.click()
  URL.revokeObjectURL(url)
}

export const get = <T,>(p: string) => api<T>('GET', p)
export const post = <T,>(p: string, b?: unknown, h?: Record<string, string>) => api<T>('POST', p, b ?? {}, h)
export const patch = <T,>(p: string, b: unknown) => api<T>('PATCH', p, b)
export const del = (p: string) => api('DELETE', p)

// --- API types (mirror backend/app/schemas.py) ---
export type Money = string // decimal string, never a float
export type User = { id: string; email: string; display_name: string | null; preferred_language: 'id' | 'en' }
export type Role = 'owner' | 'admin' | 'member' | 'viewer'
export type Workspace = {
  id: string; name: string; workspace_type: 'personal' | 'household'; currency_code: string
  timezone: string; role: Role; status: 'active' | 'invited'
}
export type Member = { id: string; user_id: string; email: string; display_name: string | null; role: Role; status: string }
export type Account = {
  id: string; name: string; account_type: 'cash' | 'bank' | 'ewallet' | 'other'
  opening_balance: Money; balance: Money; currency_code: string; is_active: boolean
}
export type Category = { id: string; name: string; transaction_type: 'income' | 'expense'; is_system: boolean; system_key: string | null }
export type TxType = 'income' | 'expense' | 'transfer'
export type Transaction = {
  id: string; account_id: string; to_account_id: string | null; category_id: string | null
  transaction_type: TxType; amount: Money; currency_code: string; transaction_date: string
  description: string | null; notes: string | null; source: string
}
export type Page<T> = { items: T[]; total: number; page: number; limit: number }
export type Budget = { id: string; category_id: string | null; period_start: string; amount: Money; alert_threshold_pct: number }
export type Goal = {
  id: string; name: string; target_amount: Money; current_allocated_amount: Money; target_date: string | null
  account_id: string | null; status: 'active' | 'completed' | 'paused' | 'cancelled'
  progress_pct: string | null; required_monthly_contribution: Money | null
}
export type Contribution = { id: string; amount: Money; contribution_date: string; note: string | null }
export type Summary = {
  period: { from: string; to: string }; currency_code: string
  total_income: Money; total_expense: Money; net_cash_flow: Money; savings_rate: string | null
  transaction_count: number; expense_change_pct: string | null
  coverage: { first_transaction_date: string | null; last_transaction_date: string | null }
}
export type TrendPoint = { period_start: string; income: Money | null; expense: Money | null; transaction_count: number }
export type CategoryShare = { category_id: string | null; name: string | null; system_key: string | null; amount: Money; share_pct: string | null }
export type BudgetUse = {
  budget_id: string; category_id: string | null; amount: Money; used: Money; remaining: Money
  utilization_pct: string | null; alert_threshold_pct: number; status: 'safe' | 'approaching' | 'exceeded'
}
export type ImportJob = {
  id: string; filename: string; file_type: 'csv' | 'xlsx'; status: string; sheets: string[] | null
  mapping: Record<string, unknown> | null; total_rows: number; ready_rows: number; invalid_rows: number
  duplicate_rows: number; committed_rows: number; created_at: string; committed_at: string | null
  previously_imported: boolean; columns: string[] | null; sample_rows: (string | null)[][] | null
}
export type ImportRow = {
  row_number: number; status: 'ready' | 'invalid' | 'duplicate'; errors: string[]; warnings: string[]
  duplicate_of: string | null
  payload: { transaction_date: string | null; amount: Money | null; transaction_type: TxType | null; description: string | null; category_id: string | null }
}
export type Behavior = {
  expense_total: Money; expense_count: number; active_days: number; average_expense: Money | null
  average_daily_expense: Money; weekend_expense_share: string | null
  weekdays: { iso_weekday: number; amount: Money; transaction_count: number; share_pct: string | null }[]
  income_regularity: {
    window: { from: string; to: string }; months_observed: number
    status: 'OK' | 'INSUFFICIENT_HISTORY'; coefficient_of_variation_pct: string | null
  }
}
export type Metrics = { n: number; mae: number; rmse: number; smape_pct: number | null }
export type Forecast = {
  task: 'expense_forecast'; status: 'NOT_RUN' | 'INSUFFICIENT_HISTORY' | 'OK'
  target_period?: string; months_used: number; min_months: number; history_window: [string, string] | null
  model_name: string; model_version: string; generated_at: string; currency_code: string; stale: boolean
  value: number; last_actual: number; interval: { level_pct: number; low: number; high: number }
  backtest: { model: Metrics; naive_baseline: Metrics; beats_naive: boolean }
  limitations: string[]
}
export type AnomalyFlag = {
  id: string; transaction_id: string; transaction_date: string; amount: Money; description: string | null
  category: { id: string; name: string; system_key: string | null } | null
  score: string; typical_amount: Money; ratio: string; reference_count: number
  model_version: string; review_status: 'open' | 'confirmed' | 'dismissed'; created_at: string
}
export type AnomalyList = { model_version: string; currency_code: string; items: AnomalyFlag[] }
export type Insight = {
  key: string; rule: string; severity: 'attention' | 'info'; kind: 'observation' | 'recommendation'
  period: string; partial_month: boolean; feedback: 'useful' | null
  params: Record<string, string | number | null | { id: string; name: string | null; system_key: string | null }>
}
export type InsightList = { period: string; currency_code: string; hidden: number; items: Insight[] }
