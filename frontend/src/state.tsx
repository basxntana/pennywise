// App-wide state: language, signed-in user, workspaces, selected workspace and month.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { get, patch, post, refresh, setAccessToken, setApiLang, setOnUnauthenticated, type User, type Workspace } from './api'
import en from './i18n/en.json'
import id from './i18n/id.json'
import { today } from './pages/util'

export type Lang = 'id' | 'en'
const dicts: Record<Lang, Record<string, string>> = { id, en }

type Ctx = {
  lang: Lang
  setLang: (l: Lang) => void
  t: (key: string, vars?: Record<string, string | number>) => string
  money: (v: string | number | null | undefined, currency?: string) => string
  date: (iso: string, opts?: Intl.DateTimeFormatOptions) => string
  user: User | null
  setSession: (t: { access_token: string } | null) => Promise<void>
  workspaces: Workspace[]
  workspace: Workspace | null
  selectWorkspace: (id: string) => void
  reloadWorkspaces: () => Promise<void>
  month: string // YYYY-MM
  setMonth: (m: string) => void
  canWrite: boolean
  catName: (c: { name: string | null; system_key: string | null } | null | undefined) => string
}

const AppCtx = createContext<Ctx>(null!)
export const useApp = () => useContext(AppCtx)

const thisMonth = () => today().slice(0, 7)

export function AppProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>((localStorage.getItem('pw.lang') as Lang) || 'id')
  const [user, setUser] = useState<User | null>(null)
  const [ready, setReady] = useState(false)
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [wsId, setWsId] = useState<string | null>(localStorage.getItem('pw.ws'))
  const [month, setMonth] = useState(thisMonth())

  useEffect(() => {
    setApiLang(lang)
    document.documentElement.lang = lang
    localStorage.setItem('pw.lang', lang)
  }, [lang])

  const reloadWorkspaces = useCallback(async () => setWorkspaces(await get<Workspace[]>('/workspaces')), [])

  const load = useCallback(async (restore = false) => {
    // On page load there is no access token in memory: restore it from the refresh cookie.
    if (restore && !(await refresh())) return setUser(null)
    const me = await get<User>('/users/me')
    setUser(me)
    setLangState(me.preferred_language)
    await reloadWorkspaces()
  }, [reloadWorkspaces])

  useEffect(() => {
    setOnUnauthenticated(() => setUser(null))
    // load(true) awaits the cookie refresh before any setState, so nothing is set synchronously.
    // oxlint-disable-next-line react/set-state-in-effect
    load(true).catch(() => setUser(null)).finally(() => setReady(true))
  }, [load])

  const setSession = useCallback(
    async (t: { access_token: string } | null) => {
      if (!t) await post('/auth/logout').catch(() => {})
      setAccessToken(t?.access_token ?? null)
      if (!t) {
        setWorkspaces([])
        return setUser(null)
      }
      await load()
    },
    [load],
  )

  const setLang = useCallback(
    (l: Lang) => {
      setLangState(l)
      if (user) patch('/users/me', { preferred_language: l }).catch(() => {})
    },
    [user],
  )

  const active = workspaces.filter((w) => w.status === 'active')
  const workspace = active.find((w) => w.id === wsId) ?? active[0] ?? null

  const value = useMemo<Ctx>(() => {
    const dict = dicts[lang]
    const locale = lang === 'id' ? 'id-ID' : 'en-US'
    const t: Ctx['t'] = (key, vars) =>
      Object.entries(vars ?? {}).reduce((s, [k, v]) => s.replace(`{${k}}`, String(v)), dict[key] ?? key)
    return {
      lang, setLang, t, user, setSession, workspaces, workspace, reloadWorkspaces, month, setMonth,
      selectWorkspace: (id) => {
        localStorage.setItem('pw.ws', id)
        setWsId(id)
      },
      money: (v, currency) =>
        v === null || v === undefined
          ? '—'
          : new Intl.NumberFormat(locale, {
              style: 'currency',
              currency: currency ?? workspace?.currency_code ?? 'IDR',
              maximumFractionDigits: 2,
              minimumFractionDigits: 0,
            }).format(Number(v)), // display only; arithmetic stays on the server
      date: (iso, opts) =>
        new Intl.DateTimeFormat(locale, opts ?? { day: 'numeric', month: 'short', year: 'numeric' }).format(
          new Date(iso.length === 10 ? `${iso}T00:00:00` : iso),
        ),
      canWrite: !!workspace && workspace.role !== 'viewer',
      catName: (c) => (!c ? t('cat.uncategorized') : c.system_key ? t(`cat.${c.system_key}`) : c.name ?? ""),
    }
  }, [lang, setLang, user, setSession, workspaces, workspace, reloadWorkspaces, month])

  if (!ready) return null
  return <AppCtx.Provider value={value}>{children}</AppCtx.Provider>
}

/** Fetch helper that refetches when deps change and keeps the last data while reloading. */
export function useFetch<T>(path: string | null, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<Error | null>(null)
  const [tick, setTick] = useState(0)
  // Loading is derived: the current request key differs from the last one that settled.
  const key = JSON.stringify([path, tick, ...deps])
  const [settled, setSettled] = useState<string | null>(null)
  useEffect(() => {
    if (!path) return
    let live = true
    get<T>(path)
      .then((d) => live && (setData(d), setError(null)))
      .catch((e) => live && setError(e))
      .finally(() => live && setSettled(key))
    return () => {
      live = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, tick, ...deps])
  return { data, error, loading: !!path && settled !== key, reload: () => setTick((x) => x + 1) }
}
