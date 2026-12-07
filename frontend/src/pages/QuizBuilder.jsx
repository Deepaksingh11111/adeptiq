import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, CheckCircle2, Copy, Eye, EyeOff, Globe, ListChecks, Pencil, Plus, RefreshCw, Trash2 } from 'lucide-react'
import { api } from '../api'
import AttemptModal from '../components/AttemptModal'
import { useFetch } from '../components/hooks'
import { TYPE_LABEL } from '../components/QuizKit'
import { ErrorBox, Modal, Notice, Spinner, fmtDate } from '../components/ui'

const EMPTY = { qtype: 'mcq', prompt: '', options: ['', '', '', ''], correct_index: 0, explanation: '', topic: '', answersText: '', pairs: [{ left: '', right: '' }, { left: '', right: '' }, { left: '', right: '' }] }

/* ------------------------------------------------- add / edit one question */
function QuestionForm({ initial, onSave, onClose }) {
  const [q, setQ] = useState(initial
    ? { ...EMPTY, ...initial, options: initial.options?.length ? [...initial.options] : EMPTY.options, topic: initial.topic || '', answersText: (initial.answers || []).join('\n'), pairs: initial.pairs?.length ? initial.pairs.map((p) => ({ ...p })) : EMPTY.pairs }
    : EMPTY)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const setOpt = (i, v) => setQ({ ...q, options: q.options.map((o, k) => (k === i ? v : o)) })
  const dropOpt = (i) => setQ({ ...q, options: q.options.filter((_, k) => k !== i), correct_index: q.correct_index === i ? 0 : q.correct_index > i ? q.correct_index - 1 : q.correct_index })
  const setPair = (i, k, v) => setQ({ ...q, pairs: q.pairs.map((p, j) => (j === i ? { ...p, [k]: v } : p)) })
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try { await onSave(q) } catch (x) { setErr(x); setBusy(false) }
  }
  return (
    <Modal title={initial ? 'Edit question' : 'Add question'} onClose={onClose} wide>
      <form onSubmit={submit} className="space-y-3">
        <ErrorBox error={err} />
        {!initial && (
          <div><label className="label" htmlFor="qq-type">Question type</label>
            <select id="qq-type" className="w-full" value={q.qtype} onChange={(e) => setQ({ ...q, qtype: e.target.value })}>{Object.entries(TYPE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
        )}
        <div><label className="label" htmlFor="qq-prompt">{q.qtype === 'fill' ? 'Sentence (write _____ where the missing word goes)' : q.qtype === 'match' ? 'Instruction' : 'Question'}</label>
          <textarea id="qq-prompt" required rows={3} maxLength={1000} className="w-full" value={q.prompt} onChange={(e) => setQ({ ...q, prompt: e.target.value })} placeholder={q.qtype === 'fill' ? 'TCP is a _____ protocol.' : q.qtype === 'match' ? 'Match each protocol with its job.' : ''} /></div>
        {q.qtype === 'mcq' && (
          <fieldset>
            <legend className="label">Answer options (select the correct one)</legend>
            <div className="space-y-2">
              {q.options.map((o, i) => (
                <div key={i} className="flex items-center gap-2">
                  <input type="radio" name="correct" aria-label={`Option ${i + 1} is correct`} checked={q.correct_index === i} onChange={() => setQ({ ...q, correct_index: i })} />
                  <input required aria-label={`Option ${i + 1}`} maxLength={300} className="min-w-0 flex-1" value={o} onChange={(e) => setOpt(i, e.target.value)} placeholder={`Option ${i + 1}`} />
                  {q.options.length > 2 && <button type="button" className="btn-ghost px-2" aria-label={`Remove option ${i + 1}`} onClick={() => dropOpt(i)}><Trash2 size={14} /></button>}
                </div>))}
            </div>
            {q.options.length < 6 && <button type="button" className="mt-2 text-sm font-semibold text-link hover:underline" onClick={() => setQ({ ...q, options: [...q.options, ''] })}>+ Add another option</button>}
          </fieldset>
        )}
        {q.qtype === 'fill' && (
          <div><label className="label" htmlFor="qq-ans">Accepted answers (one per line)</label>
            <textarea id="qq-ans" required rows={3} maxLength={500} className="w-full" value={q.answersText} onChange={(e) => setQ({ ...q, answersText: e.target.value })} placeholder={'reliable\nconnection-oriented'} />
            <p className="mt-1 text-xs text-slate-500">Case and punctuation are ignored. List every wording you will accept.</p></div>
        )}
        {q.qtype === 'match' && (
          <fieldset>
            <legend className="label">Pairs (students see the right-hand side shuffled)</legend>
            <div className="space-y-2">
              {q.pairs.map((p, i) => (
                <div key={i} className="flex items-center gap-2">
                  <input required aria-label={`Left item ${i + 1}`} maxLength={120} className="min-w-0 flex-1" value={p.left} onChange={(e) => setPair(i, 'left', e.target.value)} placeholder="Item" />
                  <span aria-hidden="true">→</span>
                  <input required aria-label={`Matching item ${i + 1}`} maxLength={160} className="min-w-0 flex-1" value={p.right} onChange={(e) => setPair(i, 'right', e.target.value)} placeholder="Its match" />
                  {q.pairs.length > 2 && <button type="button" className="btn-ghost px-2" aria-label={`Remove pair ${i + 1}`} onClick={() => setQ({ ...q, pairs: q.pairs.filter((_, j) => j !== i) })}><Trash2 size={14} /></button>}
                </div>))}
            </div>
            {q.pairs.length < 6 && <button type="button" className="mt-2 text-sm font-semibold text-link hover:underline" onClick={() => setQ({ ...q, pairs: [...q.pairs, { left: '', right: '' }] })}>+ Add another pair</button>}
          </fieldset>
        )}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="sm:col-span-2"><label className="label" htmlFor="qq-exp">Explanation shown after the quiz (optional)</label><textarea id="qq-exp" rows={2} maxLength={1500} className="w-full" value={q.explanation} onChange={(e) => setQ({ ...q, explanation: e.target.value })} /></div>
          <div><label className="label" htmlFor="qq-topic">Topic (optional)</label><input id="qq-topic" maxLength={120} className="w-full" value={q.topic} onChange={(e) => setQ({ ...q, topic: e.target.value })} placeholder="e.g. Subnetting" /><p className="mt-1 text-xs text-slate-500">Used to show you weak topics.</p></div>
        </div>
        <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Save question'}</button></div>
      </form>
    </Modal>
  )
}

const questionBody = (q) => {
  const base = { prompt: q.prompt, explanation: q.explanation, topic: q.topic }
  if (q.qtype === 'fill') return { ...base, qtype: 'fill', answers: q.answersText.split('\n').map((x) => x.trim()).filter(Boolean) }
  if (q.qtype === 'match') return { ...base, qtype: 'match', pairs: q.pairs }
  return { ...base, qtype: 'mcq', options: q.options, correct_index: q.correct_index }
}

/* ------------------------------------------------------ generate panel */
function GeneratePanel({ qid, materials, room, onDone }) {
  const [f, setF] = useState({ topic: '', material_id: '', count: 6, difficulty: 'medium' })
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const [msg, setMsg] = useState(null)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const run = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null); setMsg(null)
    try {
      const r = await api.post(`/teaching/quizzes/${qid}/ai-generate`, { topic: f.topic, material_id: f.material_id || null, count: Number(f.count), difficulty: f.difficulty })
      setMsg(r.added ? `Added ${r.added} question${r.added === 1 ? '' : 's'} (a mix of multiple choice, fill in the blank and matching). Review them below before publishing.` : 'No new questions were added because they matched ones you already have. Try a different topic.')
      onDone(r.quiz)
    } catch (x) { setErr(x) } finally { setBusy(false) }
  }
  if (room <= 0) return null
  return (
    <form onSubmit={run} className="card space-y-3 p-4">
      <h2 className="flex items-center gap-2 font-semibold"><ListChecks size={16} />Generate more questions</h2>
      <ErrorBox error={err} />
      {msg && <Notice tone="ok">{msg}</Notice>}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div><label className="label" htmlFor="g-topic">Topic</label><input id="g-topic" className="w-full" maxLength={300} value={f.topic} onChange={set('topic')} placeholder="e.g. Subnetting" /></div>
        <div><label className="label" htmlFor="g-mat">Or base it on a study material</label>
          <select id="g-mat" className="w-full" value={f.material_id} onChange={set('material_id')}><option value="">None</option>{materials.map((m) => <option key={m.id} value={m.id}>{m.title}</option>)}</select></div>
        <div><label className="label" htmlFor="g-count">How many (max {Math.min(20, room)})</label><input id="g-count" type="number" min="1" max={Math.min(20, room)} className="w-full" value={f.count} onChange={set('count')} /></div>
        <div><label className="label" htmlFor="g-diff">Difficulty</label><select id="g-diff" className="w-full" value={f.difficulty} onChange={set('difficulty')}><option>easy</option><option>medium</option><option>hard</option></select></div>
      </div>
      <button className="btn-primary" disabled={busy}>{busy ? 'Generating…' : err ? 'Try again' : 'Generate questions'}</button>
    </form>
  )
}

