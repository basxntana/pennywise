// CSV/XLSX import wizard: upload -> map columns -> preview -> explicit commit.
import { useRef, useState } from 'react'
import { ApiError, del, post, type Account, type Category, type ImportJob, type ImportRow, type Page } from '../api'
import { useApp, useFetch } from '../state'
import { Empty, Field, Form, Loadable, MetricCard, Modal, Panel, str } from '../ui'

const OPEN = ['uploaded', 'mapped', 'previewed']

export default function Import() {
  const { t, workspace, canWrite, date } = useApp()
  const w = `/workspaces/${workspace!.id}/imports`
  const [job, setJob] = useState<ImportJob | null>(null)
  const [remap, setRemap] = useState(false)
  const history = useFetch<ImportJob[]>(w)
  const done = (j: ImportJob | null) => { setJob(j); setRemap(false); history.reload() }

  const step = !job ? 'upload' : job.status === 'previewed' && !remap ? 'preview' : OPEN.includes(job.status) ? 'map' : 'done'

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="pixel-label" aria-hidden>{t('nav.import.game')}</div>
          <h1>{t('imp.title')}</h1>
          <span className="muted small">{t('imp.note')}</span>
        </div>
      </div>
      {!canWrite ? <div className="notice">{t('common.readOnly')}</div> : (
        <>
          <ol className="row small muted" aria-label={t('imp.steps')}>
            {['upload', 'map', 'preview', 'done'].map((s, i) => (
              <li key={s} aria-current={s === step ? 'step' : undefined} style={{ fontWeight: s === step ? 700 : 400 }}>{i + 1}. {t(`imp.step.${s}`)}</li>
            ))}
          </ol>
          {step === 'upload' && <Upload w={w} onDone={done} />}
          {step === 'map' && <Mapping w={w} job={job!} onDone={done} onCancel={() => cancel()} />}
          {step === 'preview' && <Preview w={w} job={job!} onDone={done} onRemap={() => setRemap(true)} onCancel={() => cancel()} />}
          {step === 'done' && (
            <Panel title={t('imp.committed', { n: job!.committed_rows })}>
              <button className="primary" onClick={() => done(null)}>{t('imp.another')}</button>
            </Panel>
          )}
        </>
      )}
      <Panel title={t('imp.history')}>
        <Loadable loading={history.loading} error={history.error} onRetry={history.reload}>
          {history.data && (history.data.length === 0 ? <Empty art="scroll">{t('imp.historyEmpty')}</Empty> : (
            <div className="table-wrap">
              <table className="stack">
                <thead><tr><th>{t('tx.date')}</th><th>{t('imp.file')}</th><th>{t('imp.status')}</th><th className="amount">{t('imp.imported')}</th><th /></tr></thead>
                <tbody>
                  {history.data.map((h) => (
                    <tr key={h.id}>
                      <td>{date(h.created_at)}</td>
                      <td>{h.filename}</td>
                      <td><span className="badge">{t(`imp.st.${h.status}`)}</span></td>
                      <td className="amount num">{h.status === 'committed' ? h.committed_rows : '—'}</td>
                      <td>{canWrite && OPEN.includes(h.status) && h.id !== job?.id && (
                        <button className="ghost" onClick={() => { setJob(h); setRemap(false) }}>{t('imp.resume')}</button>
                      )}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </Loadable>
      </Panel>
    </div>
  )

  async function cancel() {
    if (job) await del(`${w}/${job.id}`).catch(() => {})
    done(null)
  }
}

function Upload({ w, onDone }: { w: string; onDone: (j: ImportJob) => void }) {
  const { t } = useApp()
  return (
    <Panel title={t('imp.step.upload')} sub={t('imp.limits')}>
      <Form submitLabel={t('imp.upload')} onSubmit={async (f) => onDone(await post<ImportJob>(w, f))}>
        <Field label={t('imp.file')}>
          <input type="file" name="file" required accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" />
        </Field>
      </Form>
    </Panel>
  )
}

function Mapping({ w, job, onDone, onCancel }: { w: string; job: ImportJob; onDone: (j: ImportJob) => void; onCancel: () => void }) {
  const { t, workspace, lang } = useApp()
  const m = (job.mapping ?? {}) as Record<string, string | number | boolean | null>
  const [sheet, setSheet] = useState(String(m.sheet ?? job.sheets?.[0] ?? ''))
  const [headerRow, setHeaderRow] = useState(Number(m.header_row ?? 1))
  const [split, setSplit] = useState(Boolean(m.debit_column || m.credit_column))
  const qs = new URLSearchParams({ header_row: String(headerRow), ...(job.file_type === 'xlsx' ? { sheet } : {}) })
  const info = useFetch<ImportJob>(`${w}/${job.id}?${qs}`)
  const accounts = useFetch<Account[]>(`/workspaces/${workspace!.id}/accounts`)
  const cols = info.data?.columns ?? []
  const pick = (name: string, label: string, required = false) => (
    <Field label={label}>
      <select name={name} required={required} defaultValue={String(m[name] ?? guess(cols, name) ?? '')}>
        {!required && <option value="">{t('imp.notMapped')}</option>}
        {cols.map((c) => <option key={c} value={c}>{c}</option>)}
      </select>
    </Field>
  )

  return (
    <Panel title={`${t('imp.step.map')} · ${job.filename}`}>
      {job.previously_imported && <div className="notice" role="status" style={{ marginBottom: 12 }}>{t('imp.seenBefore')}</div>}
      <div className="grid2">
        {job.file_type === 'xlsx' && (
          <Field label={t('imp.sheet')}>
            <select value={sheet} onChange={(e) => setSheet(e.target.value)}>
              {job.sheets?.map((s) => <option key={s}>{s}</option>)}
            </select>
          </Field>
        )}
        <Field label={t('imp.headerRow')}>
          <input type="number" min={1} max={50} value={headerRow} onChange={(e) => e.target.value && setHeaderRow(Number(e.target.value))} />
        </Field>
      </div>
      <Loadable loading={info.loading} error={info.error} onRetry={info.reload}>
        {/* wait for accounts too: the default-account select reads them only on mount */}
        {info.data && accounts.data && (
          <>
            <div className="table-wrap" style={{ margin: '12px 0' }}>
              <table>
                <caption className="small muted" style={{ textAlign: 'left' }}>{t('imp.sample')}</caption>
                <thead><tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
                <tbody>{info.data.sample_rows?.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j}>{v ?? ''}</td>)}</tr>)}</tbody>
              </table>
            </div>
            {/* key: reset the column defaults when the header row or sheet changes */}
            <Form key={`${sheet}|${headerRow}`} submitLabel={t('imp.toPreview')} onCancel={onCancel} onSubmit={async (f) => {
              const body = {
                sheet: job.file_type === 'xlsx' ? sheet : null, header_row: headerRow,
                date_column: str(f, 'date_column'),
                amount_column: split ? null : str(f, 'amount_column'),
                debit_column: split ? str(f, 'debit_column') : null,
                credit_column: split ? str(f, 'credit_column') : null,
                type_column: split ? null : str(f, 'type_column'),
                description_column: str(f, 'description_column'), category_column: str(f, 'category_column'),
                account_column: str(f, 'account_column'), notes_column: str(f, 'notes_column'),
                default_account_id: str(f, 'default_account_id'),
                date_format: str(f, 'date_format'), decimal_separator: str(f, 'decimal_separator'),
                amount_sign: str(f, 'amount_sign') ?? 'signed',
                match_description_for_duplicates: f.get('match_desc') === 'on',
              }
              await post(`${w}/${job.id}/mapping`, body)
              onDone(await post<ImportJob>(`${w}/${job.id}/preview`))
            }}>
              <fieldset className="row">
                <legend className="small">{t('imp.amountMode')}</legend>
                <label><input type="radio" checked={!split} onChange={() => setSplit(false)} /> {t('imp.oneAmount')}</label>
                <label><input type="radio" checked={split} onChange={() => setSplit(true)} /> {t('imp.debitCredit')}</label>
              </fieldset>
              <div className="grid2">
                {pick('date_column', t('tx.date'), true)}
                {split ? <>{pick('debit_column', t('imp.debit'))}{pick('credit_column', t('imp.credit'))}</>
                  : <>{pick('amount_column', t('tx.amount'), true)}{pick('type_column', t('tx.type'))}</>}
                {pick('description_column', t('tx.description'))}
                {pick('category_column', t('tx.category'))}
                {pick('account_column', t('tx.account'))}
                {pick('notes_column', t('tx.notes'))}
                <Field label={t('imp.defaultAccount')}>
                  <select name="default_account_id" defaultValue={String(m.default_account_id ?? accounts.data?.[0]?.id ?? '')}>
                    <option value="">{t('common.none')}</option>
                    {accounts.data?.filter((a) => a.is_active).map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
                  </select>
                </Field>
                <Field label={t('imp.dateFormat')}>
                  <select name="date_format" defaultValue={String(m.date_format ?? 'auto')}>
                    {['auto', 'DMY', 'MDY', 'YMD'].map((d) => <option key={d} value={d}>{t(`imp.df.${d}`)}</option>)}
                  </select>
                </Field>
                <Field label={t('imp.decimal')}>
                  <select name="decimal_separator" defaultValue={String(m.decimal_separator ?? (lang === 'id' ? ',' : '.'))}>
                    <option value=",">{t('imp.dec.comma')}</option>
                    <option value=".">{t('imp.dec.dot')}</option>
                  </select>
                </Field>
                {!split && (
                  <Field label={t('imp.sign')}>
                    <select name="amount_sign" defaultValue={String(m.amount_sign ?? 'signed')}>
                      {['signed', 'expense', 'income'].map((s) => <option key={s} value={s}>{t(`imp.sign.${s}`)}</option>)}
                    </select>
                  </Field>
                )}
              </div>
              <label className="row small"><input type="checkbox" name="match_desc" defaultChecked={m.match_description_for_duplicates !== false} /> {t('imp.matchDesc')}</label>
            </Form>
          </>
        )}
      </Loadable>
    </Panel>
  )
}

function Preview({ w, job, onDone, onRemap, onCancel }: {
  w: string; job: ImportJob; onDone: (j: ImportJob) => void; onRemap: () => void; onCancel: () => void
}) {
  const { t, money, date, catName, workspace } = useApp()
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [include, setInclude] = useState<Set<number>>(new Set())
  const [confirming, setConfirming] = useState(false)
  const key = useRef(crypto.randomUUID()) // same key on retry, so a repeated commit can't double-insert
  const rows = useFetch<Page<ImportRow>>(`${w}/${job.id}/rows?limit=100&page=${page}${status ? `&status=${status}` : ''}`)
  const categories = useFetch<Category[]>(`/workspaces/${workspace!.id}/categories`)
  const pages = Math.max(1, Math.ceil((rows.data?.total ?? 0) / 100))
  const n = job.ready_rows + include.size
  const toggle = (r: number) => setInclude((s) => { const x = new Set(s); if (!x.delete(r)) x.add(r); return x })

  return (
    <Panel title={`${t('imp.step.preview')} · ${job.filename}`}>
      <div className="cards">
        <MetricCard label={t('imp.total')} value={job.total_rows} />
        <MetricCard label={t('imp.ready')} value={job.ready_rows} tone="positive" />
        <MetricCard label={t('imp.invalid')} value={job.invalid_rows} tone={job.invalid_rows ? 'negative' : undefined} hint={job.invalid_rows ? t('imp.invalidHint') : undefined} />
        <MetricCard label={t('imp.duplicate')} value={job.duplicate_rows} tone={job.duplicate_rows ? 'warning' : undefined} hint={job.duplicate_rows ? t('imp.dupHint') : undefined} />
      </div>
      <div className="row" role="group" aria-label={t('imp.status')} style={{ margin: '12px 0' }}>
        {['', 'ready', 'invalid', 'duplicate'].map((s) => (
          <button key={s} className={s === status ? 'primary' : 'ghost'} aria-pressed={s === status} onClick={() => { setStatus(s); setPage(1) }}>
            {s ? t(`imp.${s}`) : t('common.all')}
          </button>
        ))}
      </div>
      <Loadable loading={rows.loading} error={rows.error} onRetry={rows.reload}>
        {rows.data && (rows.data.items.length === 0 ? <Empty art="scroll">{t('imp.noRows')}</Empty> : (
          <div className="table-wrap">
            <table className="stack">
              <thead><tr><th>#</th><th>{t('imp.status')}</th><th>{t('tx.date')}</th><th>{t('tx.description')}</th><th>{t('tx.category')}</th><th className="amount">{t('tx.amount')}</th><th>{t('imp.issues')}</th></tr></thead>
              <tbody>
                {rows.data.items.map((r) => {
                  const p = r.payload
                  return (
                    <tr key={r.row_number}>
                      <td className="num">{r.row_number}</td>
                      <td>
                        {r.status === 'duplicate' ? (
                          <label className="row" style={{ flexWrap: 'nowrap' }}>
                            <input type="checkbox" checked={include.has(r.row_number)} onChange={() => toggle(r.row_number)} />
                            <span className="badge approaching">{t('imp.includeDup')}</span>
                          </label>
                        ) : <span className={`badge ${r.status === 'ready' ? 'safe' : 'exceeded'}`}>{t(`imp.${r.status}`)}</span>}
                      </td>
                      <td>{p.transaction_date ? date(p.transaction_date) : '—'}</td>
                      <td>{p.description || <span className="muted">—</span>}</td>
                      <td>{p.transaction_type ? catName(categories.data?.find((c) => c.id === p.category_id)) : '—'}</td>
                      <td className={`amount num amt-${p.transaction_type}`}>{p.amount ? `${p.transaction_type === 'income' ? '+' : '−'}${money(p.amount)}` : '—'}</td>
                      <td className="small">
                        {r.errors.map((e) => <div key={e} className="field-error">{t(`imp.err.${e}`)}</div>)}
                        {r.warnings.map((e) => <div key={e} className="muted">{t(`imp.err.${e}`)}</div>)}
                        {r.duplicate_of && <div className="muted">{t(r.duplicate_of.startsWith('row:') ? 'imp.dupOfRow' : 'imp.dupOfTx', { row: r.duplicate_of.slice(4) })}</div>}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        ))}
        {pages > 1 && (
          <div className="row" style={{ justifyContent: 'flex-end', marginTop: 12 }}>
            <button disabled={page <= 1} onClick={() => setPage(page - 1)}>{t('common.prev')}</button>
            <span className="small">{page} / {pages}</span>
            <button disabled={page >= pages} onClick={() => setPage(page + 1)}>{t('common.next')}</button>
          </div>
        )}
      </Loadable>
      <div className="row" style={{ justifyContent: 'flex-end', marginTop: 16 }}>
        <button onClick={onCancel}>{t('imp.cancel')}</button>
        <button onClick={onRemap}>{t('imp.remap')}</button>
        <button className="primary" disabled={n === 0} onClick={() => setConfirming(true)}>{t('imp.commit', { n })}</button>
      </div>
      <Modal open={confirming} title={t('imp.confirmTitle')} onClose={() => setConfirming(false)}>
        <Form submitLabel={t('imp.commit', { n })} onCancel={() => setConfirming(false)} onSubmit={async () => {
          try {
            onDone(await post<ImportJob>(`${w}/${job.id}/commit`, { confirm: true, include_duplicate_rows: [...include] }, { 'Idempotency-Key': key.current }))
          } catch (e) {
            if (e instanceof ApiError && e.code === 'STALE_PREVIEW') key.current = crypto.randomUUID()
            throw e
          }
        }}>
          <p>{t('imp.confirmBody', { n, skip: job.invalid_rows + job.duplicate_rows - include.size })}</p>
        </Form>
      </Modal>
    </Panel>
  )
}

/** Pre-select a column whose header looks like the field (e.g. "Tanggal" -> date). */
function guess(cols: string[], field: string): string | undefined {
  const words: Record<string, string[]> = {
    date_column: ['date', 'tanggal', 'tgl'],
    amount_column: ['amount', 'jumlah', 'nominal', 'nilai'],
    debit_column: ['debit', 'debet', 'keluar'],
    credit_column: ['credit', 'kredit', 'masuk'],
    type_column: ['type', 'jenis', 'tipe'],
    description_column: ['description', 'deskripsi', 'keterangan', 'uraian'],
    category_column: ['category', 'kategori'],
    account_column: ['account', 'akun', 'rekening'],
    notes_column: ['notes', 'note', 'catatan'],
  }
  return cols.find((c) => words[field]?.some((k) => c.toLowerCase().includes(k)))
}
