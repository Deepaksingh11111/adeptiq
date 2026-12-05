import { X } from 'lucide-react'

export function Spinner({ label = 'Loading…' }) {
  return <div className="flex items-center justify-center gap-3 p-10 text-slate-500"><span className="h-5 w-5 animate-spin rounded-full border-2 border-slate-300 border-t-brand-600" />{label}</div>
}

export function ErrorBox({ error }) {
  if (!error) return null
  return <div role="alert" className="mb-3 rounded border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-800 dark:border-red-900 dark:bg-red-950 dark:text-red-200">{error.message || String(error)}</div>
}

export function Notice({ children, tone = 'info' }) {
  const t = tone === 'ok' ? 'border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950 dark:text-emerald-200'
    : tone === 'warn' ? 'border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-200'
      : 'border-sky-300 bg-sky-50 text-sky-900 dark:border-sky-900 dark:bg-sky-950 dark:text-sky-200'
  return <div className={`mb-3 rounded border px-3 py-2 text-sm ${t}`}>{children}</div>
}

export function Modal({ title, onClose, children, wide }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div role="dialog" aria-modal="true" aria-label={title} className={`card max-h-[90vh] w-full overflow-y-auto p-5 ${wide ? 'max-w-3xl' : 'max-w-md'}`}>
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-lg font-semibold">{title}</h3>
          <button onClick={onClose} aria-label="Close" className="rounded p-1 hover:bg-slate-100 dark:hover:bg-slate-800"><X size={18} /></button>
        </div>
        {children}
      </div>
    </div>
  )
}

export function Avatar({ user, size = 32 }) {
  const initials = (user?.full_name || '?').split(' ').map((s) => s[0]).slice(0, 2).join('').toUpperCase()
  const style = { width: size, height: size, fontSize: size * 0.4 }
  return user?.avatar_url
    ? <img src={user.avatar_url} alt="" style={style} className="rounded-full object-cover" />
    : <span style={style} className="inline-flex items-center justify-center rounded-full bg-slate-200 font-semibold text-slate-700 dark:bg-slate-700 dark:text-slate-100">{initials}</span>
}

// Flat cover colours. Keys match the banner_style values stored by the backend.
const BANNERS = {
  indigo: '#3b5ba9', rose: '#b3425f', emerald: '#2e7d5b', amber: '#b7791f',
  sky: '#1f78c8', violet: '#6b5ba8', teal: '#1c7c86', fuchsia: '#98427f',
}
export function Banner({ style = 'indigo', className = 'h-24' }) {
  const c = BANNERS[style] || BANNERS.indigo
  return (
    <svg className={`w-full rounded-t-lg ${className}`} preserveAspectRatio="xMidYMid slice" viewBox="0 0 300 100" aria-hidden="true">
      <rect width="300" height="100" fill={c} />
      <circle cx="262" cy="18" r="52" fill="#fff" opacity=".12" />
      <rect x="196" y="58" width="64" height="64" fill="#fff" opacity=".10" transform="rotate(18 228 90)" />
      <path d="M0 100 L0 62 L46 100 Z" fill="#000" opacity=".12" />
    </svg>
  )
}

export function ProgressBar({ value = 0, label }) {
  const v = Math.max(0, Math.min(100, value))
  return (
    <div>
      <div className="h-2 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700" role="progressbar" aria-valuenow={Math.round(v)} aria-valuemin={0} aria-valuemax={100}>
        <div className="h-full rounded-full bg-brand-600 transition-all" style={{ width: `${v}%` }} />
      </div>
      {label && <div className="mt-1 text-xs text-slate-500">{label}</div>}
    </div>
  )
}

export const pct = (p) => (p == null ? '—' : `${Math.round(p * 100)}%`)
export const fmtDate = (iso) => (iso ? new Date(iso + (iso.endsWith('Z') ? '' : 'Z')).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : '—')
export const masteryColor = (m) => (m == null ? 'bg-slate-400' : m < 0.6 ? 'bg-red-500' : m < 0.85 ? 'bg-amber-500' : 'bg-emerald-500')
export const roleLabel = (r) => ({ super_admin: 'Super Admin', college_admin: 'College Admin', teacher: 'Teacher', classroom_student: 'Classroom Student', self_student: 'Self-Study Learner' }[r] || r)
