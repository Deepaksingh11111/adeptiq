import { useState } from 'react'
import { KeyRound, Plus, Upload, UserCheck, UserX } from 'lucide-react'
import { api } from '../api'
import { useFetch } from '../components/hooks'
import { ErrorBox, Modal, Notice, Spinner, fmtDate, roleLabel } from '../components/ui'
import { useAuth } from '../context/AuthContext'

function Credentials({ rows, onClose }) {
  const csv = 'email,temporary_password\n' + rows.map((r) => `${r.email},${r.temporary_password}`).join('\n')
  return (
    <Modal title="Temporary credentials" onClose={onClose} wide>
      <Notice tone="warn">These passwords are shown only once. Share them securely — users must set a new password at first sign-in.</Notice>
      <div className="max-h-64 overflow-y-auto"><table className="w-full text-sm"><tbody>{rows.map((r) => <tr key={r.email} className="border-t border-slate-200 dark:border-slate-800"><td className="py-1.5">{r.email}</td><td><code>{r.temporary_password}</code></td></tr>)}</tbody></table></div>
      <button className="btn-ghost mt-3" onClick={() => navigator.clipboard?.writeText(csv)}>Copy as CSV</button>
    </Modal>
  )
}

function Overview() {
  const { data } = useFetch('/admin/analytics')
  if (!data) return <Spinner />
  const Stat = ({ k, v }) => <div className="card p-4"><div className="text-sm text-slate-500">{k}</div><div className="text-3xl font-bold">{v ?? '—'}</div></div>
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <Stat k="Courses" v={data.courses} /><Stat k="Self-paced courses" v={data.self_paced} /><Stat k="Enrollments" v={data.enrollments} /><Stat k="Avg mastery" v={data.avg_mastery != null ? `${Math.round(data.avg_mastery * 100)}%` : null} />
      {Object.entries(data.users_by_role).map(([r, n]) => <Stat key={r} k={roleLabel(r)} v={n} />)}
    </div>
  )
}

