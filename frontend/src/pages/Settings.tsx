// Workspace settings: accounts, categories, members, invitations, new workspace.
import { useState } from 'react'
import { api, del, patch, post, type Account, type Category, type Member, type Workspace } from '../api'
import { useApp, useFetch } from '../state'
import { ConfirmButton, Field, Form, Loadable, Modal, Panel, str } from '../ui'

const ACCT = ['cash', 'bank', 'ewallet', 'other'] as const

export default function Settings() {
  const { t, workspace, workspaces, reloadWorkspaces, selectWorkspace } = useApp()
  const [newWs, setNewWs] = useState(false)
  const invites = workspaces.filter((x) => x.status === 'invited')
  const isAdmin = workspace?.role === 'owner' || workspace?.role === 'admin'
  const newWsModal = (
      <Modal open={newWs} title={t('set.newWorkspace')} onClose={() => setNewWs(false)}>
        <Form onCancel={() => setNewWs(false)} onSubmit={async (f) => {
          const ws = await post<Workspace>('/workspaces', { name: str(f, 'name'), workspace_type: f.get('type') })
          await reloadWorkspaces()
          selectWorkspace(ws.id)
          setNewWs(false)
        }}>
          <Field label={t('set.wsName')}><input name="name" required maxLength={120} /></Field>
          <Field label={t('set.wsType')}>
            <select name="type" defaultValue="household">
              <option value="household">{t('ws.household')}</option>
              <option value="personal">{t('ws.personal')}</option>
            </select>
          </Field>
        </Form>
      </Modal>
  )
  if (!workspace)
    return (
      <div className="page">
        <button className="primary" onClick={() => setNewWs(true)}>+ {t('set.newWorkspace')}</button>
        {newWsModal}
        <DeleteAccount />
      </div>
    )

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="pixel-label" aria-hidden>{t('nav.settings.game')}</div>
          <h1>{workspace!.name}</h1>
          <span className="muted small">{t(`ws.${workspace!.workspace_type}`)} · {workspace!.currency_code} · {t(`role.${workspace!.role}`)}</span>
        </div>
        <button className="primary" onClick={() => setNewWs(true)}>+ {t('set.newWorkspace')}</button>
      </div>

      {invites.length > 0 && (
        <Panel title={t('set.invitations')}>
          {invites.map((x) => (
            <div className="row" key={x.id} style={{ justifyContent: 'space-between' }}>
              <span><b>{x.name}</b> · {t(`role.${x.role}`)}</span>
              <span className="row">
                <button className="primary" onClick={async () => { await post(`/workspaces/${x.id}/invitations/accept`); await reloadWorkspaces() }}>{t('set.accept')}</button>
                <button onClick={async () => { await post(`/workspaces/${x.id}/invitations/decline`); await reloadWorkspaces() }}>{t('set.decline')}</button>
              </span>
            </div>
          ))}
        </Panel>
      )}

      <div className="two-col">
        <Accounts />
        <Categories />
      </div>
      <Members isAdmin={isAdmin} />

      {workspace!.role === 'owner' && (
        <div className="row" style={{ justifyContent: 'flex-end' }}>
          <ConfirmButton className="danger" label={t('set.deleteWorkspace')}
            onConfirm={async () => { await del(`/workspaces/${workspace!.id}`); await reloadWorkspaces() }} />
        </div>
      )}

      {newWsModal}
      <DeleteAccount />
    </div>
  )
}

/** Account deletion asks for the password again (SECURITY.md section 8). */
function DeleteAccount() {
  const { t, setSession } = useApp()
  const [open, setOpen] = useState(false)
  return (
    <Panel title={t('acct.title')} sub={t('acct.sub')}>
      <div className="row" style={{ justifyContent: 'flex-end' }}>
        <button className="danger" onClick={() => setOpen(true)}>{t('acct.delete')}</button>
      </div>
      <Modal open={open} title={t('acct.delete')} onClose={() => setOpen(false)}>
        <Form danger submitLabel={t('acct.delete')} onCancel={() => setOpen(false)} onSubmit={async (f) => {
          await api('DELETE', '/users/me', { password: String(f.get('password')) })
          await setSession(null)
        }}>
          <p>{t('acct.warning')}</p>
          <Field label={t('acct.password')}>
            <input name="password" type="password" required maxLength={128} autoComplete="current-password" />
          </Field>
        </Form>
      </Modal>
    </Panel>
  )
}

