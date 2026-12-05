import { useState } from 'react'
import { api } from '../api'
import { useAuth } from '../context/AuthContext'
import AvatarPicker from './AvatarPicker'
import { ErrorBox, Notice } from './ui'

export default function ProfileForm({ onSaved }) {
  const { user, setUser } = useAuth()
  const [f, setF] = useState({ full_name: user.full_name, timezone: user.timezone || '', program: user.program || '', bio: user.bio || '' })
  const [avatar, setAvatar] = useState(undefined)
  const [err, setErr] = useState(null)
  const [saved, setSaved] = useState(false)
  const save = async (e) => {
    e.preventDefault(); setErr(null); setSaved(false)
    try {
      const body = { ...f }
      if (avatar !== undefined) body.avatar_url = avatar
      const r = await api.patch('/auth/me', body)
      setUser(r.user); setSaved(true); onSaved?.()
    } catch (x) { setErr(x) }
  }
  return (
    <form onSubmit={save} className="space-y-3">
      <ErrorBox error={err} />{saved && <Notice tone="ok">Profile saved.</Notice>}
      <AvatarPicker user={{ ...user, avatar_url: avatar === undefined ? user.avatar_url : avatar }} onChange={setAvatar} onError={setErr} />
      {avatar !== undefined && <button type="button" className="ml-3 text-xs text-slate-500 underline" onClick={() => setAvatar(null)}>Remove photo</button>}
      <div><label className="label" htmlFor="pn">Full name</label><input id="pn" required className="w-full" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div><label className="label" htmlFor="tz">Timezone</label><input id="tz" className="w-full" placeholder="Asia/Kolkata" value={f.timezone} onChange={(e) => setF({ ...f, timezone: e.target.value })} /></div>
        <div><label className="label" htmlFor="pg">Program / Track</label><input id="pg" className="w-full" value={f.program} onChange={(e) => setF({ ...f, program: e.target.value })} /></div>
      </div>
      <div><label className="label" htmlFor="bio">Bio / learning goals</label><textarea id="bio" rows={3} className="w-full" value={f.bio} onChange={(e) => setF({ ...f, bio: e.target.value })} /></div>
      <button className="btn-primary">Save profile</button>
    </form>
  )
}
