import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AlertTriangle, ArrowRight, ClipboardCheck, Flame, PlayCircle, Target } from 'lucide-react'
import { api } from '../api'
import { useFetch } from './hooks'
import HistoryList from './HistoryList'
import { ErrorBox, ProgressBar, Spinner, pct } from './ui'

const STATE = { continue: 'Continue', start: 'Start', quiz_ready: 'Quiz ready' }

/** Starts a targeted practice quiz for a concept, then opens it. */
export function usePractice() {
  const nav = useNavigate()
  const [busy, setBusy] = useState(null)
  const [err, setErr] = useState(null)
  const run = async (courseId, tag) => {
    setBusy(`${courseId}:${tag}`); setErr(null)
    try { const r = await api.post(`/courses/${courseId}/practice`, { concept_tags: [tag] }); nav(`/quiz/${r.assessment_id}`) } catch (x) { setErr(x); setBusy(null) }
  }
  return { busy, err, run }
}

/** The student's personalised dashboard: where to resume, what is next, what is weak, how the streak is going. */
export default function PersonalHub() {
  const { data, loading, error } = useFetch('/dashboard/personalized')
  const { data: hist } = useFetch('/attempts')
  const practice = usePractice()
  if (loading && !data) return <Spinner />
  if (error || !data) return <ErrorBox error={error} />
  const { streak, resume, next_modules: next, weak_alerts: weak, courses, stats } = data
  return (
    <div className="space-y-4">
      <ErrorBox error={practice.err} />
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <section className="card p-4" aria-label="Learning streak">
          <div className="flex items-center justify-between"><h2 className="flex items-center gap-2 font-semibold"><Flame size={18} className={streak.current ? 'text-orange-500' : 'text-slate-400'} />Streak</h2><span className="text-2xl font-semibold">{streak.current}<span className="ml-1 text-sm font-normal text-slate-500">day{streak.current === 1 ? '' : 's'}</span></span></div>
          <div className="mt-3 flex justify-between" aria-label="Last 7 days">{streak.week.map((d) => <span key={d.date} title={d.date} className={`h-6 w-6 rounded-full ${d.active ? 'bg-orange-500' : 'bg-slate-200 dark:bg-slate-700'}`} />)}</div>
          <p className="mt-2 text-xs text-slate-500">{streak.today_done ? 'You have already learned something today.' : 'Finish a lesson or quiz today to keep it going.'} Longest: {streak.longest}.</p>
        </section>
        <section className="card grid grid-cols-3 gap-2 p-4 text-center md:col-span-2" aria-label="Your numbers">
          {[['Lessons done', stats.lessons_completed], ['Quizzes taken', stats.quizzes_taken], ['Average score', stats.average_score == null ? '—' : `${Math.round(stats.average_score)}%`]].map(([l, v]) => (
            <div key={l} className="flex flex-col justify-center"><div className="text-3xl font-semibold">{v}</div><div className="text-xs text-slate-500">{l}</div></div>))}
        </section>
      </div>

      {resume.length > 0 && (
        <section aria-label="Resume learning">
          <h2 className="mb-2 font-semibold">Resume learning</h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {resume.map((r) => (
              <Link key={r.course_id} to={`/courses/${r.course_id}/lessons/${r.lesson_id}`} className="card flex items-center gap-3 p-4 transition-colors hover:border-brand-600">
                <PlayCircle size={28} className="shrink-0 text-brand-600" />
                <div className="min-w-0 flex-1"><div className="truncate text-xs text-slate-500">{r.course_title}</div><div className="truncate font-medium">{r.lesson_title}</div><div className="mt-1"><ProgressBar value={r.progress_pct} /></div></div>
              </Link>))}
          </div>
        </section>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="card p-4" aria-label="Recommended next">
          <h2 className="mb-2 font-semibold">Recommended next</h2>
          {next.length === 0 ? <p className="text-sm text-slate-500">You are all caught up. Pick a course to keep going.</p> : (
            <ul className="divide-y divide-slate-100 dark:divide-slate-800">{next.map((n) => (
              <li key={`${n.course_id}-${n.module_id}`} className="flex items-center gap-3 py-2">
                <div className="min-w-0 flex-1"><div className="truncate text-xs text-slate-500">{n.course_title}</div><div className="truncate text-sm font-medium">{n.module_title}</div>
                  <div className="text-xs text-slate-500">{n.state === 'quiz_ready' ? 'All lessons done. Your module quiz is unlocked.' : `${n.lessons_done}/${n.lessons_total} lessons done`}</div></div>
                <Link className="btn-primary px-2.5 py-1 text-xs" to={n.state === 'quiz_ready' ? `/courses/${n.course_id}?module=${n.module_id}` : `/courses/${n.course_id}/lessons/${n.lesson_id}`}>{n.state === 'quiz_ready' ? <ClipboardCheck size={13} /> : <ArrowRight size={13} />}{STATE[n.state]}</Link>
              </li>))}</ul>)}
        </section>
        <section className="card p-4" aria-label="Weak topics">
          <div className="mb-2 flex items-center justify-between"><h2 className="flex items-center gap-2 font-semibold"><AlertTriangle size={16} className="text-amber-500" />Weak-topic alerts</h2><Link to="/revision" className="text-xs font-semibold text-link hover:underline">Revision feed</Link></div>
          {weak.length === 0 ? <p className="text-sm text-slate-500">No weak topics right now. Quizzes you take will flag anything that needs another look.</p> : (
            <ul className="divide-y divide-slate-100 dark:divide-slate-800">{weak.map((w) => (
              <li key={`${w.course_id}-${w.concept_tag}`} className="flex items-center gap-3 py-2">
                <div className="min-w-0 flex-1"><div className="truncate text-sm font-medium">{w.name}</div><div className="truncate text-xs text-slate-500">{w.course_title} · mastery {pct(w.mastery)}</div></div>
                <button className="btn-ghost px-2.5 py-1 text-xs" disabled={practice.busy === `${w.course_id}:${w.concept_tag}`} onClick={() => practice.run(w.course_id, w.concept_tag)}><Target size={13} />{practice.busy === `${w.course_id}:${w.concept_tag}` ? 'Preparing…' : 'Practise'}</button>
              </li>))}</ul>)}
        </section>
      </div>

      {courses.length > 0 && (
        <section className="card p-4" aria-label="Progress by course">
          <h2 className="mb-3 font-semibold">Your progress</h2>
          <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2">{courses.map((c) => (
            <li key={c.id}><Link to={`/courses/${c.id}`} className="block hover:text-link"><div className="mb-1 flex justify-between text-sm"><span className="truncate font-medium">{c.title}</span><span className="text-xs text-slate-500">{c.modules_done}/{c.modules_total} modules</span></div></Link>
              <ProgressBar value={c.progress_pct} label={`${Math.round(c.progress_pct)}% complete${c.mastery != null ? ` · mastery ${pct(c.mastery)}` : ''}`} /></li>))}</ul>
        </section>
      )}

      <section className="card p-4" aria-label="Recent quiz history">
        <div className="mb-1 flex items-center justify-between"><h2 className="font-semibold">Recent quizzes</h2><Link to="/quiz-history" className="text-xs font-semibold text-link hover:underline">Full history</Link></div>
        <HistoryList attempts={(hist?.attempts || []).slice(0, 4)} />
      </section>
    </div>
  )
}