function Accounts() {
  const { t, money, workspace, canWrite } = useApp()
  const w = `/workspaces/${workspace!.id}`
  const list = useFetch<Account[]>(`${w}/accounts`)
  const [edit, setEdit] = useState<Account | 'new' | null>(null)
  const a = edit === 'new' ? null : edit
  return (
    <Panel title={t('set.accounts')} action={canWrite && <button onClick={() => setEdit('new')}>+ {t('common.add')}</button>}>
      <Loadable loading={list.loading} error={list.error} onRetry={list.reload}>
        {list.data && (
          <table>
            <tbody>
              {list.data.map((x) => (
                <tr key={x.id} style={{ opacity: x.is_active ? 1 : 0.5 }}>
                  <td><b>{x.name}</b><div className="muted small">{t(`acct.${x.account_type}`)}</div></td>
                  <td className="amount num">{money(x.balance)}</td>
                  {canWrite && <td><button className="ghost" onClick={() => setEdit(x)}>{t('common.edit')}</button></td>}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Loadable>
      <Modal open={edit !== null} title={a ? a.name : t('set.accounts')} onClose={() => setEdit(null)}>
        <Form onCancel={() => setEdit(null)} onSubmit={async (f) => {
          const body = { name: str(f, 'name'), account_type: f.get('type'), opening_balance: str(f, 'opening') ?? '0' }
          await (a ? patch(`${w}/accounts/${a.id}`, { ...body, is_active: f.get('active') === 'on' }) : post(`${w}/accounts`, body))
          setEdit(null)
          list.reload()
        }}>
          <Field label={t('set.accountName')}><input name="name" required maxLength={120} defaultValue={a?.name} /></Field>
          <div className="grid2">
            <Field label={t('set.accountType')}>
              <select name="type" defaultValue={a?.account_type ?? 'cash'}>{ACCT.map((x) => <option key={x} value={x}>{t(`acct.${x}`)}</option>)}</select>
            </Field>
            <Field label={`${t('set.opening')} (${workspace!.currency_code})`}>
              <input name="opening" inputMode="decimal" pattern="^-?\d{1,16}(\.\d{1,2})?$" defaultValue={a?.opening_balance ?? '0'} />
            </Field>
          </div>
          {a && <label className="row"><input type="checkbox" name="active" defaultChecked={a.is_active} style={{ width: 20, minHeight: 20 }} /> {t('status.active')}</label>}
          {a && <ConfirmButton onConfirm={async () => { await del(`${w}/accounts/${a.id}`); setEdit(null); list.reload() }} />}
        </Form>
      </Modal>
    </Panel>
  )
}

function Categories() {
  const { t, workspace, canWrite, catName } = useApp()
  const w = `/workspaces/${workspace!.id}`
  const list = useFetch<Category[]>(`${w}/categories`)
  const [type, setType] = useState<'expense' | 'income'>('expense')
  const [error, setError] = useState<string | null>(null)
  return (
    <Panel title={t('set.categories')}>
      <div className="segmented" role="group" aria-label={t('tx.type')} style={{ marginBottom: 12 }}>
        {(['expense', 'income'] as const).map((x) => <button key={x} type="button" aria-pressed={type === x} onClick={() => setType(x)}>{t(`tx.${x}`)}</button>)}
      </div>
      <Loadable loading={list.loading} error={list.error} onRetry={list.reload}>
        <ul style={{ margin: 0, paddingLeft: 18, columns: 2 }}>
          {list.data?.filter((c) => c.transaction_type === type).map((c) => (
            <li key={c.id}>
              {catName(c)}
              {canWrite && !c.is_system && (
                <ConfirmButton onConfirm={async () => {
                  try { await del(`${w}/categories/${c.id}`); setError(null) } catch (e) { setError((e as Error).message) }
                  list.reload()
                }} label="×" />
              )}
            </li>
          ))}
        </ul>
      </Loadable>
      {error && <div className="field-error" role="alert">{error}</div>}
      {canWrite && (
        <Form key={type} submitLabel={t('common.add')} onSubmit={async (f) => {
          await post(`${w}/categories`, { name: str(f, 'name'), transaction_type: type })
          list.reload()
        }}>
          <Field label={t('set.categoryName')}><input name="name" required maxLength={120} /></Field>
        </Form>
      )}
    </Panel>
  )
}

function Members({ isAdmin }: { isAdmin: boolean }) {
  const { t, workspace } = useApp()
  const w = `/workspaces/${workspace!.id}`
  const list = useFetch<Member[]>(`${w}/members`)
  if (workspace!.workspace_type === 'personal') return <Panel title={t('set.members')}><p className="muted">{t('set.personalNoMembers')}</p></Panel>
  const roles = workspace!.role === 'owner' ? ['admin', 'member', 'viewer'] : ['member', 'viewer']
  return (
    <Panel title={t('set.members')}>
      <Loadable loading={list.loading} error={list.error} onRetry={list.reload}>
        <div className="table-wrap">
          <table className="stack">
            <tbody>
              {list.data?.map((m) => {
                const manageable = isAdmin && m.role !== 'owner' && (workspace!.role === 'owner' || m.role !== 'admin')
                return (
                  <tr key={m.id}>
                    <td><b>{m.display_name ?? m.email}</b><div className="muted small">{m.email}</div></td>
                    <td>
                      {manageable ? (
                        <select aria-label={t('set.role')} value={m.role} onChange={async (e) => { await patch(`${w}/members/${m.id}`, { role: e.target.value }); list.reload() }}>
                          {roles.map((r) => <option key={r} value={r}>{t(`role.${r}`)}</option>)}
                        </select>
                      ) : t(`role.${m.role}`)}
                    </td>
                    <td><span className={`badge ${m.status === 'active' ? 'safe' : 'approaching'}`}>{t(`status.${m.status}`)}</span></td>
                    <td className="row" style={{ gap: 0 }}>
                      {manageable && m.status !== 'invited' && (
                        <button className="ghost" onClick={async () => { await patch(`${w}/members/${m.id}`, { status: m.status === 'active' ? 'suspended' : 'active' }); list.reload() }}>
                          {m.status === 'active' ? t('set.suspend') : t('set.reactivate')}
                        </button>
                      )}
                      {manageable && <ConfirmButton label={t('set.remove')} onConfirm={async () => { await del(`${w}/members/${m.id}`); list.reload() }} />}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </Loadable>
      {isAdmin && (
        <>
          <h3 style={{ margin: '16px 0 8px' }}>{t('set.invite')}</h3>
          <Form submitLabel={t('set.invite')} onSubmit={async (f) => {
            await post(`${w}/invitations`, { email: str(f, 'email'), role: f.get('role') })
            list.reload()
          }}>
            <div className="grid2">
              <Field label={t('auth.email')}><input name="email" type="email" required /></Field>
              <Field label={t('set.role')}>
                <select name="role" defaultValue="member">{roles.map((r) => <option key={r} value={r}>{t(`role.${r}`)}</option>)}</select>
              </Field>
            </div>
          </Form>
        </>
      )}
    </Panel>
  )
}
