import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Lightbulb, RotateCcw, Rocket, Wrench } from 'lucide-react'
import { api } from '../api'
import { ErrorBox, Notice, Spinner, pct } from '../components/ui'
import { DownloadResult, QuestionInput, ReviewItem, ScoreCard, TYPE_LABEL, WeakTopics, hasAnyAnswer, isAnswered, prettyTag } from '../components/QuizKit'

// Keyed by the quiz id so a retry (a new quiz id) always starts from a completely clean state.
export default function QuizPage() {
  const { aid } = useParams()
  return <QuizRunner key={aid} aid={aid} />
}

function QuizRunner({ aid }) {
  const nav = useNavigate()
  const [quiz, setQuiz] = useState(null)
  const [err, setErr] = useState(null)
  const [i, setI] = useState(0)
  const [answers, setAnswers] = useState({})     // question_id -> answer (number | text | number[])
  const [spent, setSpent] = useState({})         // question_id -> seconds
  const [hint, setHint] = useState({})
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [retrying, setRetrying] = useState(false)
  const [confirmGaps, setConfirmGaps] = useState(false)
  const started = useRef(Date.now())

  useEffect(() => {
    api.get(`/assessments/${aid}/start`).then((r) => { setQuiz(r); started.current = Date.now() }).catch(setErr)
  }, [aid])

  if (err && !quiz) return <div className="mx-auto max-w-xl"><ErrorBox error={err} /><button className="btn-ghost" onClick={() => nav(-1)}>Go back</button></div>
  if (!quiz) return <Spinner label="Preparing your quiz…" />
  const qs = quiz.questions
  const q = qs[i]
  const course = quiz.assessment.course_id

  const flush = () => { const s = (Date.now() - started.current) / 1000; started.current = Date.now(); return { ...spent, [q.id]: (spent[q.id] || 0) + s } }
  const go = (n) => { setSpent(flush()); setI(n) }
  const setAnswer = (v) => { setAnswers((a) => ({ ...a, [q.id]: v })); setConfirmGaps(false) }

  const submit = async () => {
    setBusy(true); setErr(null)
    try {
      const t = flush()
      const payload = qs.filter((x) => hasAnyAnswer(x, answers[x.id])).map((x) => ({ question_id: x.id, answer: answers[x.id], time_s: Math.round((t[x.id] || 0) * 10) / 10, used_hint: !!hint[x.id] }))
      setResult(await api.post(`/assessments/${aid}/submit`, { answers: payload }))
      window.scrollTo?.({ top: 0 })
    } catch (x) { setErr(x) } finally { setBusy(false) }
  }

  const retry = async () => {
    setRetrying(true); setErr(null)
    try { const r = await api.post(`/attempts/${result.attempt_id}/retry`); nav(`/quiz/${r.assessment_id}`, { replace: true }) }
    catch (x) { setErr(x); setRetrying(false) }
  }

  if (result) {
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        <ScoreCard title={quiz.assessment.title} score={result.score_pct} correct={result.correct} total={result.total} />
        <ErrorBox error={err} />
        {result.actions.map((a, k) => <Notice key={k} tone={a.type === 'fast_track' ? 'ok' : 'warn'}><span className="flex items-center gap-2">{a.type === 'fast_track' ? <Rocket size={16} /> : <Wrench size={16} />}{a.message} <Link className="font-semibold underline" to={`/courses/${course}`}>View course</Link></span></Notice>)}
        <WeakTopics items={result.weak_topics} />
        {Object.keys(result.mastery).length > 0 && (
          <div className="card p-4"><h2 className="mb-2 font-semibold">Updated mastery</h2>
            <ul className="grid grid-cols-1 gap-1 text-sm sm:grid-cols-2">{Object.entries(result.mastery).map(([t, m]) => <li key={t} className="flex justify-between"><span>{prettyTag(t)}</span><span className="font-semibold">{pct(m)}</span></li>)}</ul></div>
        )}
        <div className="flex flex-wrap items-start gap-2">
          <button className="btn-primary" disabled={retrying} onClick={retry}><RotateCcw size={15} className={retrying ? 'animate-spin' : ''} />{retrying ? 'Preparing new questions…' : 'Retry'}</button>
          <DownloadResult path={`/attempts/course/${result.attempt_id}/report`} />
          <Link className="btn-ghost" to={`/courses/${course}`}>Back to course</Link>
          <Link className="btn-ghost" to="/quiz-history">Quiz history</Link>
        </div>
        <p className="text-xs text-slate-500">Retry builds a fresh set of questions aimed at the concepts you missed. This result is saved in your Quiz History.</p>
        <div className="space-y-3">{result.details.map((d, k) => <ReviewItem key={d.question_id} d={d} n={k + 1} />)}</div>
      </div>
    )
  }

  const answered = qs.filter((x) => isAnswered(x, answers[x.id])).length
  const gaps = qs.length - answered
  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <div className="flex items-center justify-between text-sm text-slate-500"><span>{quiz.assessment.title}</span><span>Question {i + 1} of {qs.length}</span></div>
      <div className="h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700"><div className="h-full bg-brand-600 transition-all" style={{ width: `${(answered / qs.length) * 100}%` }} /></div>
      <ErrorBox error={err} />
      <div className="card p-5">
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <span className="chip bg-brand-50 text-brand-700 dark:bg-slate-800 dark:text-slate-200">{TYPE_LABEL[q.qtype]}</span>
          {q.difficulty && <span className="chip bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200">{q.difficulty}</span>}
          {q.concept_tag && <span className="text-xs text-slate-500">{prettyTag(q.concept_tag)}</span>}
        </div>
        <QuestionInput q={q} value={answers[q.id]} onChange={setAnswer} />
        {q.hint && (hint[q.id] ? <p className="mt-3 flex items-center gap-2 rounded bg-amber-50 p-2 text-sm text-amber-900 dark:bg-amber-950 dark:text-amber-200"><Lightbulb size={14} />{q.hint}</p>
          : <button className="mt-3 text-sm text-slate-500 hover:text-link" onClick={() => setHint({ ...hint, [q.id]: true })}><Lightbulb size={13} className="mr-1 inline" />Show hint (counts toward mastery)</button>)}
      </div>
      <div className="flex flex-wrap gap-1.5" aria-label="Question navigator">
        {qs.map((x, k) => <button key={x.id} onClick={() => go(k)} aria-label={`Go to question ${k + 1}`} className={`h-8 w-8 rounded text-xs font-semibold ${k === i ? 'bg-brand-600 text-white' : isAnswered(x, answers[x.id]) ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200' : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'}`}>{k + 1}</button>)}
      </div>
      <div className="flex items-center justify-between">
        <button className="btn-ghost" disabled={i === 0} onClick={() => go(i - 1)}>Previous</button>
        {i < qs.length - 1 ? <button className="btn-primary" onClick={() => go(i + 1)}>Next</button>
          : confirmGaps && gaps > 0
            ? <button className="btn-primary" disabled={busy} onClick={submit}>{busy ? 'Grading…' : `Submit anyway (${gaps} unanswered)`}</button>
            : <button className="btn-primary" disabled={busy || qs.every((x) => !hasAnyAnswer(x, answers[x.id]))} onClick={() => (gaps > 0 ? setConfirmGaps(true) : submit())}>{busy ? 'Grading…' : `Submit (${answered}/${qs.length})`}</button>}
      </div>
      {confirmGaps && gaps > 0 && <Notice tone="warn">{gaps} question{gaps > 1 ? 's are' : ' is'} unanswered and will count as incorrect. Use the numbers above to go back, or submit anyway.</Notice>}
    </div>
  )
}
