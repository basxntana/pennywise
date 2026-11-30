// Shared UI components (UI_UX.md section 10).
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { ApiError } from './api'
import { useApp } from './state'

export function Panel({ title, sub, action, children, className = '' }: {
  title?: ReactNode; sub?: ReactNode; action?: ReactNode; children: ReactNode; className?: string
}) {
  return (
    <section className={`panel ${className}`}>
      {(title || action) && (
        <header>
          <div>
            {title && <h2>{title}</h2>}
            {sub && <div className="muted small">{sub}</div>}
          </div>
          {action}
        </header>
      )}
      {children}
    </section>
  )
}

export function MetricCard({ label, game, value, tone, hint }: {
  label: string; game?: string; value: ReactNode; tone?: 'positive' | 'negative' | 'warning'; hint?: ReactNode
}) {
  return (
    <div className={`panel metric ${tone ?? ''}`}>
      {game && <div className="pixel-label" aria-hidden>{game}</div>}
      <div className="muted small">{label}</div>
      <div className="value">{value}</div>
      {hint && <div className="muted small">{hint}</div>}
    </div>
  )
}

/** RPG-style meter. pct may exceed 100 (over limit); the label always states the number. */
export function PixelProgressBar({ pct, label, tone }: { pct: number | null; label: string; tone?: string }) {
  const color = tone === 'exceeded' ? 'var(--color-danger)' : tone === 'approaching' ? 'var(--color-warning)' : 'var(--color-success)'
  const w = Math.max(0, Math.min(100, pct ?? 0))
  return (
    <div className="meter" role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(pct ?? 0)}>
      <span style={{ width: `${w}%`, color }} />
    </div>
  )
}

export function Loadable({ loading, error, onRetry, children }: {
  loading: boolean; error: Error | null; onRetry?: () => void; children: ReactNode
}) {
  const { t } = useApp()
  if (error)
    return (
      <div className="notice" role="alert">
        {error instanceof ApiError ? error.message : t('common.error')}{' '}
        {onRetry && <button className="ghost" onClick={onRetry}>{t('common.retry')}</button>}
      </div>
    )
  if (loading && !children) return <div className="muted">{t('common.loading')}</div>
  return <div style={{ opacity: loading ? 0.6 : 1 }}>{children}</div>
}

export function Empty({ art = 'chest', children }: { art?: 'chest' | 'scroll'; children: ReactNode }) {
  return (
    <div className="notice row" style={{ justifyContent: 'center', padding: 24 }}>
      <PixelArt kind={art} />
      <span>{children}</span>
    </div>
  )
}

/** Original 8-bit sprites drawn as SVG rects (no third-party assets). */
export function PixelArt({ kind, size = 40 }: { kind: 'chest' | 'scroll' | 'coin'; size?: number }) {
  const maps: Record<string, string[]> = {
    chest: ['..BBBBBBBB..', '.BYYYYYYYYB.', 'BYYYYYYYYYYB', 'BBBBBGGBBBBB', 'BYYYYGGYYYYB', 'BYYYYYYYYYYB', 'BYYYYYYYYYYB', 'BBBBBBBBBBBB'],
    scroll: ['.BBBBBBBBBB.', 'BWWWWWWWWWWB', '.BWGGGGGGWB.', '.BWWWWWWWWB.', '.BWGGGGWWWB.', '.BWWWWWWWWB.', 'BWWWWWWWWWWB', '.BBBBBBBBBB.'],
    coin: ['..BBBB..', '.BYYYYB.', 'BYWYYYYB', 'BYWYYGYB', 'BYYYYGYB', 'BYYYYYYB', '.BYYYYB.', '..BBBB..'],
  }
  const pal: Record<string, string> = { B: '#0a1220', Y: '#f2b84b', G: '#8a5a12', W: '#f4f1de' }
  const m = maps[kind]
  return (
    <svg width={size} height={(size * m.length) / m[0].length} viewBox={`0 0 ${m[0].length} ${m.length}`} shapeRendering="crispEdges" aria-hidden>
      {m.flatMap((row, y) => [...row].map((c, x) => (c === '.' ? null : <rect key={`${x}-${y}`} x={x} y={y} width={1} height={1} fill={pal[c]} />)))}
    </svg>
  )
}

export function Modal({ open, title, onClose, children }: { open: boolean; title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current
    if (!d) return
    if (open && !d.open) d.showModal()
    if (!open && d.open) d.close()
  }, [open])
  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby="dlg-title">
      <h2 id="dlg-title" style={{ marginBottom: 16 }}>{title}</h2>
      {open && children}
    </dialog>
  )
}

/** Form wrapper: submits, shows the server's localized error inline, keeps the user's input on failure. */
export function Form({ onSubmit, children, submitLabel, onCancel, danger }: {
  onSubmit: (f: FormData) => Promise<unknown>; children: ReactNode; submitLabel?: string; onCancel?: () => void; danger?: boolean
}) {
  const { t } = useApp()
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setBusy(true)
    setErr(null)
    try {
      await onSubmit(new FormData(e.currentTarget))
    } catch (x) {
      setErr(x instanceof ApiError ? x.message : t('common.error'))
    } finally {
      setBusy(false)
    }
  }
  return (
    <form className="form" onSubmit={submit} noValidate={false}>
      {children}
      {err && <div className="field-error" role="alert">{err}</div>}
      <div className="row" style={{ justifyContent: 'flex-end' }}>
        {onCancel && <button type="button" onClick={onCancel}>{t('common.cancel')}</button>}
        <button type="submit" className={danger ? 'danger' : 'primary'} disabled={busy}>
          {submitLabel ?? t('common.save')}
        </button>
      </div>
    </form>
  )
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="field">{label}{children}</label>
}

export function ConfirmButton({ onConfirm, label, className = 'ghost' }: { onConfirm: () => Promise<unknown>; label?: string; className?: string }) {
  const { t } = useApp()
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" className={className} onClick={() => setOpen(true)}>{label ?? t('common.delete')}</button>
      <Modal open={open} title={label ?? t('common.delete')} onClose={() => setOpen(false)}>
        <Form onSubmit={async () => { await onConfirm(); setOpen(false) }} onCancel={() => setOpen(false)} submitLabel={label ?? t('common.delete')} danger>
          <p>{t('common.confirmDelete')}</p>
        </Form>
      </Modal>
    </>
  )
}

export const str = (f: FormData, k: string) => {
  const v = String(f.get(k) ?? '').trim()
  return v === '' ? null : v
}
