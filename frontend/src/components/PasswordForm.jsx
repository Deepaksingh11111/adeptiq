import { useState } from 'react'
import { api } from '../api'
import { ErrorBox, Notice } from './ui'

export default function PasswordForm() {
  const [f, setF] = useState({ current_password: '', new_password: '', confirm: '' })
  const [err, setErr] = useState(null)
  const [ok, setOk] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setErr(null); setOk(false)
    if (f.new_password !== f.confirm) return setErr(new Error('New passwords do not match'))
    try { await api.post('/auth/change-password', { current_password: f.current_password, new_password: f.new_password }); setOk(true); setF({ current_password: '', new_password: '', confirm: '' }) } catch (x) { setErr(x) }
  }
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  return (
    <form onSubmit={submit} className="space-y-3">
      <ErrorBox error={err} />{ok && <Notice tone="ok">Password updated.</Notice>}
      <div><label className="label" htmlFor="cur">Current password</label><input id="cur" type="password" required autoComplete="current-password" className="w-full" value={f.current_password} onChange={set('current_password')} /></div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div><label className="label" htmlFor="nw">New password</label><input id="nw" type="password" required minLength={8} autoComplete="new-password" className="w-full" value={f.new_password} onChange={set('new_password')} /></div>
        <div><label className="label" htmlFor="cf">Confirm new password</label><input id="cf" type="password" required autoComplete="new-password" className="w-full" value={f.confirm} onChange={set('confirm')} /></div>
      </div>
      <button className="btn-primary">Update password</button>
    </form>
  )
}