function Users({ tenants }) {
  const { user: me } = useAuth()
  const [q, setQ] = useState('')
  const { data, reload, error } = useFetch(`/admin/users?q=${encodeURIComponent(q)}`)
  const [dlg, setDlg] = useState(null)
  const [creds, setCreds] = useState(null)
  const [err, setErr] = useState(null)
  const [f, setF] = useState({ email: '', full_name: '', role: 'classroom_student', tenant_id: '' })
  const [csv, setCsv] = useState('email,full_name,role,batch\n')
  const [result, setResult] = useState(null)
  const roles = me.role === 'super_admin' ? ['college_admin', 'teacher', 'classroom_student'] : ['teacher', 'classroom_student']
  const tenantBody = me.role === 'super_admin' ? { tenant_id: Number(f.tenant_id) } : {}
  const create = async (e) => {
    e.preventDefault(); setErr(null)
    try { const r = await api.post('/admin/users', { ...f, ...tenantBody }); setDlg(null); setCreds([{ email: r.user.email, temporary_password: r.temporary_password }]); reload() } catch (x) { setErr(x) }
  }
  const bulk = async (e) => {
    e.preventDefault(); setErr(null)
    try { const r = await api.post('/admin/users/bulk', { csv, ...tenantBody }); setResult(r); setCreds(r.created); reload() } catch (x) { setErr(x) }
  }
  const act = async (fn) => { try { await fn(); reload() } catch (x) { setErr(x) } }
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2"><input className="min-w-48 flex-1" placeholder="Search users" aria-label="Search users" value={q} onChange={(e) => setQ(e.target.value)} /><button className="btn-primary" onClick={() => { setErr(null); setDlg('one') }}><Plus size={15} />Add user</button><button className="btn-ghost" onClick={() => { setErr(null); setResult(null); setDlg('bulk') }}><Upload size={15} />Bulk CSV</button></div>
      <ErrorBox error={err || error} />
      <div className="card overflow-x-auto"><table className="w-full text-sm"><thead><tr className="text-left text-xs font-semibold text-slate-600 dark:text-slate-400"><th className="p-3">User</th><th>Role</th><th>Institution</th><th>Last login</th><th>Status</th><th /></tr></thead>
        <tbody>{data?.users.map((u) => (
          <tr key={u.id} className="border-t border-slate-200 dark:border-slate-800"><td className="p-3">{u.full_name}<div className="text-xs text-slate-500">{u.email}</div></td><td>{roleLabel(u.role)}</td><td>{u.tenant_name || '—'}</td><td>{fmtDate(u.last_login_at)}</td>
            <td>{u.is_active ? <span className="chip bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-200">Active</span> : <span className="chip bg-slate-200 text-slate-700">Disabled</span>}{u.must_change_password && <span className="chip ml-1 bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-200">Pending first login</span>}</td>
            <td className="space-x-1 whitespace-nowrap p-2 text-right">{u.id !== me.id && (me.role === 'super_admin' || !['college_admin', 'super_admin'].includes(u.role)) && <>
              <button className="btn-ghost p-1.5" title="Reset password" aria-label={`Reset password for ${u.email}`} onClick={() => act(async () => { if (window.confirm(`Reset password for ${u.email}?`)) { const r = await api.post(`/admin/users/${u.id}/reset-password`); setCreds([{ email: u.email, temporary_password: r.temporary_password }]) } })}><KeyRound size={14} /></button>
              <button className="btn-ghost p-1.5" title={u.is_active ? 'Disable' : 'Enable'} aria-label={u.is_active ? `Disable ${u.email}` : `Enable ${u.email}`} onClick={() => act(() => api.patch(`/admin/users/${u.id}`, { is_active: !u.is_active }))}>{u.is_active ? <UserX size={14} /> : <UserCheck size={14} />}</button></>}</td></tr>))}</tbody></table></div>
      {dlg === 'one' && (
        <Modal title="Add user" onClose={() => setDlg(null)}>
          <form onSubmit={create} className="space-y-3"><ErrorBox error={err} />
            <div><label className="label" htmlFor="ue">Email</label><input id="ue" type="email" required className="w-full" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></div>
            <div><label className="label" htmlFor="un">Full name</label><input id="un" required className="w-full" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></div>
            <div><label className="label" htmlFor="ur">Role</label><select id="ur" className="w-full" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}>{roles.map((r) => <option key={r} value={r}>{roleLabel(r)}</option>)}</select></div>
            {me.role === 'super_admin' && <div><label className="label" htmlFor="ut">Institution</label><select id="ut" required className="w-full" value={f.tenant_id} onChange={(e) => setF({ ...f, tenant_id: e.target.value })}><option value="">Select…</option>{tenants.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select></div>}
            <p className="text-xs text-slate-500">A temporary password is generated; the user must change it on first sign-in.</p>
            <div className="flex justify-end"><button className="btn-primary">Create user</button></div></form>
        </Modal>)}
      {dlg === 'bulk' && (
        <Modal title="Bulk upload (CSV)" onClose={() => setDlg(null)} wide>
          <form onSubmit={bulk} className="space-y-3"><ErrorBox error={err} />
            {me.role === 'super_admin' && <select required className="w-full" aria-label="Institution" value={f.tenant_id} onChange={(e) => setF({ ...f, tenant_id: e.target.value })}><option value="">Institution…</option>{tenants.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select>}
            <label className="label" htmlFor="csv">CSV — columns: email, full_name, role, batch (optional)</label>
            <textarea id="csv" rows={8} className="w-full font-mono text-sm" value={csv} onChange={(e) => setCsv(e.target.value)} />
            <label className="btn-ghost cursor-pointer text-xs">Load file<input type="file" hidden accept=".csv,text/csv" onChange={async (e) => { const fl = e.target.files[0]; if (fl) setCsv(await fl.text()) }} /></label>
            {result && <Notice tone={result.failed.length ? 'warn' : 'ok'}>{result.created.length} created, {result.failed.length} failed{result.failed.length > 0 && <ul className="mt-1 list-disc pl-5">{result.failed.slice(0, 8).map((x) => <li key={x.row}>Row {x.row} ({x.email || 'blank'}): {x.reason}</li>)}</ul>}</Notice>}
            <div className="flex justify-end"><button className="btn-primary">Import users</button></div></form>
        </Modal>)}
      {creds && creds.length > 0 && <Credentials rows={creds} onClose={() => setCreds(null)} />}
    </div>
  )
}

