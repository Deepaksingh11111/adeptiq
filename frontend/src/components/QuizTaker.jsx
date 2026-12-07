import { useCallback, useEffect, useRef, useState } from 'react'
import { Clock } from 'lucide-react'
import { ErrorBox, Notice } from './ui'
import { QuestionInput, TYPE_LABEL, hasAnyAnswer, isAnswered, prettyTag } from './QuizKit'

const mmss = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`

/**
 * Takes a fixed set of questions (teacher quizzes and public quizzes): navigator, optional countdown, auto-submit at 0.
 * `submitFn(answersPayload, seconds)` must return the server result; it is passed to `onResult(result, auto)`.
 */
export default function QuizTaker({ title, description, questions: qs, timeLimitMin, submitFn, onResult }) {
  const [i, setI] = useState(0)
  const [answers, setAnswers] = useState({})
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const [left, setLeft] = useState(timeLimitMin ? timeLimitMin * 60 : null)
  const [confirmGaps, setConfirmGaps] = useState(false)
  const t0 = useRef(Date.now())
  const sent = useRef(false)

  const submit = useCallback(async (auto = false) => {
    if (sent.current) return
    sent.current = true; setBusy(true); setErr(null)
    try {
      const payload = qs.filter((x) => hasAnyAnswer(x, answers[x.id])).map((x) => ({ question_id: x.id, answer: answers[x.id] }))
      onResult(await submitFn(payload, Math.round((Date.now() - t0.current) / 1000)), auto)
    } catch (x) { sent.current = false; setErr(x) } finally { setBusy(false) }
  }, [answers, qs, submitFn, onResult])

  const submitRef = useRef(submit)
  useEffect(() => { submitRef.current = submit }, [submit])
  useEffect(() => {
    if (left == null) return undefined
    if (left <= 0) { submitRef.current(true); return undefined }
    const t = setTimeout(() => setLeft((s) => s - 1), 1000)
    return () => clearTimeout(t)
  }, [left])

  const q = qs[i]
  const answered = qs.filter((x) => isAnswered(x, answers[x.id])).length
  const gaps = qs.length - answered
  const set = (v) => { setAnswers((a) => ({ ...a, [q.id]: v })); setConfirmGaps(false) }
  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <div className="flex items-center justify-between gap-3 text-sm text-slate-500">
        <span className="truncate">{title}</span>
        <span className="flex shrink-0 items-center gap-3">
          {left != null && <span className={`flex items-center gap-1 font-semibold ${left <= 60 ? 'text-red-600' : ''}`} role="timer" aria-label={`Time left ${mmss(Math.max(left, 0))}`}><Clock size={14} />{mmss(Math.max(left, 0))}</span>}
          <span>Question {i + 1} of {qs.length}</span>
        </span>
      </div>
      {description && i === 0 && <p className="text-sm text-slate-600 dark:text-slate-400">{description}</p>}
      <div className="h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700"><div className="h-full bg-brand-600 transition-all" style={{ width: `${(answered / qs.length) * 100}%` }} /></div>
      <ErrorBox error={err} />
      <div className="card p-5">
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <span className="chip bg-brand-50 text-brand-700 dark:bg-slate-800 dark:text-slate-200">{TYPE_LABEL[q.qtype]}</span>
          {q.concept_tag && <span className="text-xs text-slate-500">{prettyTag(q.concept_tag)}</span>}
        </div>
        <QuestionInput q={q} value={answers[q.id]} onChange={set} />
      </div>
      <div className="flex flex-wrap gap-1.5" aria-label="Question navigator">
        {qs.map((x, k) => <button key={x.id} onClick={() => setI(k)} aria-label={`Go to question ${k + 1}`} className={`h-8 w-8 rounded text-xs font-semibold ${k === i ? 'bg-brand-600 text-white' : isAnswered(x, answers[x.id]) ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200' : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'}`}>{k + 1}</button>)}
      </div>
      <div className="flex items-center justify-between">
        <button className="btn-ghost" disabled={i === 0} onClick={() => setI(i - 1)}>Previous</button>
        {i < qs.length - 1 && left !== 0 ? <button className="btn-primary" onClick={() => setI(i + 1)}>Next</button>
          : <button className="btn-primary" disabled={busy} onClick={() => (gaps > 0 && !confirmGaps ? setConfirmGaps(true) : submit(false))}>
            {busy ? 'Submitting…' : confirmGaps && gaps > 0 ? `Submit anyway (${gaps} unanswered)` : `Submit (${answered}/${qs.length})`}</button>}
      </div>
      {confirmGaps && gaps > 0 && <Notice tone="warn">{gaps} question{gaps > 1 ? 's are' : ' is'} unanswered and will count as incorrect. Use the numbers above to go back, or submit anyway.</Notice>}
    </div>
  )
}
