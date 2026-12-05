import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { CheckCircle2, Lightbulb, Rocket, Wrench, XCircle } from 'lucide-react'
import { api } from '../api'
import { ErrorBox, Notice, Spinner, pct } from '../components/ui'

export default function QuizPage() {
  const { aid } = useParams()
  const nav = useNavigate()
  const [quiz, setQuiz] = useState(null)
  const [err, setErr] = useState(null)
  const [i, setI] = useState(0)
  const [answers, setAnswers] = useState({})   // question_id -> {chosen_index, time_s, used_hint}
  const [hint, setHint] = useState({})
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const started = useRef(Date.now())

  useEffect(() => {
    api.get(`/assessments/${aid}/start`).then((r) => { setQuiz(r); started.current = Date.now() }).catch(setErr)
  }, [aid])

  if (err && !quiz) return <div className="mx-auto max-w-xl"><ErrorBox error={err} /><button className="btn-ghost" onClick={() => nav(-1)}>Go back</button></div>
  if (!quiz) return <Spinner label="Preparing your adaptive quiz…" />
  const qs = quiz.questions
  const q = qs[i]

  const choose = (idx) => {
    const spent = (Date.now() - started.current) / 1000
    setAnswers((a) => ({ ...a, [q.id]: { chosen_index: idx, time_s: Math.round(((a[q.id]?.time_s || 0) + (a[q.id] ? 0 : spent)) * 10) / 10, used_hint: !!hint[q.id] } }))
  }
  const go = (n) => { setI(n); started.current = Date.now() }
  const submit = async () => {
    setBusy(true); setErr(null)
    try {
      const payload = qs.filter((x) => answers[x.id]).map((x) => ({ question_id: x.id, ...answers[x.id], used_hint: !!hint[x.id] }))
      setResult(await api.post(`/assessments/${aid}/submit`, { answers: payload }))
    } catch (x) { setErr(x) } finally { setBusy(false) }
  }

  if (result) {
    const byId = Object.fromEntries(result.details.map((d) => [d.question_id, d]))
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        <div className="card p-6 text-center">
          <div className="text-sm text-slate-500">{quiz.assessment.title}</div>
          <div className={`my-2 text-5xl font-semibold ${result.score_pct >= 85 ? 'text-emerald-600' : result.score_pct >= 60 ? 'text-amber-500' : 'text-red-600'}`}>{Math.round(result.score_pct)}%</div>
          <div className="text-slate-600 dark:text-slate-400">{result.correct} of {result.total} correct</div>
        </div>
        {result.actions.map((a, k) => <Notice key={k} tone={a.type === 'fast_track' ? 'ok' : 'warn'}><span className="flex items-center gap-2">{a.type === 'fast_track' ? <Rocket size={16} /> : <Wrench size={16} />}{a.message} <Link className="font-semibold underline" to={`/courses/${quiz.assessment.course_id}`}>View course</Link></span></Notice>)}
        <div className="card p-4"><h2 className="mb-2 font-semibold">Updated mastery</h2>
          <ul className="grid grid-cols-1 gap-1 text-sm sm:grid-cols-2">{Object.entries(result.mastery).map(([t, m]) => <li key={t} className="flex justify-between"><span>{t.replace(/_/g, ' ')}</span><span className="font-semibold">{pct(m)}</span></li>)}</ul></div>
        <div className="space-y-3">
          {qs.filter((x) => byId[x.id]).map((x) => { const d = byId[x.id]; return (
            <div key={x.id} className="card p-4">
              <div className="mb-2 flex items-start gap-2">{d.correct ? <CheckCircle2 className="mt-0.5 shrink-0 text-emerald-600" size={18} /> : <XCircle className="mt-0.5 shrink-0 text-red-600" size={18} />}<div className="font-medium">{x.prompt}</div></div>
              <ul className="ml-6 space-y-1 text-sm">{x.options.map((o, k) => <li key={k} className={k === d.correct_index ? 'font-semibold text-emerald-700 dark:text-emerald-400' : k === answers[x.id]?.chosen_index ? 'text-red-600 line-through' : ''}>{o}</li>)}</ul>
              {d.explanation && <p className="ml-6 mt-2 text-sm text-slate-600 dark:text-slate-400">{d.explanation}</p>}
            </div>) })}
        </div>
        <div className="flex gap-2"><Link className="btn-primary" to={`/courses/${quiz.assessment.course_id}`}>Back to course</Link><Link className="btn-ghost" to="/dashboard">Dashboard</Link></div>
      </div>
    )
  }

  const answered = Object.keys(answers).length
  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <div className="flex items-center justify-between text-sm text-slate-500"><span>{quiz.assessment.title}</span><span>Question {i + 1} of {qs.length}</span></div>
      <div className="h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700"><div className="h-full bg-brand-600 transition-all" style={{ width: `${(answered / qs.length) * 100}%` }} /></div>
      <ErrorBox error={err} />
      <div className="card p-5">
        <div className="mb-1 flex items-center gap-2"><span className="chip bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200">{q.difficulty}</span><span className="text-xs text-slate-500">{q.concept_tag.replace(/_/g, ' ')}</span></div>
        <h2 className="mb-4 text-lg font-semibold">{q.prompt}</h2>
        <div role="radiogroup" aria-label="Answer options" className="space-y-2">
          {q.options.map((o, k) => (
            <label key={k} className={`flex cursor-pointer items-center gap-3 rounded-lg border p-3 text-sm transition ${answers[q.id]?.chosen_index === k ? 'border-brand-600 bg-brand-50' : 'border-slate-200 hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800'}`}>
              <input type="radio" name={`q${q.id}`} className="accent-brand-600" checked={answers[q.id]?.chosen_index === k} onChange={() => choose(k)} />{o}
            </label>
          ))}
        </div>
        {q.hint && (hint[q.id] ? <p className="mt-3 flex items-center gap-2 rounded bg-amber-50 p-2 text-sm text-amber-900 dark:bg-amber-950 dark:text-amber-200"><Lightbulb size={14} />{q.hint}</p>
          : <button className="mt-3 text-sm text-slate-500 hover:text-link" onClick={() => { setHint({ ...hint, [q.id]: true }); setAnswers((a) => a[q.id] ? { ...a, [q.id]: { ...a[q.id], used_hint: true } } : a) }}><Lightbulb size={13} className="mr-1 inline" />Show hint (counts toward mastery)</button>)}
      </div>
      <div className="flex items-center justify-between">
        <button className="btn-ghost" disabled={i === 0} onClick={() => go(i - 1)}>Previous</button>
        {i < qs.length - 1 ? <button className="btn-primary" onClick={() => go(i + 1)}>Next</button>
          : <button className="btn-primary" disabled={busy || answered === 0} onClick={submit}>{busy ? 'Grading…' : `Submit (${answered}/${qs.length})`}</button>}
      </div>
    </div>
  )
}