function Batches() {
  const { user: me } = useAuth()
  const { data, reload } = useFetch('/admin/batches')
  const { data: users } = useFetch('/admin/users?role=classroom_student')
  const { data: tenants } = useFetch(me.role === 'super_admin' ? '/admin/tenants' : null)
  const [name, setName] = useState('')
  const [tid, setTid] = useState('')
  const [pick, setPick] = useState({})
  const [err, setErr] = useState(null)
  const run = async (fn) => { setErr(null); try { await fn(); reload() } catch (x) { setErr(x) } }
  return (
    <div className="space-y-3">
      <ErrorBox error={err} />
      <form className="card flex flex-wrap gap-2 p-3" onSubmit={(e) => { e.preventDefault(); run(async () => { await api.post('/admin/batches', { name, ...(me.role === 'super_admin' ? { tenant_id: Number(tid) } : {}) }); setName('') }) }}>
        {me.role === 'super_admin' && <select required aria-label="Institution" value={tid} onChange={(e) => setTid(e.target.value)}><option value="">Institution…</option>{tenants?.tenants.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select>}
        <input required className="min-w-48 flex-1" placeholder="New batch / classroom name" value={name} onChange={(e) => setName(e.target.value)} /><button className="btn-primary">Create batch</button></form>
      {data?.batches.map((b) => (
        <div key={b.id} className="card flex flex-wrap items-center justify-between gap-2 p-3"><div><b>{b.name}</b> <span className="text-sm text-slate-500">{b.members} members</span></div>
          <div className="flex gap-2"><select aria-label={`Add student to ${b.name}`} value={pick[b.id] || ''} onChange={(e) => setPick({ ...pick, [b.id]: e.target.value })}><option value="">Add student…</option>{users?.users.filter((u) => u.tenant_id === b.tenant_id).map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}</select>
            <button className="btn-ghost" disabled={!pick[b.id]} onClick={() => run(() => api.post(`/admin/batches/${b.id}/members`, { user_ids: [Number(pick[b.id])] }))}>Add</button></div></div>
      ))}
      {data?.batches.length === 0 && <p className="text-sm text-slate-500">No batches yet.</p>}
    </div>
  )
}

function Tenants({ onChange }) {
  const { data, reload } = useFetch('/admin/tenants')
  const [f, setF] = useState({ name: '', code: '', admin_email: '', admin_name: '' })
  const [err, setErr] = useState(null)
  const [creds, setCreds] = useState(null)
  const create = async (e) => {
    e.preventDefault(); setErr(null)
    try { const r = await api.post('/admin/tenants', f); if (r.admin) setCreds([r.admin]); setF({ name: '', code: '', admin_email: '', admin_name: '' }); reload(); onChange() } catch (x) { setErr(x) }
  }
  return (
    <div className="space-y-3">
      <ErrorBox error={err} />
      <form onSubmit={create} className="card grid gap-2 p-3 sm:grid-cols-2 lg:grid-cols-5">
        <input required placeholder="College name" aria-label="College name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
        <input required placeholder="Code (e.g. MIT)" aria-label="Code" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} />
        <input type="email" placeholder="Admin email (optional)" aria-label="Admin email" value={f.admin_email} onChange={(e) => setF({ ...f, admin_email: e.target.value })} />
        <input placeholder="Admin name" aria-label="Admin name" value={f.admin_name} onChange={(e) => setF({ ...f, admin_name: e.target.value })} />
        <button className="btn-primary">Create college</button></form>
      <div className="card divide-y divide-slate-200 dark:divide-slate-800">
        {data?.tenants.map((t) => (
          <div key={t.id} className="flex items-center justify-between p-3"><div><b>{t.name}</b> <span className="text-xs text-slate-500">{t.code} · {t.users} users</span></div>
            <button className="btn-ghost" onClick={async () => { await api.patch(`/admin/tenants/${t.id}`, { is_active: !t.is_active }); reload() }}>{t.is_active ? 'Suspend' : 'Reactivate'}</button></div>))}
      </div>
      {creds && <Credentials rows={creds} onClose={() => setCreds(null)} />}
    </div>
  )
}

function PlatformSettings() {
  const { data, reload } = useFetch('/admin/settings')
  const [err, setErr] = useState(null)
  if (!data) return <Spinner />
  const set = async (k, v) => { try { await api.put('/admin/settings', { [k]: v }); reload() } catch (x) { setErr(x) } }
  return (
    <div className="card space-y-3 p-4">
      <ErrorBox error={err} />
      <Notice tone={data.llm_configured ? 'ok' : 'warn'}>{data.llm_configured ? 'An LLM API key is configured on the server.' : 'No LLM API key is configured — the offline generator is used. Set GROQ_API_KEY in backend/.env.'}</Notice>
      {[['ai_generation_enabled', 'Enable automatic course and quiz generation'], ['self_signup_enabled', 'Allow independent learners to self-register']].map(([k, l]) => <label key={k} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={!!data.settings[k]} onChange={(e) => set(k, e.target.checked)} />{l}</label>)}
    </div>
  )
}

export default function Admin() {
  const { user } = useAuth()
  const sup = user.role === 'super_admin'
  const [tab, setTab] = useState('overview')
  const tenants = useFetch(sup ? '/admin/tenants' : null)
  const tabs = [['overview', 'Overview'], ['users', 'Users'], ['batches', 'Batches'], ...(sup ? [['tenants', 'Colleges'], ['settings', 'Platform settings']] : [])]
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{sup ? 'Super Admin Console' : `${user.tenant_name} — College Admin`}</h1>
      <div className="flex flex-wrap gap-1">{tabs.map(([k, l]) => <button key={k} onClick={() => setTab(k)} className={`rounded px-3 py-1.5 text-sm font-medium ${tab === k ? 'bg-brand-50 text-link' : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'}`}>{l}</button>)}</div>
      {tab === 'overview' && <Overview />}
      {tab === 'users' && <Users tenants={tenants.data?.tenants || []} />}
      {tab === 'batches' && <Batches />}
      {tab === 'tenants' && <Tenants onChange={tenants.reload} />}
      {tab === 'settings' && <PlatformSettings />}
    </div>
  )
}