/* ------------------------------------------------------- public sharing */
function PublicShare({ quiz, onChange }) {
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const [copied, setCopied] = useState(false)
  const url = quiz.public_path ? `${window.location.origin}${quiz.public_path}` : ''
  const call = async (body) => {
    setBusy(true); setErr(null)
    try { const r = await api.post(`/teaching/quizzes/${quiz.id}/public`, body); onChange(r.quiz) } catch (x) { setErr(x) } finally { setBusy(false) }
  }
  const copy = async () => { try { await navigator.clipboard.writeText(url); setCopied(true); setTimeout(() => setCopied(false), 2000) } catch { window.prompt('Copy this link', url) } }
  return (
    <section className="card space-y-3 p-4" aria-label="Public sharing">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><h2 className="flex items-center gap-2 font-semibold"><Globe size={16} />Publish Publicly</h2>
          <p className="text-sm text-slate-600 dark:text-slate-400">Anyone with the link can enter their name and take this quiz. No account or enrolment needed.</p></div>
        <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold">
          <span>{quiz.is_public ? 'On' : 'Off'}</span>
          <input type="checkbox" role="switch" aria-label="Publish publicly" className="h-5 w-9 cursor-pointer" checked={!!quiz.is_public} disabled={busy || (!quiz.is_public && quiz.questions.length === 0)} onChange={(e) => call({ enabled: e.target.checked })} />
        </label>
      </div>
      <ErrorBox error={err} />
      {!quiz.is_public && quiz.questions.length === 0 && <p className="text-sm text-slate-500">Add at least one question to share it.</p>}
      {quiz.is_public && url && (
        <div className="space-y-2">
          <div className="flex flex-col gap-2 sm:flex-row"><input readOnly aria-label="Public quiz link" className="min-w-0 flex-1 font-mono text-sm" value={url} onFocus={(e) => e.target.select()} />
            <button className="btn-primary" onClick={copy}><Copy size={15} />{copied ? 'Copied' : 'Copy link'}</button></div>
          <div className="flex flex-wrap items-center gap-3 text-sm"><a className="font-semibold text-link hover:underline" href={url} target="_blank" rel="noreferrer">Open the public page</a>
            <button className="inline-flex items-center gap-1 text-slate-600 hover:text-link dark:text-slate-400" disabled={busy} onClick={() => window.confirm('Create a new link? The current link will stop working.') && call({ enabled: true, rotate: true })}><RefreshCw size={13} />New link (old one stops working)</button></div>
          <p className="text-xs text-slate-500">Public takers appear under Results below, with their score, answers and weak topics.</p>
        </div>
      )}
    </section>
  )
}

