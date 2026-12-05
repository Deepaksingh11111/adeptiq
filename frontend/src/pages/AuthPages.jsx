import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import Logo from '../components/Logo'
import { ErrorBox } from '../components/ui'

function Shell({ title, subtitle, children }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 px-3 py-8 dark:bg-slate-950">
      <Link to="/" className="mb-5" aria-label="Adeptiq home"><Logo className="h-14 sm:h-16" /></Link>
      <div className="card w-full max-w-md p-5 sm:p-7">
        <h1 className="text-2xl font-semibold">{title}</h1>
        <p className="mb-5 mt-1 text-sm text-slate-600 dark:text-slate-400">{subtitle}</p>
        {children}
      </div>
    </div>
  )
}

export function Login() {
  const { login } = useAuth()
  const nav = useNavigate()
  const loc = useLocation()
  const [f, setF] = useState({ email: '', password: '' })
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try {
      const u = await login(f.email, f.password)
      nav(u.must_change_password ? '/first-login-setup' : (loc.state?.from || '/home'), { replace: true })
    } catch (x) { setErr(x) } finally { setBusy(false) }
  }
  return (
    <Shell title="Welcome back" subtitle="Sign in with your Adeptiq or college account.">
      <ErrorBox error={err} />
      <form onSubmit={submit} className="space-y-3">
        <div><label className="label" htmlFor="email">Email</label><input id="email" type="email" required autoComplete="username" className="w-full" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></div>
        <div><label className="label" htmlFor="pw">Password</label><input id="pw" type="password" required autoComplete="current-password" className="w-full" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></div>
        <button className="btn-primary w-full" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
      </form>
      <p className="mt-5 text-center text-sm text-slate-600 dark:text-slate-400">Independent learner? <Link className="font-semibold text-link hover:underline" to="/register">Create an account</Link></p>
    </Shell>
  )
}

export function Register() {
  const { register } = useAuth()
  const nav = useNavigate()
  const [f, setF] = useState({ full_name: '', email: '', password: '' })
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try { await register(f.full_name, f.email, f.password); nav('/home', { replace: true }) } catch (x) { setErr(x) } finally { setBusy(false) }
  }
  return (
    <Shell title="Start learning" subtitle="Free self-study account — no college code needed. College students and teachers receive their account from their institution.">
      <ErrorBox error={err} />
      <form onSubmit={submit} className="space-y-3">
        <div><label className="label" htmlFor="n">Full name</label><input id="n" required className="w-full" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></div>
        <div><label className="label" htmlFor="e">Email</label><input id="e" type="email" required autoComplete="username" className="w-full" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></div>
        <div><label className="label" htmlFor="p">Password</label><input id="p" type="password" required minLength={8} autoComplete="new-password" className="w-full" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /><p className="mt-1 text-xs text-slate-500">At least 8 characters with letters and numbers.</p></div>
        <button className="btn-primary w-full" disabled={busy}>{busy ? 'Creating…' : 'Create account'}</button>
      </form>
      <p className="mt-5 text-center text-sm text-slate-600 dark:text-slate-400">Already have an account? <Link className="font-semibold text-link hover:underline" to="/login">Sign in</Link></p>
    </Shell>
  )
}
