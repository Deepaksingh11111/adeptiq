import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../api'
import Logo from '../components/Logo'
import QuizTaker from '../components/QuizTaker'
import { DownloadResult, ReviewItem, ScoreCard, WeakTopics } from '../components/QuizKit'
import { ErrorBox, Notice, Spinner } from '../components/ui'

/** A teacher's quiz opened from a shared link. No account or enrolment: just enter your name. */
export default function PublicQuiz() {
  const { token } = useParams()
  const [info, setInfo] = useState(null)
  const [err, setErr] = useState(null)
  const [form, setForm] = useState({ name: '', email: '', roll_no: '' })
  const [run, setRun] = useState(null)            // { questions } once started
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => { api.get(`/public/quizzes/${token}`).then((r) => setInfo(r.quiz)).catch(setErr) }, [token])

  const start = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try { const r = await api.post(`/public/quizzes/${token}/start`, { name: form.name }); setRun(r) } catch (x) { setErr(x) } finally { setBusy(false) }
  }
  const shell = (children) => (
    <div className="min-h-screen bg-slate-50 px-4 py-8 dark:bg-slate-950">
      <div className="mx-auto mb-6 flex max-w-3xl items-center gap-2"><Logo /></div>
      {children}
    </div>
  )

  if (err && !info) return shell(<div className="mx-auto max-w-md"><div className="card p-6 text-center"><h1 className="mb-1 text-lg font-semibold">Quiz not available</h1><p className="text-sm text-slate-600 dark:text-slate-400">{err.message}</p></div></div>)
  if (!info) return shell(<Spinner />)

  if (result) {
    const r = result.data
    return shell(
      <div className="mx-auto max-w-3xl space-y-4">
        {result.auto && <Notice tone="warn">Time was up, so your quiz was submitted automatically.</Notice>}
        <ScoreCard title={info.title} subtitle={`Result for ${form.name}`} score={r.score_pct} correct={r.correct} total={r.total} />
        <WeakTopics items={r.weak_topics} />
        <div className="flex flex-wrap items-start gap-2">
          <DownloadResult className="btn-primary" path={`/public/results/${r.result_token}/report`} />
          <button className="btn-ghost" onClick={() => { setResult(null); setRun(null) }}>Try again</button>
        </div>
        <p className="text-xs text-slate-500">Your result was shared with the teacher who published this quiz. Download your report now: it is not saved to an account.</p>
        <div className="space-y-3">{r.details.map((d, k) => <ReviewItem key={d.question_id} d={d} n={k + 1} />)}</div>
      </div>)
  }

  if (run) {
    return shell(
      <QuizTaker title={info.title} description={info.description} questions={run.questions} timeLimitMin={info.time_limit_min}
        submitFn={(answers, time_s) => api.post(`/public/quizzes/${token}/submit`, { name: form.name, details: { email: form.email, roll_no: form.roll_no }, answers, time_s })}
        onResult={(data, auto) => setResult({ data, auto })} />)
  }

  return shell(
    <form onSubmit={start} className="card mx-auto max-w-md space-y-4 p-6">
      <div>
        <h1 className="text-xl font-semibold">{info.title}</h1>
        <p className="text-sm text-slate-500">{[info.subject, info.teacher && `by ${info.teacher}`].filter(Boolean).join(' · ')}</p>
        {info.description && <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">{info.description}</p>}
        <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">{info.question_count} questions{info.time_limit_min ? ` · ${info.time_limit_min} minutes` : ''}. No account needed.</p>
      </div>
      <ErrorBox error={err} />
      <div><label className="label" htmlFor="pn">Your name</label><input id="pn" required minLength={2} maxLength={80} className="w-full" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} autoComplete="name" /></div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div><label className="label" htmlFor="pe">Email (optional)</label><input id="pe" type="email" className="w-full" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} autoComplete="email" /></div>
        <div><label className="label" htmlFor="pr">Roll no. / ID (optional)</label><input id="pr" maxLength={60} className="w-full" value={form.roll_no} onChange={(e) => setForm({ ...form, roll_no: e.target.value })} /></div>
      </div>
      <button className="btn-primary w-full" disabled={busy || form.name.trim().length < 2}>{busy ? 'Starting…' : 'Start quiz'}</button>
    </form>)
}
