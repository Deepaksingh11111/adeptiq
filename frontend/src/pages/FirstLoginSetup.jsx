import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { api } from '../api'
import AvatarPicker from '../components/AvatarPicker'
import Logo from '../components/Logo'
import { ErrorBox, Spinner } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import ThemeSelector from '../components/ThemeSelector'
import { useTheme } from '../context/ThemeContext'

export default function FirstLoginSetup() {
  const { user, loading, setUser } = useAuth()
  const { preference } = useTheme()
  const nav = useNavigate()
  const [f, setF] = useState({ full_name: user?.full_name || '', new_password: '', confirm: '' })
  const [avatar, setAvatar] = useState(null)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  if (loading) return <Spinner />
  if (!user) return <Navigate to="/login" replace />
  if (!user.must_change_password) return <Navigate to="/home" replace />

  const submit = async (e) => {
    e.preventDefault(); setErr(null)
    if (f.new_password !== f.confirm) return setErr(new Error('Passwords do not match'))
    setBusy(true)
    try {
      const body = { new_password: f.new_password, full_name: f.full_name, theme_preference: preference }
      if (avatar) body.avatar_url = avatar
      const r = await api.post('/auth/first-login-setup', body)
      setUser(r.user); nav('/home', { replace: true })
    } catch (x) { setErr(x) } finally { setBusy(false) }
  }
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 px-3 py-8 dark:bg-slate-950">
      <div className="mb-5"><Logo className="h-14 sm:h-16" /></div>
      <form onSubmit={submit} className="card w-full max-w-lg space-y-4 p-5 sm:p-7">
        <div><h1 className="text-2xl font-semibold">Set your password</h1><p className="mt-1 text-sm text-slate-600 dark:text-slate-400">You signed in with a temporary password. Choose a new one to continue. You can also update your name, photo and theme here.</p></div>
        <ErrorBox error={err} />
        <div className="flex items-center gap-4">
          <AvatarPicker user={{ ...user, avatar_url: avatar || user.avatar_url }} onChange={setAvatar} onError={setErr} />
          <div className="flex-1"><label className="label" htmlFor="fn">Display name</label><input id="fn" className="w-full" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></div>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div><label className="label" htmlFor="np">New password</label><input id="np" type="password" required minLength={8} autoComplete="new-password" className="w-full" value={f.new_password} onChange={(e) => setF({ ...f, new_password: e.target.value })} /></div>
          <div><label className="label" htmlFor="cp">Confirm password</label><input id="cp" type="password" required autoComplete="new-password" className="w-full" value={f.confirm} onChange={(e) => setF({ ...f, confirm: e.target.value })} /></div>
        </div>
        <p className="-mt-2 text-xs text-slate-500">At least 8 characters, with letters and numbers.</p>
        <div>
          <span className="label">Theme</span>
          <ThemeSelector persist={false} />
        </div>
        <button className="btn-primary w-full" disabled={busy}>{busy ? 'Saving…' : 'Save and continue'}</button>
      </form>
    </div>
  )
}
