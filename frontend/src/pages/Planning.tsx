// Budgets and savings goals.
import { useState } from 'react'
import { del, patch, post, type BudgetUse, type Category, type Contribution, type Goal } from '../api'
import { useApp, useFetch } from '../state'
import { ConfirmButton, Empty, Field, Form, Loadable, Modal, Panel, PixelProgressBar, str } from '../ui'
import { BudgetLine } from './Dashboard'
import { today } from './util'

const MONEY = '^\\d{1,16}(\\.\\d{1,2})?$'

export function Budgets() {
  const { t, workspace, month, canWrite, catName } = useApp()
  const w = `/workspaces/${workspace!.id}`
  const use = useFetch<{ items: BudgetUse[] }>(`${w}/analytics/budgets?month=${month}`)
  const categories = useFetch<Category[]>(`${w}/categories`)
  const [adding, setAdding] = useState(false)
  const [editing, setEditing] = useState<BudgetUse | null>(null)
  const expenseCats = categories.data?.filter((c) => c.transaction_type === 'expense') ?? []

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="pixel-label" aria-hidden>{t('nav.budgets.game')}</div>
          <h1>{t('budget.title')}</h1>
          <span className="muted small">{month}</span>
        </div>
        {canWrite && <button className="primary" onClick={() => setAdding(true)}>+ {t('budget.add')}</button>}
      </div>
      <Loadable loading={use.loading} error={use.error} onRetry={use.reload}>
        {use.data && (use.data.items.length === 0 ? <Empty>{t('budget.empty')}</Empty> : (
          <div className="two-col">
            {use.data.items.map((b) => (
              <section className="panel" key={b.budget_id}>
                <BudgetLine b={b} name={categories.data?.find((c) => c.id === b.category_id)} />
                {canWrite && (
                  <div className="row" style={{ justifyContent: 'flex-end', marginTop: 8 }}>
                    <button className="ghost" onClick={() => setEditing(b)}>{t('common.edit')}</button>
                    <ConfirmButton onConfirm={async () => { await del(`${w}/budgets/${b.budget_id}`); use.reload() }} />
                  </div>
                )}
              </section>
            ))}
          </div>
        ))}
      </Loadable>

      <Modal open={adding} title={t('budget.add')} onClose={() => setAdding(false)}>
        <Form onCancel={() => setAdding(false)} onSubmit={async (f) => {
          await post(`${w}/budgets`, {
            month, category_id: str(f, 'category'), amount: str(f, 'amount'),
            alert_threshold_pct: Number(f.get('threshold')),
          })
          setAdding(false)
          use.reload()
        }}>
          <Field label={t('tx.category')}>
            <select name="category">
              <option value="">{t('budget.overall')}</option>
              {expenseCats.map((c) => <option key={c.id} value={c.id}>{catName(c)}</option>)}
            </select>
          </Field>
          <div className="grid2">
            <Field label={`${t('budget.limit')} (${workspace!.currency_code})`}><input name="amount" required inputMode="decimal" pattern={MONEY} /></Field>
            <Field label={t('budget.threshold')}><input name="threshold" type="number" min={1} max={200} defaultValue={80} required /></Field>
          </div>
        </Form>
      </Modal>
      <Modal open={editing !== null} title={t('common.edit')} onClose={() => setEditing(null)}>
        {editing && (
          <Form onCancel={() => setEditing(null)} onSubmit={async (f) => {
            await patch(`${w}/budgets/${editing.budget_id}`, { amount: str(f, 'amount'), alert_threshold_pct: Number(f.get('threshold')) })
            setEditing(null)
            use.reload()
          }}>
            <div className="grid2">
              <Field label={t('budget.limit')}><input name="amount" required inputMode="decimal" pattern={MONEY} defaultValue={editing.amount} /></Field>
              <Field label={t('budget.threshold')}><input name="threshold" type="number" min={1} max={200} required defaultValue={editing.alert_threshold_pct} /></Field>
            </div>
          </Form>
        )}
      </Modal>
    </div>
  )
}

