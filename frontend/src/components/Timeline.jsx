import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertTriangle, CalendarClock, ClipboardCheck, FileText, Rocket, Search, CalendarDays, Wrench } from 'lucide-react'
import { api } from '../api'
import { useDebounced, useFetch } from './hooks'
import { ErrorBox, Modal, Spinner, fmtDate } from './ui'

const ICON = { quiz: ClipboardCheck, revision: CalendarClock, remedial: Wrench, assignment: FileText, personal: CalendarDays, advanced: Rocket }
const TONE = { quiz: 'bg-sky-100 text-sky-800 dark:bg-sky-900/40 dark:text-sky-200', revision: 'bg-violet-100 text-violet-800 dark:bg-violet-900/40 dark:text-violet-200', remedial: 'bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-200', assignment: 'bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-200', personal: 'bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-200', advanced: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-200' }

export default function Timeline({ onChange }) {
  const nav = useNavigate()
  const [range, setRange] = useState('7d')
  const [sort, setSort] = useState('date')
  const [q, setQ] = useState('')
  const dq = useDebounced(q)
  const { data, error, loading, reload } = useFetch(`/dashboard/timeline?range=${range}&sort=${sort}&q=${encodeURIComponent(dq)}`)
  const [submitting, setSubmitting] = useState(null)
  const [note, setNote] = useState('')
  const [err, setErr] = useState(null)

  const act = (e) => {
    if (e.event_type === 'assignment') return setSubmitting(e)
    if (e.ref_kind === 'assessment') return nav(`/quiz/${e.ref_id}`)
    if (e.ref_kind === 'module') return nav(`/courses/${e.course_id}?module=${e.ref_id}`)
    if (e.ref_kind === 'lesson') return nav(`/courses/${e.course_id}/lessons/${e.ref_id}`)
    if (e.course_id) return nav(`/courses/${e.course_id}`)
  }
  const submit = async () => {
    try { await api.post(`/timeline/${submitting.id}/complete`, { note }); setSubmitting(null); setNote(''); reload(); onChange?.() } catch (x) { setErr(x) }
  }
  const markDone = async (e) => { await api.post(`/timeline/${e.id}/complete`); reload(); onChange?.() }

  return (
    <section className="card p-4" aria-label="Adaptive timeline">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Adaptive Timeline</h2>
        <div className="flex flex-wrap gap-2">
          <select aria-label="Timeframe" value={range} onChange={(e) => setRange(e.target.value)}>
            <option value="7d">Next 7 days</option><option value="30d">Next 30 days</option><option value="overdue">Overdue</option><option value="all">All</option>
          </select>
          <select aria-label="Sort" value={sort} onChange={(e) => setSort(e.target.value)}><option value="date">Sort by date</option><option value="course">Sort by course</option></select>
        </div>
      </div>
      <div className="relative mb-3"><Search size={15} className="absolute left-3 top-3 text-slate-400" /><input className="w-full pl-9" placeholder="Search activities…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search timeline" /></div>
      <ErrorBox error={error} />
      {loading && !data ? <Spinner /> : (
        <ul className="divide-y divide-slate-200 dark:divide-slate-800">
          {data?.events.length === 0 && <li className="py-8 text-center text-sm text-slate-500">Nothing here. Take a diagnostic or generate a course to fill your timeline.</li>}
          {data?.events.map((e) => {
            const Icon = ICON[e.event_type] || CalendarDays
            return (
              <li key={e.id} className="flex items-start gap-3 py-3">
                <span className={`mt-0.5 rounded-lg p-2 ${TONE[e.event_type] || TONE.personal}`}><Icon size={16} /></span>
                <div className="min-w-0 flex-1">
                  <div className={`font-medium ${e.status === 'done' ? 'text-slate-400 line-through' : ''}`}>{e.title}</div>
                  <div className="text-xs text-slate-500">{e.course_title && <>{e.course_title} · </>}{fmtDate(e.due_date)}{e.overdue && <span className="ml-2 inline-flex items-center gap-1 font-semibold text-red-600"><AlertTriangle size={12} />Overdue</span>}</div>
                </div>
                <div className="flex shrink-0 gap-2">
                  {e.action && <button className="btn-primary px-2.5 py-1 text-xs" onClick={() => act(e)}>{e.action}</button>}
                  {e.status === 'pending' && e.event_type === 'personal' && <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => markDone(e)}>Done</button>}
                </div>
              </li>
            )
          })}
        </ul>
      )}
      {submitting && (
        <Modal title={`Submit: ${submitting.title}`} onClose={() => setSubmitting(null)}>
          <ErrorBox error={err} />
          <label className="label" htmlFor="note">Your submission (text or link)</label>
          <textarea id="note" rows={5} className="w-full" value={note} onChange={(e) => setNote(e.target.value)} />
          <div className="mt-3 flex justify-end gap-2"><button className="btn-ghost" onClick={() => setSubmitting(null)}>Cancel</button><button className="btn-primary" disabled={!note.trim()} onClick={submit}>Submit</button></div>
        </Modal>
      )}
    </section>
  )
}
