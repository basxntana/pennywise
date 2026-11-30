// Dashboard charts: plain SVG/HTML, no chart library.
import { useState } from 'react'
import type { CategoryShare, TrendPoint } from './api'
import { useApp } from './state'

type Tip = { x: number; y: number; rows: { label: string; value: string; color?: string }[]; title: string } | null

function Tooltip({ tip }: { tip: Tip }) {
  if (!tip) return null
  return (
    <div className="tooltip" style={{ left: tip.x + 14, top: tip.y + 14 }} role="status">
      <div className="muted small">{tip.title}</div>
      {tip.rows.map((r) => (
        <div key={r.label}>
          {r.color && <span className="key" style={{ background: r.color }} />}
          <b>{r.value}</b> <span className="muted small">{r.label}</span>
        </div>
      ))}
    </div>
  )
}

/** Grouped bars: income vs expense per month. Months without transactions show "no data", not 0. */
export function TrendChart({ points }: { points: TrendPoint[] }) {
  const { t, money, date } = useApp()
  const [tip, setTip] = useState<Tip>(null)
  const [table, setTable] = useState(false)
  const W = 640, H = 220, L = 8, B = 24, T = 8
  const max = Math.max(1, ...points.flatMap((p) => [Number(p.income ?? 0), Number(p.expense ?? 0)]))
  const step = (W - L) / Math.max(points.length, 1)
  const bw = Math.min(28, step / 3)
  const y = (v: number) => T + (H - T - B) * (1 - v / max)
  const month = (iso: string) => date(iso, { month: 'short', year: '2-digit' })
  const series = [
    { key: 'income' as const, label: t('dash.income'), color: 'var(--series-income)' },
    { key: 'expense' as const, label: t('dash.expenses'), color: 'var(--series-expense)' },
  ]
  const top = points.filter((p) => p.expense !== null).sort((a, b) => Number(b.expense) - Number(a.expense))[0]
  const tipFor = (p: TrendPoint, x: number, yy: number): Tip => ({
    x, y: yy, title: month(p.period_start),
    rows: p.transaction_count === 0
      ? [{ label: '', value: t('dash.noData') }]
      : series.map((s) => ({ label: s.label, value: money(p[s.key]), color: s.color })),
  })

  return (
    <figure style={{ margin: 0 }}>
      <div className="row" style={{ justifyContent: 'space-between', marginBottom: 8 }}>
        <div className="legend">
          {series.map((s) => <span key={s.key}><i style={{ background: s.color }} />{s.label}</span>)}
        </div>
        <button className="ghost" onClick={() => setTable(!table)} aria-expanded={table}>
          {table ? t('dash.hideTable') : t('dash.showTable')}
        </button>
      </div>
      <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('dash.trend')} onMouseLeave={() => setTip(null)}>
        {[0.25, 0.5, 0.75, 1].map((f) => <line key={f} className="grid" x1={L} x2={W} y1={y(max * f)} y2={y(max * f)} />)}
        <line x1={L} x2={W} y1={y(0)} y2={y(0)} stroke="var(--color-border)" strokeWidth={2} />
        {points.map((p, i) => {
          const cx = L + step * i + step / 2
          return (
            <g key={p.period_start}>
              {p.transaction_count === 0 ? (
                <text x={cx} y={y(0) - 6} textAnchor="middle">{t('dash.noData')}</text>
              ) : (
                series.map((s, j) => {
                  const v = Number(p[s.key] ?? 0)
                  const x = cx + (j === 0 ? -bw - 1 : 1) // 2px gap between the pair
                  const h = y(0) - y(v)
                  // 4px rounded data-end, square at the baseline
                  return h <= 0 ? null : (
                    <path key={s.key} fill={s.color}
                      d={`M${x},${y(0)} v${-Math.max(h - 4, 0)} q0,-4 4,-4 h${bw - 8} q4,0 4,4 v${Math.max(h - 4, 0)} z`} />
                  )
                })
              )}
              <text x={cx} y={H - 6} textAnchor="middle">{month(p.period_start)}</text>
              <rect className="hit" x={L + step * i} y={0} width={step} height={H - B} tabIndex={0}
                aria-label={`${month(p.period_start)}: ${tipFor(p, 0, 0)!.rows.map((r) => `${r.label} ${r.value}`).join(', ')}`}
                onMouseMove={(e) => setTip(tipFor(p, e.clientX, e.clientY))}
                onFocus={(e) => { const r = e.currentTarget.getBoundingClientRect(); setTip(tipFor(p, r.left + r.width / 2, r.top)) }}
                onBlur={() => setTip(null)} />
            </g>
          )
        })}
      </svg>
      <Tooltip tip={tip} />
      {top && <figcaption className="muted small">{t('dash.trendSummary', { month: month(top.period_start), amount: money(top.expense) })}</figcaption>}
      {table && (
        <div className="table-wrap">
          <table>
            <thead><tr><th>{t('top.month')}</th><th className="amount">{t('dash.income')}</th><th className="amount">{t('dash.expenses')}</th></tr></thead>
            <tbody>
              {points.map((p) => (
                <tr key={p.period_start}>
                  <td>{month(p.period_start)}</td>
                  <td className="amount">{p.transaction_count ? money(p.income) : t('dash.noData')}</td>
                  <td className="amount">{p.transaction_count ? money(p.expense) : t('dash.noData')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </figure>
  )
}

/** Horizontal bars, one series (expense), sorted by amount; every bar is labeled with its value. */
export function CategoryBars({ items }: { items: CategoryShare[] }) {
  const { money, catName } = useApp()
  const max = Math.max(1, ...items.map((i) => Number(i.amount)))
  return (
    <div role="list">
      {items.map((i) => (
        <div className="hbar" role="listitem" key={i.category_id ?? 'none'}>
          <span>{catName(i.category_id ? i : null)}</span>
          <div className="track"><div className="fill" style={{ width: `${(Number(i.amount) / max) * 100}%` }} /></div>
          <span className="num">{money(i.amount)} <span className="muted small">· {i.share_pct}%</span></span>
        </div>
      ))}
    </div>
  )
}