export function Goals() {
  const { t, money, date, workspace, canWrite } = useApp()
  const w = `/workspaces/${workspace!.id}`
  const goals = useFetch<Goal[]>(`${w}/goals`)
  const [adding, setAdding] = useState(false)
  const [contrib, setContrib] = useState<Goal | null>(null)
  const [history, setHistory] = useState<Goal | null>(null)
  const hist = useFetch<Contribution[]>(history ? `${w}/goals/${history.id}/contributions` : null)

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="pixel-label" aria-hidden>{t('nav.goals.game')}</div>
          <h1>{t('goal.title')}</h1>
          <span className="muted small">{t('goal.note')}</span>
        </div>
        {canWrite && <button className="primary" onClick={() => setAdding(true)}>+ {t('goal.add')}</button>}
      </div>
      <Loadable loading={goals.loading} error={goals.error} onRetry={goals.reload}>
        {goals.data && (goals.data.length === 0 ? <Empty>{t('goal.empty')}</Empty> : (
          <div className="two-col">
            {goals.data.map((g) => (
              <Panel key={g.id} title={g.name} sub={g.target_date ? date(g.target_date) : undefined}
                action={<span className={`badge ${g.status}`}>{t(`goal.status.${g.status}`)}</span>}>
                <div className="form">
                  <PixelProgressBar pct={Number(g.progress_pct)} label={`${g.name}: ${g.progress_pct}%`} tone={g.status === 'completed' ? 'safe' : undefined} />
                  <div className="row" style={{ justifyContent: 'space-between' }}>
                    <span><span className="num">{money(g.current_allocated_amount)}</span> <span className="muted small">/ {money(g.target_amount)}</span></span>
                    <span className="num">{g.progress_pct}%</span>
                  </div>
                  {g.required_monthly_contribution && <span className="small">{t('goal.required', { amount: money(g.required_monthly_contribution) })}</span>}
                  <div className="row">
                    {canWrite && g.status === 'active' && <button className="primary" onClick={() => setContrib(g)}>{t('goal.contribute')}</button>}
                    <button className="ghost" onClick={() => setHistory(g)}>{t('goal.history')}</button>
                    {canWrite && (g.status === 'active' || g.status === 'paused') && (
                      <button className="ghost" onClick={async () => { await patch(`${w}/goals/${g.id}`, { status: g.status === 'active' ? 'paused' : 'active' }); goals.reload() }}>
                        {g.status === 'active' ? t('goal.pause') : t('goal.resume')}
                      </button>
                    )}
                    {canWrite && <ConfirmButton onConfirm={async () => { await del(`${w}/goals/${g.id}`); goals.reload() }} />}
                  </div>
                </div>
              </Panel>
            ))}
          </div>
        ))}
      </Loadable>

      <Modal open={adding} title={t('goal.add')} onClose={() => setAdding(false)}>
        <Form onCancel={() => setAdding(false)} onSubmit={async (f) => {
          await post(`${w}/goals`, { name: str(f, 'name'), target_amount: str(f, 'target'), target_date: str(f, 'date') })
          setAdding(false)
          goals.reload()
        }}>
          <Field label={t('goal.name')}><input name="name" required maxLength={120} /></Field>
          <div className="grid2">
            <Field label={`${t('goal.target')} (${workspace!.currency_code})`}><input name="target" required inputMode="decimal" pattern={MONEY} /></Field>
            <Field label={t('goal.targetDate')}><input name="date" type="date" /></Field>
          </div>
        </Form>
      </Modal>
      <Modal open={contrib !== null} title={`${t('goal.contribute')} · ${contrib?.name ?? ''}`} onClose={() => setContrib(null)}>
        {contrib && (
          <Form onCancel={() => setContrib(null)} onSubmit={async (f) => {
            await post(`${w}/goals/${contrib.id}/contributions`, { amount: str(f, 'amount'), contribution_date: str(f, 'date'), note: str(f, 'note') })
            setContrib(null)
            goals.reload()
          }}>
            <div className="grid2">
              <Field label={`${t('tx.amount')} (${workspace!.currency_code})`}><input name="amount" required inputMode="decimal" pattern={MONEY} autoFocus /></Field>
              <Field label={t('tx.date')}><input name="date" type="date" required defaultValue={today()} /></Field>
            </div>
            <Field label={t('tx.notes')}><input name="note" maxLength={255} /></Field>
          </Form>
        )}
      </Modal>
      <Modal open={history !== null} title={`${t('goal.history')} · ${history?.name ?? ''}`} onClose={() => setHistory(null)}>
        <Loadable loading={hist.loading} error={hist.error}>
          {hist.data && (hist.data.length === 0 ? <p className="muted">—</p> : (
            <table>
              <tbody>
                {hist.data.map((c) => (
                  <tr key={c.id}><td>{date(c.contribution_date)}</td><td>{c.note}</td><td className="amount num">{money(c.amount)}</td></tr>
                ))}
              </tbody>
            </table>
          ))}
        </Loadable>
        <div className="row" style={{ justifyContent: 'flex-end', marginTop: 16 }}><button onClick={() => setHistory(null)}>OK</button></div>
      </Modal>
    </div>
  )
}
