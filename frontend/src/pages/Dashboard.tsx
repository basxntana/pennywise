import { Link } from 'react-router-dom'
import type { Behavior, BudgetUse, Category, CategoryShare, Goal, Summary, TrendPoint } from '../api'
import { CategoryBars, TrendChart } from '../charts'
import { useApp, useFetch } from '../state'
import { Empty, Loadable, MetricCard, Panel, PixelProgressBar } from '../ui'
import { InsightCards } from './InsightCards'
import { monthRange } from './util'

export default function Dashboard() {
  const { t, money, date, workspace, month } = useApp()
  const w = `/workspaces/${workspace!.id}`
  const { from, to } = monthRange(month)
  const trendFrom = monthRange(month, -5).from
  const summary = useFetch<Summary>(`${w}/analytics/summary?from=${from}&to=${to}`)
  const trend = useFetch<{ points: TrendPoint[] }>(`${w}/analytics/trends?from=${trendFrom}&to=${to}&group_by=month`)
  const cats = useFetch<{ items: CategoryShare[] }>(`${w}/analytics/categories?from=${from}&to=${to}`)
  const budgets = useFetch<{ items: BudgetUse[] }>(`${w}/analytics/budgets?month=${month}`)
  const goals = useFetch<Goal[]>(`${w}/goals`)
  const categories = useFetch<Category[]>(`${w}/categories`)
  const behavior = useFetch<Behavior>(`${w}/analytics/behavior?from=${from}&to=${to}`)
  const s = summary.data
  const net = Number(s?.net_cash_flow ?? 0)

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="pixel-label" aria-hidden>{t('nav.dashboard.game')}</div>
          <h1>{t('dash.title')}</h1>
          {s && <span className="muted small">{s.coverage.first_transaction_date
            ? t('dash.coverage', { from: date(s.coverage.first_transaction_date), to: date(s.coverage.last_transaction_date!) })
            : t('dash.noCoverage')}</span>}
        </div>
      </div>

      <Loadable loading={summary.loading} error={summary.error} onRetry={summary.reload}>
        {s && (
          <div className="cards">
            <MetricCard label={t('dash.income')} value={money(s.total_income)} tone="positive" />
            <MetricCard label={t('dash.expenses')} value={money(s.total_expense)} tone="negative"
              hint={s.expense_change_pct !== null ? t('dash.vsPrev', { pct: Number(s.expense_change_pct) > 0 ? `+${s.expense_change_pct}` : s.expense_change_pct }) : undefined} />
            <MetricCard label={t('dash.net')} value={money(s.net_cash_flow)} tone={net < 0 ? 'warning' : 'positive'} />
            <MetricCard label={t('dash.savingsRate')} value={s.savings_rate === null ? '—' : `${s.savings_rate}%`}
              hint={<span title={t('dash.savingsRateHelp')}>{s.savings_rate === null ? t('dash.notDefined') : t('dash.savingsRateHelp')}</span>} />
          </div>
        )}
        {s && s.transaction_count === 0 && <Empty art="scroll"><Link to="/transactions">{t('dash.empty')}</Link></Empty>}
      </Loadable>

      <Panel title={t('insight.title')} action={<Link to="/insights">{t('nav.insights')} →</Link>}>
        <InsightCards limit={2} compact />
      </Panel>

      <Panel title={t('dash.trend')} sub={`${trendFrom} – ${to} · ${workspace!.currency_code}`}>
        <Loadable loading={trend.loading} error={trend.error} onRetry={trend.reload}>
          {trend.data && <TrendChart points={trend.data.points} />}
        </Loadable>
      </Panel>

      <div className="two-col">
        <Panel title={t('dash.categories')} sub={`${from} – ${to}`}>
          <Loadable loading={cats.loading} error={cats.error} onRetry={cats.reload}>
            {cats.data && (cats.data.items.length ? <CategoryBars items={cats.data.items} /> : <p className="muted">—</p>)}
          </Loadable>
        </Panel>
        <Panel title={t('dash.budgetStatus')} sub={month} action={<Link to="/budgets">{t('nav.budgets')}</Link>}>
          <Loadable loading={budgets.loading} error={budgets.error} onRetry={budgets.reload}>
            {budgets.data && (budgets.data.items.length ? (
              <div className="form">
                {budgets.data.items.map((b) => (
                  <BudgetLine key={b.budget_id} b={b} name={b.category_id ? categories.data?.find((c) => c.id === b.category_id) : undefined} />
                ))}
              </div>
            ) : <Empty>{t('budget.empty')}</Empty>)}
          </Loadable>
        </Panel>
      </div>

      <Panel title={t('dash.behavior')} sub={`${from} – ${to} · ${workspace!.currency_code}`}>
        <Loadable loading={behavior.loading} error={behavior.error} onRetry={behavior.reload}>
          {behavior.data && <BehaviorView b={behavior.data} />}
        </Loadable>
      </Panel>

      <Panel title={t('dash.goals')} action={<Link to="/goals">{t('nav.goals')}</Link>}>
        <Loadable loading={goals.loading} error={goals.error} onRetry={goals.reload}>
          {goals.data && (goals.data.length ? (
            <div className="cards">
              {goals.data.filter((g) => g.status !== 'cancelled').map((g) => (
                <div key={g.id} className="form">
                  <div className="row" style={{ justifyContent: 'space-between' }}><b>{g.name}</b><span className="num">{g.progress_pct}%</span></div>
                  <PixelProgressBar pct={Number(g.progress_pct)} label={`${g.name} ${g.progress_pct}%`} tone={g.status === 'completed' ? 'safe' : undefined} />
                  <span className="muted small">{money(g.current_allocated_amount)} / {money(g.target_amount)}</span>
                </div>
              ))}
            </div>
          ) : <Empty>{t('goal.empty')}</Empty>)}
        </Loadable>
      </Panel>
    </div>
  )
}

