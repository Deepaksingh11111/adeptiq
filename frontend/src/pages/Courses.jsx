import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Archive, Download, LayoutGrid, List, MoreVertical, Plus, RotateCcw, Search, Share2 } from 'lucide-react'
import { api } from '../api'
import { useDebounced, useFetch } from '../components/hooks'
import ShareModal, { exportPack } from '../components/ShareModal'
import { Banner, ErrorBox, ProgressBar, Spinner, pct } from '../components/ui'

function CourseMenu({ course, onShare, onDone, onError }) {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  useEffect(() => {
    const h = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false)
    document.addEventListener('mousedown', h); return () => document.removeEventListener('mousedown', h)
  }, [])
  const run = (fn) => async () => { setOpen(false); try { await fn() } catch (x) { onError(x) } }
  const canExport = course.course_type === 'self_paced' || course.is_owner
  return (
    <div className="relative" ref={ref}>
      <button aria-label="Course options" aria-haspopup="menu" onClick={(e) => { e.preventDefault(); setOpen(!open) }} className="rounded p-1 hover:bg-slate-100 dark:hover:bg-slate-800"><MoreVertical size={18} /></button>
      {open && (
        <div role="menu" className="absolute right-0 z-20 mt-1 w-48 rounded-lg border border-slate-200 bg-white p-1 text-sm shadow-lg dark:border-slate-700 dark:bg-slate-900">
          {canExport && <button role="menuitem" className="flex w-full items-center gap-2 rounded px-3 py-2 hover:bg-slate-100 dark:hover:bg-slate-800" onClick={() => { setOpen(false); onShare(course) }}><Share2 size={14} />Share Course Pack</button>}
          {canExport && <button role="menuitem" className="flex w-full items-center gap-2 rounded px-3 py-2 hover:bg-slate-100 dark:hover:bg-slate-800" onClick={run(() => exportPack(course))}><Download size={14} />Export Syllabus</button>}
          <button role="menuitem" className="flex w-full items-center gap-2 rounded px-3 py-2 hover:bg-slate-100 dark:hover:bg-slate-800" onClick={run(async () => { if (window.confirm('Reset all your progress, mastery and personalised lessons for this course?')) { await api.post(`/courses/${course.id}/reset-progress`); onDone() } })}><RotateCcw size={14} />Reset Progress</button>
          <button role="menuitem" className="flex w-full items-center gap-2 rounded px-3 py-2 hover:bg-slate-100 dark:hover:bg-slate-800" onClick={run(async () => { await api.post(`/courses/${course.id}/archive`); onDone() })}><Archive size={14} />{course.status === 'archived' ? 'Unarchive' : 'Archive'}</button>
        </div>
      )}
    </div>
  )
}

const typeTag = (c) => c.course_type === 'classroom'
  ? <span className="chip bg-sky-100 text-sky-800 dark:bg-sky-900/40 dark:text-sky-200">Classroom</span>
  : <span className="chip bg-violet-100 text-violet-800 dark:bg-violet-900/40 dark:text-violet-200">Self-Study Course</span>

export default function Courses() {
  const nav = useNavigate()
  const [filter, setFilter] = useState('all')
  const [sort, setSort] = useState('accessed')
  const [q, setQ] = useState('')
  const [view, setView] = useState(() => localStorage.getItem('adeptiq-view') || 'card')
  const dq = useDebounced(q)
  const { data, loading, error, reload } = useFetch(`/courses?filter=${filter}&sort=${sort}&q=${encodeURIComponent(dq)}`)
  const [share, setShare] = useState(null)
  const [err, setErr] = useState(null)
  const setV = (v) => { setView(v); localStorage.setItem('adeptiq-view', v) }
  const courses = data?.courses || []

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2"><h1 className="text-2xl font-semibold">My Courses</h1><button className="btn-primary" onClick={() => nav('/course-studio')}><Plus size={16} />New course</button></div>
      <div className="card flex flex-wrap items-center gap-2 p-3">
        <select aria-label="Filter" value={filter} onChange={(e) => setFilter(e.target.value)}>
          <option value="all">All</option><option value="in_progress">In Progress</option><option value="completed">Completed</option><option value="self_paced">Self-Paced</option><option value="classroom">Classroom</option><option value="shared">Shared With Me</option><option value="archived">Archived</option>
        </select>
        <div className="relative min-w-48 flex-1"><Search size={15} className="absolute left-3 top-3 text-slate-400" /><input className="w-full pl-9" placeholder="Search courses" aria-label="Search courses" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <select aria-label="Sort" value={sort} onChange={(e) => setSort(e.target.value)}><option value="accessed">Sort by last accessed</option><option value="mastery">Sort by mastery</option></select>
        <div className="flex overflow-hidden rounded border border-slate-300 dark:border-slate-700">
          <button aria-label="Card view" aria-pressed={view === 'card'} onClick={() => setV('card')} className={`p-2 ${view === 'card' ? 'bg-brand-600 text-white' : ''}`}><LayoutGrid size={16} /></button>
          <button aria-label="List view" aria-pressed={view === 'list'} onClick={() => setV('list')} className={`p-2 ${view === 'list' ? 'bg-brand-600 text-white' : ''}`}><List size={16} /></button>
        </div>
      </div>
      <ErrorBox error={error || err} />
      {loading && !data ? <Spinner /> : courses.length === 0 ? (
        <div className="card p-10 text-center text-slate-500">No courses match. <Link to="/course-studio" className="font-medium text-link">Generate one</Link> or <Link to="/shared-library" className="font-medium text-link">import a pack</Link>.</div>
      ) : view === 'card' ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {courses.map((c) => (
            <article key={c.id} className="card">
              <Banner style={c.banner_style} />
              <div className="space-y-2 p-4">
                <div className="flex items-start justify-between gap-2">
                  <Link to={`/courses/${c.id}`} className="font-semibold hover:text-link">{c.title}</Link>
                  <CourseMenu course={c} onShare={setShare} onDone={reload} onError={setErr} />
                </div>
                <div className="flex flex-wrap items-center gap-2">{typeTag(c)}{c.code && <span className="text-xs text-slate-500">{c.code}</span>}</div>
                <ProgressBar value={c.progress_pct} label={`${Math.round(c.progress_pct)}% complete · Mastery ${pct(c.mastery)}`} />
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="card divide-y divide-slate-200 dark:divide-slate-800">
          {courses.map((c) => (
            <div key={c.id} className="flex items-center gap-3 p-3">
              <div className="w-16 shrink-0 overflow-hidden rounded"><Banner style={c.banner_style} className="h-10 rounded" /></div>
              <div className="min-w-0 flex-1"><Link to={`/courses/${c.id}`} className="font-medium hover:text-link">{c.title}</Link><div className="mt-0.5">{typeTag(c)}</div></div>
              <div className="hidden w-48 sm:block"><ProgressBar value={c.progress_pct} label={`${Math.round(c.progress_pct)}% · Mastery ${pct(c.mastery)}`} /></div>
              <CourseMenu course={c} onShare={setShare} onDone={reload} onError={setErr} />
            </div>
          ))}
        </div>
      )}
      {share && <ShareModal course={share} onClose={() => setShare(null)} />}
    </div>
  )
}
