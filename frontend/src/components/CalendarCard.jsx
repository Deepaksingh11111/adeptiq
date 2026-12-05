import { useState } from 'react'
import { ChevronLeft, ChevronRight, Plus } from 'lucide-react'
import { api } from '../api'
import { useFetch } from './hooks'
import { ErrorBox, Modal } from './ui'

const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

export default function CalendarCard({ courses, onChange }) {
  const [cursor, setCursor] = useState(() => { const d = new Date(); return new Date(d.getFullYear(), d.getMonth(), 1) })
  const [courseId, setCourseId] = useState('')
  const [selected, setSelected] = useState(null)
  const [modal, setModal] = useState(false)
  const [form, setForm] = useState({ title: '', date: '', course_id: '' })
  const [err, setErr] = useState(null)
  const month = `${cursor.getFullYear()}-${String(cursor.getMonth() + 1).padStart(2, '0')}`
  const { data, reload } = useFetch(`/dashboard/calendar?month=${month}${courseId ? `&course_id=${courseId}` : ''}`)

  const byDay = {}
  ;(data?.events || []).forEach((e) => { const d = new Date(e.due_date + 'Z').getDate(); (byDay[d] ||= []).push(e) })
  const first = cursor.getDay()
  const total = new Date(cursor.getFullYear(), cursor.getMonth() + 1, 0).getDate()
  const cells = [...Array(first).fill(null), ...Array.from({ length: total }, (_, i) => i + 1)]
  const today = new Date()
  const isToday = (d) => d && today.getDate() === d && today.getMonth() === cursor.getMonth() && today.getFullYear() === cursor.getFullYear()

  const create = async () => {
    setErr(null)
    try {
      await api.post('/timeline', { title: form.title, due_date: new Date(form.date).toISOString(), course_id: form.course_id ? Number(form.course_id) : null })
      setModal(false); setForm({ title: '', date: '', course_id: '' }); reload(); onChange?.()
    } catch (x) { setErr(x) }
  }

  return (
    <section className="card p-4" aria-label="Calendar">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Calendar</h2>
        <div className="flex w-full gap-2 sm:w-auto">
          <select className="min-w-0 flex-1 sm:flex-none" aria-label="Course filter" value={courseId} onChange={(e) => setCourseId(e.target.value)}><option value="">All Courses</option>{courses.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}</select>
          <button className="btn-primary shrink-0" onClick={() => setModal(true)}><Plus size={15} />New Event</button>
        </div>
      </div>
      <div className="mb-2 flex items-center justify-between">
        <button className="btn-ghost p-1.5" aria-label="Previous month" onClick={() => setCursor(new Date(cursor.getFullYear(), cursor.getMonth() - 1, 1))}><ChevronLeft size={16} /></button>
        <span className="font-medium">{cursor.toLocaleString([], { month: 'long', year: 'numeric' })}</span>
        <button className="btn-ghost p-1.5" aria-label="Next month" onClick={() => setCursor(new Date(cursor.getFullYear(), cursor.getMonth() + 1, 1))}><ChevronRight size={16} /></button>
      </div>
      <div className="grid grid-cols-7 gap-1 text-center text-xs">
        {DAYS.map((d) => <div key={d} className="py-1 font-semibold text-slate-500">{d}</div>)}
        {cells.map((d, i) => (
          <button key={i} disabled={!d} onClick={() => setSelected(d)} className={`aspect-square rounded border text-sm ${!d ? 'border-transparent' : selected === d ? 'border-brand-600 bg-brand-50' : 'border-slate-200 hover:bg-slate-100 dark:border-slate-800 dark:hover:bg-slate-800'} ${isToday(d) ? 'font-bold text-link' : ''}`}>
            {d}{byDay[d] && <span className="mx-auto mt-0.5 block h-1.5 w-1.5 rounded-full bg-brand-600" aria-label={`${byDay[d].length} events`} />}
          </button>
        ))}
      </div>
      {selected && (
        <div className="mt-3 rounded bg-slate-100 p-3 text-sm dark:bg-slate-800">
          <div className="mb-1 font-semibold">{cursor.toLocaleString([], { month: 'long' })} {selected}</div>
          {(byDay[selected] || []).length === 0 ? <div className="text-slate-500">No events.</div> : byDay[selected].map((e) => <div key={e.id}>• {e.title} <span className="text-xs text-slate-500">({e.course_title || 'Personal'})</span></div>)}
        </div>
      )}
      {modal && (
        <Modal title="New Event" onClose={() => setModal(false)}>
          <ErrorBox error={err} />
          <div className="space-y-3">
            <div><label className="label" htmlFor="et">Title</label><input id="et" className="w-full" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
            <div><label className="label" htmlFor="ed">Date & time</label><input id="ed" type="datetime-local" className="w-full" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} /></div>
            <div><label className="label" htmlFor="ec">Course (optional)</label><select id="ec" className="w-full" value={form.course_id} onChange={(e) => setForm({ ...form, course_id: e.target.value })}><option value="">Personal</option>{courses.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}</select></div>
            <div className="flex justify-end gap-2"><button className="btn-ghost" onClick={() => setModal(false)}>Cancel</button><button className="btn-primary" disabled={!form.title.trim() || !form.date} onClick={create}>Add event</button></div>
          </div>
        </Modal>
      )}
    </section>
  )
}