export function BudgetLine({ b, name }: { b: BudgetUse; name?: Category }) {
  const { t, money, catName } = useApp()
  const label = b.category_id ? catName(name) : t('budget.overall')
  return (
    <div className="form" style={{ gap: 6 }}>
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <b>{label}</b>
        <span className={`badge ${b.status}`}>{b.status === 'exceeded' ? '▲' : b.status === 'approaching' ? '!' : '✓'} {t(`budget.${b.status}`)}</span>
      </div>
      <PixelProgressBar pct={b.utilization_pct === null ? 100 : Number(b.utilization_pct)} label={label} tone={b.status} />
      <span className="muted small">
        {b.utilization_pct === null ? t('budget.undefined') : `${b.utilization_pct}%`} · {t('budget.used')} {money(b.used)} / {money(b.amount)} · {t('budget.remaining')} {money(b.remaining)}
      </span>
    </div>
  )
}

function BehaviorView({ b }: { b: Behavior }) {
  const { t, money, lang, date } = useApp()
  const r = b.income_regularity
  const max = Math.max(1, ...b.weekdays.map((d) => Number(d.amount)))
  // 2024-01-01 is a Monday, so Jan <iso_weekday> 2024 has that weekday.
  const dayName = (d: number) => new Intl.DateTimeFormat(lang === 'id' ? 'id-ID' : 'en-US', { weekday: 'long' }).format(new Date(2024, 0, d))
  const top = b.expense_count ? b.weekdays.reduce((a, d) => (Number(d.amount) > Number(a.amount) ? d : a)) : null
  return (
    <div className="form">
      <div className="cards">
        <MetricCard label={t('beh.weekendShare')} value={b.weekend_expense_share === null ? '—' : `${b.weekend_expense_share}%`} />
        <MetricCard label={t('beh.avgTx')} value={money(b.average_expense)} hint={t('beh.txCount', { n: b.expense_count, days: b.active_days })} />
        <MetricCard label={t('beh.avgDaily')} value={money(b.average_daily_expense)} />
        <MetricCard label={t('beh.regularity')}
          value={r.coefficient_of_variation_pct === null ? '—' : `${r.coefficient_of_variation_pct}%`}
          hint={r.status === 'OK'
            ? t('beh.regularityHelp', { n: r.months_observed, from: date(r.window.from), to: date(r.window.to) })
            : t('beh.insufficient', { n: r.months_observed })} />
      </div>
      {top ? (
        <>
          <p className="small">{t('beh.summary', { day: dayName(top.iso_weekday), pct: top.share_pct ?? '0' })}</p>
          <div role="list" aria-label={t('beh.byWeekday')}>
            {b.weekdays.map((d) => (
              <div className="hbar" role="listitem" key={d.iso_weekday}>
                <span>{dayName(d.iso_weekday)}</span>
                <div className="track"><div className="fill" style={{ width: `${(Number(d.amount) / max) * 100}%` }} /></div>
                <span className="num">{money(d.amount)} <span className="muted small">· {d.transaction_count}×</span></span>
              </div>
            ))}
          </div>
        </>
      ) : <p className="muted">{t('beh.empty')}</p>}
      <p className="muted small">{t('beh.note')}</p>
    </div>
  )
}
