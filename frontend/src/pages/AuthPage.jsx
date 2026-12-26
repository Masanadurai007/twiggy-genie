import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { ErrorBox } from '../components/common/Marks'

export default function AuthPage() {
  const { login, signup } = useAuth()
  const nav = useNavigate()
  const [mode, setMode] = useState('login')
  const [f, setF] = useState({ email: '', password: '', name: '' })
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try {
      if (mode === 'login') await login(f.email, f.password)
      else await signup({ email: f.email, password: f.password, name: f.name })
      nav(mode === 'signup' ? '/profile?welcome=1' : '/')
    } catch (er) { setErr(er) } finally { setBusy(false) }
  }
  return (
    <div className="auth-wrap">
      <section className="card hero rise">
        <div className="row" style={{ gap: 14 }}>
          <div className="orb big" aria-hidden="true" />
          <span className="pill saffron">Enterprise AI Food Commerce</span>
        </div>
        <h1>Your wish,<br />safely granted.</h1>
        <p className="muted">Tell Genie what you feel like eating. It knows your diet and allergens, shows you the order first, and never orders without your yes.</p>
        <img className="hero-banner-img" src="/images/hero-banner.jpg" alt="Curated fresh dishes" />
        <ul className="points">
          <li>Allergen and diet rules enforced by the server, not by a prompt</li>
          <li>One-time confirmation before any order is placed</li>
          <li>The same tools work from Claude, ChatGPT or Cursor over MCP</li>
        </ul>
      </section>
      <form className="card rise" style={{ '--d': '0.1s' }} onSubmit={submit} aria-label={mode === 'login' ? 'Log in' : 'Sign up'}>
        <div className="chips" role="tablist" style={{ marginBottom: 18 }}>
          <button type="button" role="tab" aria-selected={mode === 'login'} className={'pill big' + (mode === 'login' ? ' saffron' : '')} onClick={() => setMode('login')}>Log in</button>
          <button type="button" role="tab" aria-selected={mode === 'signup'} className={'pill big' + (mode === 'signup' ? ' saffron' : '')} onClick={() => setMode('signup')}>Sign up</button>
        </div>
        <ErrorBox error={err} />
        {mode === 'signup' && <label className="field"><span>Name</span><input className="input" value={f.name} onChange={set('name')} autoComplete="name" /></label>}
        <label className="field"><span>Email</span><input className="input" type="email" required value={f.email} onChange={set('email')} autoComplete="email" /></label>
        <label className="field"><span>Password</span><input className="input" type="password" required minLength={mode === 'signup' ? 8 : 1} value={f.password} onChange={set('password')} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} />
          {mode === 'signup' && <small className="muted">At least 8 characters</small>}</label>
        <button className="btn primary" style={{ width: '100%' }} disabled={busy}>{busy ? 'One moment…' : mode === 'login' ? 'Log in' : 'Create account'}</button>
      </form>
    </div>
  )
}
