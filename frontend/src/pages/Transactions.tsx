import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, del, download, patch, post, type Account, type Category, type Page, type Transaction, type TxType } from '../api'
import { useApp, useFetch } from '../state'
import { ConfirmButton, Empty, Field, Form, Loadable, Modal, str } from '../ui'
import { monthRange, today } from './util'

const LIMIT = 25

export default function Transactions() {
  const { t, money, date, workspace, month, canWrite, catName } = useApp()
  const w = `/workspaces/${workspace!.id}`
  const range = monthRange(month)
  const [filters, setFilters] = useState({ q: '', type: '', from: range.from, to: range.to, page: 1 })
  const [editing, setEditing] = useState<Transaction | 'new' | null>(null)
  const [exporting, setExporting] = useState(false)
  const [exportErr, setExportErr] = useState<string | null>(null)
  async function exportCsv() {
    setExporting(true)
    setExportErr(null)
    try {
      await download(`${w}/exports`, { date_from: filters.from || null, date_to: filters.to || null }, 'pennywise-transactions.csv')
    } catch (e) {
      setExportErr(e instanceof ApiError ? e.message : t('common.error'))
    } finally {
      setExporting(false)
    }
  }
  const qs = new URLSearchParams({ limit: String(LIMIT), page: String(filters.page) })
  if (filters.q) qs.set('q', filters.q)
  if (filters.type) qs.set('transaction_type', filters.type)
  if (filters.from) qs.set('from', filters.from)
  if (filters.to) qs.set('to', filters.to)
  const list = useFetch<Page<Transaction>>(`${w}/transactions?${qs}`)
  const accounts = useFetch<Account[]>(`${w}/accounts`)
  const categories = useFetch<Category[]>(`${w}/categories`)
  const acc = (id: string | null) => accounts.data?.find((a) => a.id === id)?.name ?? '—'
  const set = (k: string, v: string) => setFilters({ ...filters, [k]: v, page: 1 })
  const pages = Math.max(1, Math.ceil((list.data?.total ?? 0) / LIMIT))

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="pixel-label" aria-hidden>{t('nav.transactions.game')}</div>
          <h1>{t('tx.title')}</h1>
        </div>
        <div className="row">
          <button onClick={exportCsv} disabled={exporting} title={t('tx.exportHint')}>⇩ {t('tx.export')}</button>
          {canWrite && <button className="primary" onClick={() => setEditing('new')} disabled={!accounts.data?.length}>+ {t('tx.add')}</button>}
        </div>
      </div>
      {exportErr && <div className="field-error" role="alert">{exportErr}</div>}
      {accounts.data && !accounts.data.length && <div className="notice"><Link to="/settings">{t('tx.needAccount')}</Link></div>}

      <div className="row" role="search">
        <label className="field grow"><span>{t('tx.search')}</span>
          <input type="search" value={filters.q} onChange={(e) => set('q', e.target.value)} maxLength={100} />
        </label>
        <Field label={t('tx.type')}>
          <select value={filters.type} onChange={(e) => set('type', e.target.value)}>
            <option value="">{t('common.all')}</option>
            {(['income', 'expense', 'transfer'] as const).map((x) => <option key={x} value={x}>{t(`tx.${x}`)}</option>)}
          </select>
        </Field>
        <Field label={t('tx.from')}><input type="date" value={filters.from} onChange={(e) => set('from', e.target.value)} /></Field>
        <Field label={t('tx.to')}><input type="date" value={filters.to} onChange={(e) => set('to', e.target.value)} /></Field>
      </div>

      <section className="panel">
        <Loadable loading={list.loading} error={list.error} onRetry={list.reload}>
          {list.data && (list.data.items.length === 0 ? <Empty art="scroll">{t('tx.empty')}</Empty> : (
            <div className="table-wrap">
              <table className="stack">
                <caption className="sr-only">{t('tx.title')}</caption>
                <thead>
                  <tr><th>{t('tx.date')}</th><th>{t('tx.description')}</th><th>{t('tx.category')}</th><th>{t('tx.account')}</th><th>{t('tx.type')}</th><th className="amount">{t('tx.amount')}</th>{canWrite && <th><span className="sr-only">{t('common.edit')}</span></th>}</tr>
                </thead>
                <tbody>
                  {list.data.items.map((x) => (
                    <tr key={x.id}>
                      <td>{date(x.transaction_date)}</td>
                      <td>{x.description || <span className="muted">—</span>}</td>
                      <td>{x.transaction_type === 'transfer' ? '—' : catName(categories.data?.find((c) => c.id === x.category_id))}</td>
                      <td>{acc(x.account_id)}{x.to_account_id && <> → {acc(x.to_account_id)}</>}</td>
                      <td><span className={`badge ${x.transaction_type}`}>{x.transaction_type === 'income' ? '↑' : x.transaction_type === 'expense' ? '↓' : '⇄'} {t(`tx.${x.transaction_type}`)}</span></td>
                      <td className={`amount num amt-${x.transaction_type}`}>{x.transaction_type === 'income' ? '+' : x.transaction_type === 'expense' ? '−' : ''}{money(x.amount, x.currency_code)}</td>
                      {canWrite && (
                        <td className="row" style={{ gap: 0, flexWrap: 'nowrap' }}>
                          <button className="ghost" onClick={() => setEditing(x)}>{t('common.edit')}</button>
                          <ConfirmButton onConfirm={async () => { await del(`${w}/transactions/${x.id}`); list.reload() }} />
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
          {list.data && list.data.total > 0 && (
            <div className="row" style={{ justifyContent: 'space-between', marginTop: 12 }}>
              <span className="muted small">{t('tx.count', { n: list.data.total })}</span>
              <div className="row">
                <button disabled={filters.page <= 1} onClick={() => setFilters({ ...filters, page: filters.page - 1 })}>{t('common.prev')}</button>
                <span className="small">{filters.page} / {pages}</span>
                <button disabled={filters.page >= pages} onClick={() => setFilters({ ...filters, page: filters.page + 1 })}>{t('common.next')}</button>
              </div>
            </div>
          )}
        </Loadable>
      </section>

      <Modal open={editing !== null} title={editing === 'new' ? t('tx.add') : t('tx.edit')} onClose={() => setEditing(null)}>
        {editing !== null && accounts.data && categories.data && (
          <TransactionForm tx={editing === 'new' ? null : editing} accounts={accounts.data} categories={categories.data}
            onDone={() => { setEditing(null); list.reload(); accounts.reload() }} onCancel={() => setEditing(null)} />
        )}
      </Modal>
    </div>
  )
}

function TransactionForm({ tx, accounts, categories, onDone, onCancel }: {
  tx: Transaction | null; accounts: Account[]; categories: Category[]; onDone: () => void; onCancel: () => void
}) {
  const { t, workspace, catName } = useApp()
  const [type, setType] = useState<TxType>(tx?.transaction_type ?? 'expense')
  const active = accounts.filter((a) => a.is_active || a.id === tx?.account_id || a.id === tx?.to_account_id)
  return (
    <Form onCancel={onCancel} onSubmit={async (f) => {
      const body = {
        transaction_type: type,
        amount: str(f, 'amount'),
        currency_code: workspace!.currency_code,
        transaction_date: str(f, 'date'),
        account_id: str(f, 'account'),
        to_account_id: type === 'transfer' ? str(f, 'to_account') : null,
        category_id: type === 'transfer' ? null : str(f, 'category'),
        description: str(f, 'description'),
        notes: str(f, 'notes'),
      }
      const path = `/workspaces/${workspace!.id}/transactions`
      await (tx ? patch(`${path}/${tx.id}`, body) : post(path, body))
      onDone()
    }}>
      <div className="segmented" role="group" aria-label={t('tx.type')}>
        {(['expense', 'income', 'transfer'] as const).map((x) => (
          <button type="button" key={x} aria-pressed={type === x} onClick={() => setType(x)}>{t(`tx.${x}`)}</button>
        ))}
      </div>
      <div className="grid2">
        <Field label={`${t('tx.amount')} (${workspace!.currency_code})`}>
          <input name="amount" required inputMode="decimal" pattern="^\d{1,16}(\.\d{1,2})?$" defaultValue={tx?.amount ?? ''} autoFocus />
        </Field>
        <Field label={t('tx.date')}><input name="date" type="date" required defaultValue={tx?.transaction_date ?? today()} /></Field>
        <Field label={type === 'transfer' ? t('tx.from') : t('tx.account')}>
          <select name="account" required defaultValue={tx?.account_id ?? active[0]?.id}>
            {active.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
          </select>
        </Field>
        {type === 'transfer' ? (
          <Field label={t('tx.toAccount')}>
            <select name="to_account" required defaultValue={tx?.to_account_id ?? active[1]?.id}>
              {active.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
          </Field>
        ) : (
          <Field label={t('tx.category')}>
            <select name="category" key={type} defaultValue={tx?.transaction_type === type ? tx.category_id ?? '' : ''}>
              <option value="">{t('cat.uncategorized')}</option>
              {categories.filter((c) => c.transaction_type === type).map((c) => <option key={c.id} value={c.id}>{catName(c)}</option>)}
            </select>
          </Field>
        )}
      </div>
      <Field label={t('tx.description')}><input name="description" maxLength={255} defaultValue={tx?.description ?? ''} /></Field>
      <Field label={t('tx.notes')}><textarea name="notes" maxLength={2000} rows={2} defaultValue={tx?.notes ?? ''} /></Field>
    </Form>
  )
}