/* ------------------------------------------------------------------ results */
function Results({ qid, refreshKey }) {
  const { data, loading, error } = useFetch(`/teaching/quizzes/${qid}/results?k=${refreshKey}`)
  const [open, setOpen] = useState(null)
  if (loading && !data) return <Spinner />
  const s = data?.summary
  return (
    <section className="card space-y-4 p-4">
      <div>
        <h2 className="mb-1 font-semibold">Results</h2>
        <ErrorBox error={error} />
        {s && <p className="text-sm text-slate-600 dark:text-slate-400">{s.attempted} of {s.students} students have attempted this quiz{s.average_best_score != null ? ` · average best score ${s.average_best_score}%` : ''}{s.public_attempts ? ` · ${s.public_attempts} public attempt${s.public_attempts === 1 ? '' : 's'}` : ''}.</p>}
      </div>
      {data?.weak_topics.length > 0 && <div><h3 className="mb-1 text-sm font-semibold">Weak topics</h3><div className="flex flex-wrap gap-2">{data.weak_topics.map((w) => <span key={w.topic} className="chip bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200">{w.topic} · {w.pct}%</span>)}</div></div>}
      {data?.results.length === 0 ? <p className="text-sm text-slate-500">No students in this class yet.</p> : (
        <div className="overflow-x-auto"><table className="w-full text-left text-sm">
          <thead><tr className="text-slate-500"><th className="py-1 pr-3">Student</th><th className="pr-3">Attempts</th><th className="pr-3">Best</th><th className="pr-3">Latest</th><th>Latest answers</th></tr></thead>
          <tbody>{data?.results.map((r) => <tr key={r.student_id} className="border-t border-slate-200 dark:border-slate-700"><td className="py-2 pr-3">{r.name}<div className="text-xs text-slate-500">{r.email}</div></td><td className="pr-3">{r.attempts}</td><td className="pr-3">{r.best_score != null ? `${Math.round(r.best_score)}%` : 'Not attempted'}</td><td className="pr-3">{r.last_score != null ? `${Math.round(r.last_score)}%` : '—'}{r.weak_topics.length > 0 && <div className="text-xs text-amber-700 dark:text-amber-300">Weak: {r.weak_topics.join(', ')}</div>}</td>
            <td>{r.last_attempt_id ? <button className="text-link underline" onClick={() => setOpen(`/teaching/quiz-attempts/student/${r.last_attempt_id}`)}>View answers</button> : '—'}</td></tr>)}</tbody>
        </table></div>)}
      {data?.public.length > 0 && (
        <div><h3 className="mb-1 text-sm font-semibold">Public link takers</h3>
          <div className="overflow-x-auto"><table className="w-full text-left text-sm">
            <thead><tr className="text-slate-500"><th className="py-1 pr-3">Name</th><th className="pr-3">Details</th><th className="pr-3">Score</th><th className="pr-3">When</th><th>Answers</th></tr></thead>
            <tbody>{data.public.map((p) => <tr key={p.id} className="border-t border-slate-200 dark:border-slate-700"><td className="py-2 pr-3">{p.name}</td><td className="pr-3 text-xs text-slate-500">{[p.details.email, p.details.roll_no && `ID ${p.details.roll_no}`].filter(Boolean).join(' · ') || '—'}</td><td className="pr-3 font-semibold">{Math.round(p.score_pct)}% <span className="font-normal text-slate-500">({p.correct}/{p.total})</span></td><td className="pr-3 text-xs text-slate-500">{fmtDate(p.submitted_at)}</td><td><button className="text-link underline" onClick={() => setOpen(`/teaching/quiz-attempts/public/${p.id}`)}>View answers</button></td></tr>)}</tbody>
          </table></div></div>)}
      {data?.questions.length > 0 && (
        <div><h3 className="mb-1 text-sm font-semibold">Hardest questions</h3>
          <ul className="space-y-1 text-sm">{data.questions.slice(0, 5).map((x) => <li key={x.question_id} className="flex justify-between gap-3"><span className="min-w-0 truncate">{x.prompt}</span><span className="shrink-0 font-semibold">{x.pct_correct}% correct</span></li>)}</ul></div>)}
      {open && <AttemptModal path={open} onClose={() => setOpen(null)} />}
    </section>
  )
}

