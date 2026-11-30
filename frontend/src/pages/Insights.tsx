// Advisor Notes: next-month expense forecast and unusual-expense review (ML, M4).
import { useState } from 'react'
import { ApiError, post, type AnomalyList, type Forecast } from '../api'
import { useApp, useFetch } from '../state'
import { Empty, Loadable, MetricCard, Panel } from '../ui'
import { InsightCards } from './InsightCards'

export default function Insights() {
  const { t } = useApp()
  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="pixel-label" aria-hidden>{t('nav.insights.game')}</div>
          <h1>{t('ins.title')}</h1>
          <span className="muted small">{t('ins.note')}</span>
        </div>
      </div>
      <Panel title={t('insight.title')} sub={t('insight.sub')}>
        <InsightCards />
      </Panel>
      <ForecastPanel />
      <AnomalyPanel />
    </div>
  )
}

/** Button that runs a POST, shows the server's error inline, then calls onDone. */
function RunButton({ path, label, onDone }: { path: string; label: string; onDone: () => void }) {
  const { t } = useApp()
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  return (
    <span className="row">
      <button className="primary" disabled={busy} onClick={async () => {
        setBusy(true)
        setErr(null)
        try {
          await post(path)
          onDone()
        } catch (e) {
          setErr(e instanceof ApiError ? e.message : t('common.error'))
        } finally {
          setBusy(false)
        }
      }}>{busy ? t('common.loading') : label}</button>
      {err && <span className="field-error" role="alert">{err}</span>}
    </span>
  )
}

function ForecastPanel() {
  const { t, money, date, workspace, canWrite, lang } = useApp()
  const w = `/workspaces/${workspace!.id}/ml`
  const f = useFetch<Forecast>(`${w}/forecast`)
  const d = f.data
  const month = (p: string) => new Intl.DateTimeFormat(lang === 'id' ? 'id-ID' : 'en-US', { month: 'long', year: 'numeric' }).format(new Date(`${p}-01T00:00:00`))
  const run = canWrite && <RunButton path={`${w}/forecast/run`} label={d?.status === 'NOT_RUN' ? t('ins.fc.run') : t('ins.fc.rerun')} onDone={f.reload} />

  return (
    <Panel title={t('ins.fc.title')} sub={d?.target_period ? month(d.target_period) : undefined} action={run}>
      <Loadable loading={f.loading} error={f.error} onRetry={f.reload}>
        {d && d.status === 'NOT_RUN' && <Empty art="scroll">{t('ins.fc.notRun')}</Empty>}
        {d && d.status === 'INSUFFICIENT_HISTORY' && (
          <div className="notice">{t('ins.fc.insufficient', { n: d.months_used, min: d.min_months })}</div>
        )}
        {d && d.status === 'OK' && (
          <div className="form">
            {d.stale && <div className="notice" role="status">{t('ins.fc.stale')}</div>}
            <div className="cards">
              {/* Dashed border + "estimate" label: a forecast must never look like an actual. */}
              <div style={{ border: '2px dashed currentColor', borderRadius: 4 }}>
                <MetricCard label={t('ins.fc.estimate')} value={`≈ ${money(d.value)}`}
                  hint={t('ins.fc.range', { level: d.interval.level_pct, low: money(d.interval.low), high: money(d.interval.high) })} />
              </div>
              <MetricCard label={t('ins.fc.lastActual')} value={money(d.last_actual)} hint={d.history_window ? month(d.history_window[1]) : undefined} />
            </div>
            <p>
              {t(d.backtest.beats_naive ? 'ins.fc.beats' : 'ins.fc.notBeats', {
                mae: money(d.backtest.model.mae), naive: money(d.backtest.naive_baseline.mae), n: d.backtest.model.n,
              })}
            </p>
            <ul className="small">
              {d.limitations.map((l) => <li key={l}>{t(`ins.lim.${l}`, { n: d.months_used })}</li>)}
            </ul>
            <span className="muted small">
              {t('ins.fc.provenance', {
                model: t(`ins.model.${d.model_name}`), version: d.model_version,
                at: date(d.generated_at, { dateStyle: 'medium', timeStyle: 'short' }),
                from: d.history_window ? month(d.history_window[0]) : '—', to: d.history_window ? month(d.history_window[1]) : '—',
              })}
            </span>
          </div>
        )}
      </Loadable>
    </Panel>
  )
}

function AnomalyPanel() {
  const { t, money, date, workspace, canWrite, catName } = useApp()
  const w = `/workspaces/${workspace!.id}/ml`
  const [status, setStatus] = useState<'open' | 'confirmed' | 'dismissed'>('open')
  const list = useFetch<AnomalyList>(`${w}/anomalies?status=${status}`)
  const review = async (id: string, s: string) => {
    await post(`${w}/anomalies/${id}/feedback`, { review_status: s })
    list.reload()
  }

  return (
    <Panel title={t('ins.an.title')} sub={t('ins.an.sub')}
      action={canWrite && <RunButton path={`${w}/anomalies/run`} label={t('ins.an.run')} onDone={list.reload} />}>
      <div className="row" role="group" aria-label={t('imp.status')} style={{ marginBottom: 12 }}>
        {(['open', 'confirmed', 'dismissed'] as const).map((s) => (
          <button key={s} className={s === status ? 'primary' : 'ghost'} aria-pressed={s === status} onClick={() => setStatus(s)}>{t(`ins.an.st.${s}`)}</button>
        ))}
      </div>
      <Loadable loading={list.loading} error={list.error} onRetry={list.reload}>
        {list.data && (list.data.items.length === 0 ? <Empty art="scroll">{t(`ins.an.empty.${status}`)}</Empty> : (
          <div className="form">
            {list.data.items.map((a) => (
              <article key={a.id} className="panel" aria-label={t('ins.an.card')}>
                <b>{t('ins.an.card')}</b>
                <p>{t('ins.an.observation', {
                  amount: money(a.amount), category: catName(a.category), date: date(a.transaction_date),
                  ratio: a.ratio, typical: money(a.typical_amount), n: a.reference_count,
                })}{a.description && <> · <i>{a.description}</i></>}</p>
                <p className="muted small">{t('ins.an.why')}</p>
                {canWrite && (
                  <div className="row">
                    {a.review_status !== 'confirmed' && <button onClick={() => review(a.id, 'confirmed')}>{t('ins.an.confirm')}</button>}
                    {a.review_status !== 'dismissed' && <button className="ghost" onClick={() => review(a.id, 'dismissed')}>{t('ins.an.dismiss')}</button>}
                    {a.review_status !== 'open' && <button className="ghost" onClick={() => review(a.id, 'open')}>{t('ins.an.reopen')}</button>}
                  </div>
                )}
              </article>
            ))}
          </div>
        ))}
        <p className="muted small" style={{ marginTop: 8 }}>{t('ins.an.method', { version: list.data?.model_version ?? '' })}</p>
      </Loadable>
    </Panel>
  )
}
