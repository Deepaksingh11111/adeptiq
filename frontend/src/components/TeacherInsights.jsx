import { useState } from 'react'
import { AlertTriangle, Users } from 'lucide-react'
import { useFetch } from './hooks'
import AttemptModal from './AttemptModal'
import { ErrorBox, Modal, Spinner, fmtDate, masteryColor, pct } from './ui'

const Stat = ({ label, value }) => <div className="card p-3 text-center"><div className="text-2xl font-semibold">{value}</div><div className="text-xs text-slate-500">{label}</div></div>

function StudentModal({ id, onClose }) {
  const { data, error, loading } = useFetch(`/insights/students/${id}`)
  const [open, setOpen] = useState(null)
  return (
    <Modal title={data ? `${data.student.name}: mastery profile` : 'Student'} wide onClose={onClose}>
      {loading && <Spinner />}<ErrorBox error={error} />
      {data && (
        <div className="space-y-5">
          <p className="text-sm text-slate-500">{data.student.email}</p>
          {data.courses.map((c) => (
            <section key={c.course_id}>
              <div className="mb-1 flex justify-between"><h3 className="font-semibold">{c.course_title}</h3><span className="text-sm text-slate-500">{Math.round(c.progress_pct)}% complete</span></div>
              {c.concepts.length === 0 ? <p className="text-sm text-slate-500">No mastery data yet.</p> : (
                <ul className="grid grid-cols-1 gap-x-6 gap-y-2 sm:grid-cols-2">{c.concepts.map((k) => (
                  <li key={k.name}><div className="flex justify-between text-sm"><span>{k.name}</span><span className="font-medium">{pct(k.mastery)}</span></div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700"><div className={`h-full ${masteryColor(k.mastery)}`} style={{ width: `${k.mastery * 100}%` }} /></div></li>))}</ul>)}
              {c.attempts.length > 0 && <ul className="mt-3 divide-y divide-slate-100 text-sm dark:divide-slate-800">{c.attempts.map((a) => (
                <li key={a.id} className="flex items-center justify-between gap-2 py-1.5"><span className="min-w-0 truncate">{a.title}<span className="ml-2 text-xs text-slate-500">{fmtDate(a.at)}</span></span>
                  <span className="flex shrink-0 items-center gap-3"><b>{Math.round(a.score_pct)}%</b><button className="text-link underline" onClick={() => setOpen(`/attempts/course/${a.id}`)}>Answers</button></span></li>))}</ul>}
            </section>))}
          {data.class_quizzes.length > 0 && <section><h3 className="mb-1 font-semibold">Class quizzes</h3><ul className="text-sm">{data.class_quizzes.map((a) => <li key={a.id} className="flex justify-between py-1"><span>{a.title}</span><span className="flex gap-3"><b>{Math.round(a.score_pct)}%</b><button className="text-link underline" onClick={() => setOpen(`/teaching/quiz-attempts/student/${a.id}`)}>Answers</button></span></li>)}</ul></section>}
        </div>)}
      {open && <AttemptModal path={open} onClose={() => setOpen(null)} />}
    </Modal>
  )
}

/** Teacher / admin dashboard: class-wide weak topics, at-risk students, mastery profiles and quiz engagement. */
export default function TeacherInsights() {
  const { data, loading, error } = useFetch('/insights/teacher')
  const [student, setStudent] = useState(null)
  const [attempt, setAttempt] = useState(null)
  if (loading && !data) return <Spinner />
  if (error || !data) return <ErrorBox error={error} />
  const { totals: t, weak_topics: weak, at_risk: risk, students, course_quizzes: cq, class_quizzes: kq, activity, recent } = data
  const peak = Math.max(1, ...activity.map((a) => a.count))
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Students" value={t.students} /><Stat label="Average mastery" value={pct(t.average_mastery)} /><Stat label="At-risk students" value={t.at_risk} /><Stat label="Submissions (7 days)" value={t.submissions_7d} />
      </div>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="card p-4" aria-label="Weak topics">
          <h2 className="mb-2 font-semibold">Class-wide weak topics</h2>
          {weak.length === 0 ? <p className="text-sm text-slate-500">No topic is struggling across your classes. This fills in as students take quizzes.</p> : (
            <ul className="space-y-2">{weak.map((w) => (
              <li key={`${w.course_id}-${w.concept_tag}`}><div className="flex justify-between text-sm"><span>{w.name} <span className="text-xs text-slate-500">· {w.course_title}</span></span><span className="font-medium">{pct(w.avg_mastery)}</span></div>
                <div className="h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700"><div className={`h-full ${masteryColor(w.avg_mastery)}`} style={{ width: `${w.avg_mastery * 100}%` }} /></div>
                <div className="text-xs text-slate-500">{w.students_struggling} of {w.students_tracked} students below 60%</div></li>))}</ul>)}
        </section>
        <section className="card p-4" aria-label="At-risk students">
          <h2 className="mb-2 flex items-center gap-2 font-semibold"><AlertTriangle size={16} className="text-red-500" />At-risk students</h2>
          {risk.length === 0 ? <p className="text-sm text-slate-500">Nobody is flagged right now.</p> : (
            <ul className="divide-y divide-slate-100 dark:divide-slate-800">{risk.map((r) => (
              <li key={r.id} className="py-2"><button className="text-left font-medium text-link hover:underline" onClick={() => setStudent(r.id)}>{r.name}</button>
                <ul className="mt-0.5 text-xs text-slate-600 dark:text-slate-400">{r.reasons.map((x) => <li key={x}>· {x}</li>)}</ul>
                {r.weak_concepts.length > 0 && <div className="text-xs text-amber-700 dark:text-amber-300">Weak: {r.weak_concepts.join(', ')}</div>}</li>))}</ul>)}
        </section>
      </div>

      <section className="card p-4" aria-label="Quiz engagement">
        <h2 className="mb-2 font-semibold">Quiz engagement</h2>
        <div className="mb-4 flex h-16 items-end gap-1" aria-label="Submissions over the last 14 days">{activity.map((a) => <div key={a.date} title={`${a.date}: ${a.count}`} className="flex-1 rounded-t bg-brand-600/70" style={{ height: `${Math.max(4, (a.count / peak) * 100)}%` }} />)}</div>
        <div className="overflow-x-auto"><table className="w-full text-sm">
          <thead><tr className="text-left text-xs font-semibold text-slate-600 dark:text-slate-400"><th className="py-1">Quiz</th><th>Attempts</th><th>Avg score</th><th>Participation</th></tr></thead>
          <tbody>
            {cq.map((r) => <tr key={`${r.course_id}-${r.quiz}`} className="border-t border-slate-200 dark:border-slate-800"><td className="py-1.5">{r.quiz}<div className="text-xs text-slate-500">{r.course_title}</div></td><td>{r.attempts}</td><td>{Math.round(r.average_score)}%</td><td>{r.participation_pct == null ? '—' : `${r.participation_pct}%`}</td></tr>)}
            {kq.map((r) => <tr key={`k${r.quiz_id}`} className="border-t border-slate-200 dark:border-slate-800"><td className="py-1.5">{r.title}<div className="text-xs text-slate-500">Class quiz{r.public ? ' · public link' : ''}{!r.published && !r.public ? ' · draft' : ''}</div></td><td>{r.attempts}{r.public_attempts ? <span className="text-xs text-slate-500"> ({r.public_attempts} public)</span> : null}</td><td>{r.average_best_score == null ? '—' : `${Math.round(r.average_best_score)}%`}</td><td>{r.participation_pct == null ? '—' : `${r.participation_pct}%`}</td></tr>)}
            {cq.length + kq.length === 0 && <tr><td colSpan={4} className="py-4 text-center text-slate-500">No quiz activity yet.</td></tr>}
          </tbody></table></div>
      </section>

      <section className="card p-4" aria-label="Recent submissions">
        <h2 className="mb-2 font-semibold">Latest submissions</h2>
        {recent.length === 0 ? <p className="text-sm text-slate-500">Quizzes your students submit appear here automatically, with their answers.</p> : (
          <ul className="divide-y divide-slate-100 dark:divide-slate-800">{recent.map((r) => (
            <li key={`${r.kind}-${r.id}`} className="flex items-center gap-3 py-2">
              <div className="min-w-0 flex-1"><div className="truncate text-sm"><b>{r.student}</b> · {r.title}</div><div className="truncate text-xs text-slate-500">{r.context} · {fmtDate(r.at)}{r.weak_topics.length ? ` · weak: ${r.weak_topics.join(', ')}` : ''}</div></div>
              <b className="text-sm">{Math.round(r.score_pct)}%</b>
              <button className="text-sm text-link underline" onClick={() => setAttempt(r.kind === 'course' ? `/attempts/course/${r.id}` : `/teaching/quiz-attempts/student/${r.id}`)}>View answers</button>
            </li>))}</ul>)}
      </section>

      <section className="card p-4" aria-label="Student mastery profiles">
        <h2 className="mb-2 flex items-center gap-2 font-semibold"><Users size={16} />Student mastery profiles</h2>
        <div className="overflow-x-auto"><table className="w-full text-sm">
          <thead><tr className="text-left text-xs font-semibold text-slate-600 dark:text-slate-400"><th className="py-1">Student</th><th>Progress</th><th>Mastery</th><th>Weak concepts</th><th>Last active</th></tr></thead>
          <tbody>{students.length === 0 && <tr><td colSpan={5} className="py-4 text-center text-slate-500">No students enrolled in your courses yet.</td></tr>}
            {students.map((s) => <tr key={s.id} className="border-t border-slate-200 dark:border-slate-800"><td className="py-1.5"><button className="text-left text-link hover:underline" onClick={() => setStudent(s.id)}>{s.name}</button></td><td>{Math.round(s.progress_pct)}%</td><td>{pct(s.mastery)}</td><td className="text-xs">{s.weak_concepts.join(', ') || '—'}</td><td className="text-xs text-slate-500">{s.idle_days == null ? '—' : s.idle_days === 0 ? 'today' : `${s.idle_days}d ago`}</td></tr>)}</tbody></table></div>
      </section>
      {student && <StudentModal id={student} onClose={() => setStudent(null)} />}
      {attempt && <AttemptModal path={attempt} onClose={() => setAttempt(null)} />}
    </div>
  )
}