function QuestionView({ q }) {
  const good = 'font-semibold text-emerald-700 dark:text-emerald-400'
  if (q.qtype === 'fill') return <p className="mt-2 text-sm">Accepted: <span className={good}>{q.answers.join(' · ')}</span></p>
  if (q.qtype === 'match') return <ul className="mt-2 space-y-1 text-sm">{q.pairs.map((p, i) => <li key={i}>{p.left} <span aria-hidden="true">→</span> <span className={good}>{p.right}</span></li>)}</ul>
  return <ul className="mt-2 space-y-1 text-sm">{q.options.map((o, i) => <li key={i} className={`flex items-center gap-2 ${i === q.correct_index ? good : ''}`}>{i === q.correct_index ? <CheckCircle2 size={14} aria-label="Correct answer" /> : <span className="w-3.5" />}{o}</li>)}</ul>
}

/* --------------------------------------------------------------------- page */
export default function QuizBuilder() {
  const { qid } = useParams()
  const nav = useNavigate()
  const { data, loading, error } = useFetch(`/teaching/quizzes/${qid}`)
  const [quiz, setQuiz] = useState(null)
  const [edit, setEdit] = useState(null)       // null | 'new' | question
  const [err, setErr] = useState(null)
  const [meta, setMeta] = useState({ title: '', time_limit_min: '' })
  const [saved, setSaved] = useState(false)
  const [key, setKey] = useState(0)
  useEffect(() => { if (data) { setQuiz(data.quiz); setMeta({ title: data.quiz.title, time_limit_min: data.quiz.time_limit_min || '' }) } }, [data])
  if (loading && !quiz) return <Spinner />
  if (error && !quiz) return <div className="space-y-3"><ErrorBox error={error} /><Link to="/teaching" className="btn-ghost">Back to my classes</Link></div>
  if (!quiz) return null

  const back = quiz.assignment_id ? `/teaching/${quiz.assignment_id}` : '/teaching'
  const reload = async () => { const r = await api.get(`/teaching/quizzes/${qid}`); setQuiz(r.quiz); setKey((k) => k + 1) }
  const guard = async (fn) => { setErr(null); try { await fn() } catch (x) { setErr(x) } }
  const saveMeta = () => guard(async () => { const r = await api.patch(`/teaching/quizzes/${qid}`, { title: meta.title, time_limit_min: meta.time_limit_min || null }); setQuiz({ ...quiz, ...r.quiz, questions: quiz.questions }); setSaved(true); setTimeout(() => setSaved(false), 2000) })
  const publish = (want) => guard(async () => { await api.post(`/teaching/quizzes/${qid}/publish`, { published: want }); await reload() })
  const saveQuestion = async (q) => {
    const body = questionBody(q)
    if (edit === 'new') await api.post(`/teaching/quizzes/${qid}/questions`, body); else await api.patch(`/teaching/quiz-questions/${edit.id}`, body)
    setEdit(null); await reload()
  }
  const dropQuestion = (q) => window.confirm('Delete this question?') && guard(async () => { await api.del(`/teaching/quiz-questions/${q.id}`); await reload() })
  const dropQuiz = () => window.confirm(`Delete "${quiz.title}" and all attempts? This cannot be undone.`) && guard(async () => { await api.del(`/teaching/quizzes/${qid}`); nav(back) })

  const dirty = meta.title !== quiz.title || String(meta.time_limit_min || '') !== String(quiz.time_limit_min || '')
  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <Link to={back} className="inline-flex items-center gap-1 text-sm font-semibold text-link hover:underline"><ArrowLeft size={14} />{quiz.subject || 'Back'}</Link>
      <ErrorBox error={err} />
      <div className="card space-y-3 p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
          <div className="sm:col-span-3"><label className="label" htmlFor="b-title">Quiz title</label><input id="b-title" className="w-full" maxLength={200} value={meta.title} onChange={(e) => setMeta({ ...meta, title: e.target.value })} /></div>
          <div><label className="label" htmlFor="b-time">Time limit (min)</label><input id="b-time" type="number" min="1" max="300" className="w-full" placeholder="None" value={meta.time_limit_min} onChange={(e) => setMeta({ ...meta, time_limit_min: e.target.value })} /></div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button className="btn-ghost" disabled={!dirty || !meta.title.trim()} onClick={saveMeta}>Save details</button>
          {saved && <span className="flex items-center gap-1 text-sm text-emerald-700 dark:text-emerald-400"><CheckCircle2 size={14} />Saved</span>}
          <span className="flex-1" />
          <span className={`chip ${quiz.is_published ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200' : 'bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200'}`}>{quiz.is_published ? 'Published: visible to students' : 'Draft: hidden from students'}</span>
          {quiz.is_published ? <button className="btn-ghost" onClick={() => publish(false)}><EyeOff size={15} />Unpublish</button> : <button className="btn-primary" disabled={quiz.questions.length === 0} onClick={() => publish(true)}><Eye size={15} />Publish</button>}
          <button className="btn-ghost px-2" aria-label="Delete quiz" onClick={dropQuiz}><Trash2 size={15} /></button>
        </div>
        {!quiz.is_published && quiz.questions.length === 0 && <p className="text-sm text-slate-500">Add at least one question to publish.</p>}
      </div>

      <PublicShare quiz={quiz} onChange={(qz) => setQuiz({ ...quiz, ...qz, questions: quiz.questions })} />

      <div className="flex items-center justify-between gap-2"><h2 className="text-lg font-semibold">Questions ({quiz.questions.length})</h2>
        <button className="btn-primary" onClick={() => setEdit('new')} disabled={quiz.questions.length >= 50}><Plus size={15} />Add question</button></div>
      {quiz.questions.length === 0 && <div className="card p-6 text-sm text-slate-600 dark:text-slate-400">No questions yet. Add one yourself or generate some below.</div>}
      <ol className="space-y-3">
        {quiz.questions.map((q, n) => (
          <li key={q.id} className="card p-4">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0"><div className="mb-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">Question {n + 1}<span className="chip bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200">{TYPE_LABEL[q.qtype]}</span>{q.topic && <span className="chip bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-200">{q.topic}</span>}</div>
                <div className="font-medium">{q.prompt}</div></div>
              <div className="flex shrink-0 gap-1"><button className="btn-ghost px-2" aria-label="Edit question" onClick={() => setEdit(q)}><Pencil size={14} /></button><button className="btn-ghost px-2" aria-label="Delete question" onClick={() => dropQuestion(q)}><Trash2 size={14} /></button></div>
            </div>
            <QuestionView q={q} />
            {q.explanation && <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">{q.explanation}</p>}
          </li>))}
      </ol>

      <GeneratePanel qid={qid} materials={quiz.materials || []} room={50 - quiz.questions.length} onDone={(qz) => { setQuiz({ ...quiz, ...qz }); setKey((k) => k + 1); reload() }} />
      <Results qid={qid} refreshKey={key} />
      {edit && <QuestionForm initial={edit === 'new' ? null : edit} onSave={saveQuestion} onClose={() => setEdit(null)} />}
    </div>
  )
}
