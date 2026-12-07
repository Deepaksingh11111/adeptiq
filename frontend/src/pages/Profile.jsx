import { useState } from 'react'
import { Link } from 'react-router-dom'
import { BarChart3, History, KeyRound, Monitor, RotateCcw, Pencil } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import HistoryList from '../components/HistoryList'
import { useFetch } from '../components/hooks'
import PasswordForm from '../components/PasswordForm'
import ProfileForm from '../components/ProfileForm'
import ThemeSelector from '../components/ThemeSelector'
import { Avatar, Modal, Notice, fmtDate, roleLabel } from '../components/ui'

export default function Profile() {
  const { user } = useAuth()
  const { setTheme } = useTheme()
  const [dlg, setDlg] = useState(null)
  const [msg, setMsg] = useState(null)
  const { data: act } = useFetch('/dashboard/activity')
  const { data: hist } = useFetch('/attempts')
  const Row = ({ k, v }) => <div className="flex justify-between gap-4 border-b border-slate-100 py-2 text-sm last:border-0 dark:border-slate-800"><span className="text-slate-500">{k}</span><span className="text-right font-medium">{v || '—'}</span></div>
  const reset = async () => {
    if (!window.confirm('Reset display preferences (theme, course layout) to defaults?')) return
    localStorage.removeItem('adeptiq-view'); await setTheme('system'); setMsg('Page preferences reset to default.')
  }
  return (
    <div className="space-y-4">
      <div className="card flex flex-wrap items-center gap-4 p-5">
        <Avatar user={user} size={80} />
        <div className="min-w-0 flex-1"><h1 className="text-2xl font-semibold">{user.full_name}</h1><span className="chip bg-brand-100 text-brand-900">{roleLabel(user.role)}</span></div>
        <div className="flex flex-wrap gap-2"><button className="btn-primary" onClick={() => setDlg('edit')}><Pencil size={14} />Edit Profile</button><button className="btn-ghost" onClick={() => setDlg('pw')}><KeyRound size={14} />Change Password</button><button className="btn-ghost" onClick={reset}><RotateCcw size={14} />Reset Page to Default</button></div>
      </div>
      {msg && <Notice tone="ok">{msg}</Notice>}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <section className="card p-5"><h2 className="mb-2 font-semibold">User details</h2>
          <Row k="Email" v={user.email} /><Row k="Timezone" v={user.timezone} /><Row k="Program / Track" v={user.program} /><Row k="Institution" v={user.tenant_name || 'Independent learner'} /><Row k="Bio / goals" v={user.bio} /></section>
        <section className="card p-5"><h2 className="mb-3 font-semibold">Appearance & theme</h2><ThemeSelector /></section>
        <section className="card p-5"><h2 className="mb-3 font-semibold">Reports & adaptive analytics</h2>
          <ul className="space-y-2 text-sm">
            <li><button className="flex items-center gap-2 text-link hover:underline" onClick={() => setDlg('sessions')}><Monitor size={15} />Browser Sessions</button></li>
            <li><Link className="flex items-center gap-2 text-link hover:underline" to="/dashboard"><BarChart3 size={15} />Grades & Mastery Overview</Link></li>
            <li><button className="flex items-center gap-2 text-link hover:underline" onClick={() => setDlg('logs')}><History size={15} />Knowledge Tracing Logs</button></li>
          </ul></section>
        <section className="card p-5"><h2 className="mb-2 font-semibold">Login activity & security</h2>
          <Row k="First access" v={fmtDate(act?.first_access)} /><Row k="Last access" v={fmtDate(act?.last_access)} /><Row k="Total sign-ins" v={act?.login_count} /><Row k="Active sessions" v="This device (token valid 8 hours)" />
          <button className="btn-ghost mt-3 w-full" onClick={() => setDlg('pw')}>Manage password & credentials</button></section>
      </div>
      <section className="card p-5" aria-label="Quiz history">
        <div className="mb-1 flex items-center justify-between"><h2 className="font-semibold">Quiz history</h2><Link to="/quiz-history" className="text-sm font-semibold text-link hover:underline">View all</Link></div>
        <p className="mb-2 text-sm text-slate-500">Every quiz you submit is saved permanently. Open one to review your answers or download the result again.</p>
        <HistoryList attempts={(hist?.attempts || []).slice(0, 5)} />
      </section>
      {dlg === 'edit' && <Modal title="Edit profile" onClose={() => setDlg(null)}><ProfileForm onSaved={() => setTimeout(() => setDlg(null), 600)} /></Modal>}
      {dlg === 'pw' && <Modal title="Change password" onClose={() => setDlg(null)}><PasswordForm /></Modal>}
      {dlg === 'sessions' && <Modal title="Browser sessions" onClose={() => setDlg(null)}><p className="text-sm">Adeptiq uses stateless tokens: signing in on a device creates a session valid for 8 hours, and logging out ends it on that device. Signed in here since <b>{fmtDate(act?.last_access)}</b>. If you suspect misuse, change your password and sign in again.</p></Modal>}
      {dlg === 'logs' && (
        <Modal title="Knowledge tracing logs" onClose={() => setDlg(null)} wide>
          {act?.attempts.length ? (
            <table className="w-full text-sm"><thead><tr className="text-left text-xs font-semibold text-slate-600 dark:text-slate-400"><th className="py-1">When</th><th>Assessment</th><th>Score</th><th>Time</th><th>Hints</th></tr></thead>
              <tbody>{act.attempts.map((a) => <tr key={a.id} className="border-t border-slate-200 dark:border-slate-800"><td className="py-1.5">{fmtDate(a.at)}</td><td>#{a.assessment}</td><td>{Math.round(a.score_pct)}%</td><td>{Math.round(a.time_s)} s</td><td>{a.hints}</td></tr>)}</tbody></table>
          ) : <p className="text-sm text-slate-500">No quiz attempts yet.</p>}
        </Modal>
      )}
    </div>
  )
}
