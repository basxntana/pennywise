// Rule-based insight cards (UI_UX.md 9.8): title, observation with evidence and period,
// why it matters, an optional action, and feedback.
import { Link } from 'react-router-dom'
import { post, type Insight, type InsightList } from '../api'
import { useApp, useFetch } from '../state'
import { Empty, Loadable } from '../ui'

const MONEY = new Set(['current', 'previous', 'amount', 'used', 'over', 'projected', 'income', 'expense',
  'difference', 'required', 'avg_net', 'avg_3m', 'suggested'])
const ACTION: Record<string, string> = {
  budget_exceeded: '/budgets', budget_pace: '/budgets', suggest_budget: '/budgets', goal_gap: '/goals',
  category_change: '/transactions', negative_net: '/transactions',
}

export function InsightCards({ limit, compact }: { limit?: number; compact?: boolean }) {
  const { t, workspace, month } = useApp()
  const w = `/workspaces/${workspace!.id}/insights`
  const list = useFetch<InsightList>(`${w}?month=${month}`)
  const items = list.data?.items.slice(0, limit) ?? []
  const send = async (key: string, feedback: string | null) => {
    await post(`${w}/${encodeURIComponent(key)}/feedback`, { feedback })
    list.reload()
  }
  return (
    <Loadable loading={list.loading} error={list.error} onRetry={list.reload}>
      {list.data && (items.length === 0 ? <Empty art="scroll">{t('insight.empty')}</Empty> : (
        <div className="form">
          {items.map((i) => <Card key={i.key} i={i} compact={compact} onFeedback={(f) => send(i.key, f)} />)}
          {!compact && list.data.hidden > 0 && <span className="muted small">{t('insight.hidden', { n: list.data.hidden })}</span>}
        </div>
      ))}
    </Loadable>
  )
}

function Card({ i, compact, onFeedback }: { i: Insight; compact?: boolean; onFeedback: (f: string | null) => void }) {
  const { t, money, catName, date, canWrite } = useApp()
  const vars: Record<string, string> = {}
  for (const [k, v] of Object.entries(i.params)) {
    if (v && typeof v === 'object') vars[k] = catName(v)
    else if (MONEY.has(k)) vars[k] = money(v as string)
    else if (k === 'target_date' && v) vars[k] = date(String(v))
    else if (k === 'change_pct') vars[k] = String(Math.abs(Number(v))) // direction is in the wording
    else vars[k] = String(v ?? '')
  }
  const variant = i.rule === 'category_change' ? (Number(i.params.change_pct) > 0 ? '.up' : '.down') : ''
  const base = `insight.${i.rule}`
  return (
    <article className={`panel insight ${i.severity}`} aria-label={t(`${base}.title`, vars)}>
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <b>{t(`${base}.title`, vars)}</b>
        <span className={`badge ${i.severity === 'attention' ? 'approaching' : 'active'}`}>
          {t(`insight.kind.${i.kind}`)}
        </span>
      </div>
      <p>{t(`${base}.body${variant}`, vars)}</p>
      {!compact && <p className="muted small">{t(`${base}.why`, vars)}</p>}
      <span className="muted small">
        {t(i.partial_month ? 'insight.periodPartial' : 'insight.period', { period: i.period, days: vars.days ?? '' })}
      </span>
      <div className="row" style={{ marginTop: 8 }}>
        {ACTION[i.rule] && <Link to={ACTION[i.rule]}>{t(`${base}.action`)} →</Link>}
        {canWrite && !compact && (
          <span className="row" style={{ marginLeft: 'auto' }}>
            <button className={i.feedback === 'useful' ? 'primary' : 'ghost'} aria-pressed={i.feedback === 'useful'}
              onClick={() => onFeedback(i.feedback === 'useful' ? null : 'useful')}>{t('insight.useful')}</button>
            <button className="ghost" onClick={() => onFeedback('not_useful')}>{t('insight.notUseful')}</button>
            <button className="ghost" onClick={() => onFeedback('dismissed')}>{t('insight.dismiss')}</button>
          </span>
        )}
      </div>
    </article>
  )
}
