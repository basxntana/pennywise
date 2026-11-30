import { useState } from 'react'
import { post } from '../api'
import { useApp, type Lang } from '../state'
import { Field, Form, PixelArt, str } from '../ui'

export default function Auth() {
  const { t, lang, setLang, setSession } = useApp()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  return (
    <main className="auth">
      <div className="panel">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <span className="brand"><PixelArt kind="coin" size={24} />PENNYWISE</span>
          <select aria-label={t('top.language')} value={lang} onChange={(e) => setLang(e.target.value as Lang)} style={{ width: 'auto' }}>
            <option value="id">Bahasa Indonesia</option>
            <option value="en">English</option>
          </select>
        </div>
        <p className="muted small" style={{ margin: 0 }}>{t('app.tagline')}</p>
        <h1>{mode === 'login' ? t('auth.login') : t('auth.register')}</h1>
        <Form
          key={mode}
          submitLabel={mode === 'login' ? t('auth.login') : t('auth.register')}
          onSubmit={async (f) => {
            const body = { email: str(f, 'email'), password: String(f.get('password')) }
            const tokens = await post<{ access_token: string; refresh_token: string }>(
              `/auth/${mode}`,
              mode === 'login' ? body : { ...body, display_name: str(f, 'name'), preferred_language: lang },
            )
            await setSession(tokens)
          }}
        >
          {mode === 'register' && <Field label={t('auth.name')}><input name="name" autoComplete="name" maxLength={120} /></Field>}
          <Field label={t('auth.email')}><input name="email" type="email" required autoComplete="email" /></Field>
          <Field label={t('auth.password')}>
            <input name="password" type="password" required minLength={mode === 'register' ? 8 : undefined} maxLength={128}
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'} />
            {mode === 'register' && <span className="muted small">{t('auth.passwordHint')}</span>}
          </Field>
        </Form>
        <button className="ghost" onClick={() => setMode(mode === 'login' ? 'register' : 'login')}>
          {mode === 'login' ? t('auth.toRegister') : t('auth.toLogin')}
        </button>
      </div>
    </main>
  )
}
