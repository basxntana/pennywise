import { BrowserRouter, Link, Navigate, NavLink, Route, Routes } from 'react-router-dom'
import Auth from './pages/Auth'
import Dashboard from './pages/Dashboard'
import Import from './pages/Import'
import Insights from './pages/Insights'
import { Budgets, Goals } from './pages/Planning'
import Settings from './pages/Settings'
import Transactions from './pages/Transactions'
import { AppProvider, useApp, type Lang } from './state'
import { Field, PixelArt } from './ui'

const NAV = [
  { to: '/', key: 'dashboard', icon: '▣' },
  { to: '/transactions', key: 'transactions', icon: '≡' },
  { to: '/insights', key: 'insights', icon: '✎' },
  { to: '/import', key: 'import', icon: '⇪' },
  { to: '/budgets', key: 'budgets', icon: '◈' },
  { to: '/goals', key: 'goals', icon: '★' },
  { to: '/settings', key: 'settings', icon: '⚙' },
]

function Shell() {
  const { t, user, lang, setLang, setSession, workspace, workspaces, selectWorkspace, month, setMonth } = useApp()
  if (!user) return <Auth />
  const active = workspaces.filter((w) => w.status === 'active')
  return (
    <BrowserRouter>
      <div className="shell">
        <aside className="sidebar">
          <Link to="/" className="brand"><PixelArt kind="coin" size={24} />PENNYWISE</Link>
          <nav className="nav" aria-label="Main">
            {NAV.map((n) => (
              <NavLink key={n.to} to={n.to} end>
                {t(`nav.${n.key}`)}
                <small aria-hidden>{t(`nav.${n.key}.game`)}</small>
              </NavLink>
            ))}
          </nav>
          <div style={{ marginTop: 'auto' }} className="muted small">{user.display_name ?? user.email}</div>
          <button onClick={() => setSession(null)}>{t('auth.logout')}</button>
        </aside>
        <div className="main">
          <header className="topbar">
            <Field label={t('top.workspace')}>
              <select value={workspace?.id ?? ''} onChange={(e) => selectWorkspace(e.target.value)}>
                {active.map((w) => <option key={w.id} value={w.id}>{w.workspace_type === 'household' ? '⌂ ' : '☺ '}{w.name} ({t(`ws.${w.workspace_type}`)})</option>)}
              </select>
            </Field>
            <Field label={t('top.month')}>
              <input type="month" value={month} onChange={(e) => e.target.value && setMonth(e.target.value)} />
            </Field>
            <Field label={t('top.language')}>
              <select value={lang} onChange={(e) => setLang(e.target.value as Lang)}>
                <option value="id">Indonesia</option>
                <option value="en">English</option>
              </select>
            </Field>
          </header>
          <main className="content">
            {workspace ? (
              <>
                {workspace.role === 'viewer' && <div className="notice" style={{ marginBottom: 16 }}>{t('common.readOnly')}</div>}
                {/* key: remount pages on workspace switch so no data leaks across workspaces */}
                <Routes key={workspace.id}>
                  <Route path="/" element={<Dashboard />} />
                  <Route path="/transactions" element={<Transactions />} />
                  <Route path="/insights" element={<Insights />} />
                  <Route path="/import" element={<Import />} />
                  <Route path="/budgets" element={<Budgets />} />
                  <Route path="/goals" element={<Goals />} />
                  <Route path="/settings" element={<Settings />} />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </>
            ) : <Settings />}
          </main>
        </div>
        <nav className="bottom-nav" aria-label="Main">
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end>
              <span aria-hidden style={{ fontSize: 18 }}>{n.icon}</span>
              {t(`nav.${n.key}`)}
            </NavLink>
          ))}
        </nav>
      </div>
    </BrowserRouter>
  )
}

export default function App() {
  return (
    <AppProvider>
      <Shell />
    </AppProvider>
  )
}
