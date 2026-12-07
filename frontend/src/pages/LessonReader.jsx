import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Check, Pencil, Target } from 'lucide-react'
import { api } from '../api'
import { useFetch } from '../components/hooks'
import Markdown from '../components/Markdown'
import { ErrorBox, Notice, Spinner, pct } from '../components/ui'
import { useAuth } from '../context/AuthContext'

function Flashcards({ cards }) {
  const [i, setI] = useState(0)
  const [flip, setFlip] = useState(false)
  if (!cards?.length) return <p className="text-sm text-slate-500">No flashcards for this lesson.</p>
  const c = cards[i]
  return (
    <div className="mx-auto max-w-md text-center">
      <button onClick={() => setFlip(!flip)} aria-label="Flip card" className="card flex h-48 w-full items-center justify-center p-6 text-lg font-medium hover:shadow-md">{flip ? c.back : c.front}</button>
      <div className="mt-3 flex items-center justify-center gap-3 text-sm"><button className="btn-ghost" disabled={i === 0} onClick={() => { setI(i - 1); setFlip(false) }}>Prev</button><span>{i + 1} / {cards.length}</span><button className="btn-ghost" disabled={i === cards.length - 1} onClick={() => { setI(i + 1); setFlip(false) }}>Next</button></div>
    </div>
  )
}

const LEVEL_TONE = {
  foundation: 'border-amber-300 bg-amber-50 dark:border-amber-900 dark:bg-amber-950/40',
  advanced: 'border-emerald-300 bg-emerald-50 dark:border-emerald-900 dark:bg-emerald-950/40',
  standard: 'border-slate-200 bg-slate-50 dark:border-slate-700 dark:bg-slate-900',
}

/** Extra explanation matched to this student's mastery: step-by-step help, a revision summary, or a challenge track. */
function AdaptivePanel({ lid, courseId, lesson }) {
  const nav = useNavigate()
  const { data } = useFetch(`/lessons/${lid}/adaptive`)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  if (!data) return null
  const special = lesson.kind === 'remedial' || lesson.kind === 'advanced'
  const practice = async () => {
    setBusy(true); setErr(null)
    try { const r = await api.post(`/courses/${courseId}/practice`, { concept_tags: data.concept_tags, level: lesson.kind === 'advanced' ? 'hard' : undefined }); nav(`/quiz/${r.assessment_id}`) }
    catch (x) { setErr(x); setBusy(false) }
  }
  if (!data.support_md && !data.summary_md && !special) return null
  return (
    <aside className={`mt-5 space-y-3 rounded-lg border p-4 ${LEVEL_TONE[data.level]}`} aria-label="Matched to you">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2"><span className="chip bg-white text-slate-700 dark:bg-slate-800 dark:text-slate-200">{data.label}</span>{data.mastery != null && <span className="text-xs text-slate-500">Your mastery of this topic: {pct(data.mastery)}</span>}</div>
        {(data.mastery != null || special) && <button className="btn-ghost px-3 py-1 text-xs" disabled={busy} onClick={practice}><Target size={14} />{busy ? 'Preparing…' : 'Practise this topic'}</button>}
      </div>
      {err && <Notice tone="warn">{err.message}</Notice>}
      {data.weak_concepts.length > 0 && <p className="text-sm">Worth another look: <strong>{data.weak_concepts.join(', ')}</strong></p>}
      {data.support_md && <Markdown>{data.support_md}</Markdown>}
      {data.summary_md && <Markdown>{data.summary_md}</Markdown>}
    </aside>
  )
}

export default function LessonReader() {
  const { id, lid } = useParams()
  const nav = useNavigate()
  const { editMode } = useAuth()
  const { data, error, loading, reload } = useFetch(`/lessons/${lid}`)
  const course = useFetch(`/courses/${id}`)
  const [tab, setTab] = useState('notes')
  const [draft, setDraft] = useState(null)
  const [, setErr] = useState(null)
  const [regenBusy, setRegenBusy] = useState('')
  useEffect(() => { setTab('notes'); setDraft(null) }, [lid])
  if (loading && !data) return <Spinner />
  if (error) return <ErrorBox error={error} />
  const l = data.lesson
  const flat = (course.data?.modules || []).flatMap((m) => m.lessons)
  const idx = flat.findIndex((x) => x.id === l.id)
  const prev = flat[idx - 1], next = flat[idx + 1]
  const canManageContent = !!course.data?.can_edit && l.kind === 'core'
  const canEdit = editMode && canManageContent

  const complete = async () => {
    try {
      if (l.completed) { nav(next ? `/courses/${id}/lessons/${next.id}` : `/courses/${id}`); return }
      const r = await api.post(`/lessons/${lid}/complete`)
      // finishing the last lesson of a module opens its quiz: take the student there
      if (r.quiz_unlocked) nav(`/courses/${id}?module=${r.module_id}&unlocked=1`)
      else nav(next ? `/courses/${id}/lessons/${next.id}` : `/courses/${id}`)
    } catch (x) { setErr(x) }
  }
  const save = async () => { try { await api.patch(`/lessons/${lid}`, { content_md: draft }); setDraft(null); reload() } catch (x) { setErr(x) } }
  const regenerate = async (asset) => {
    setErr(null); setRegenBusy(asset)
    try {
      await api.post(`/lessons/${lid}/regenerate`, { asset })
      await reload()
    } catch (x) {
      // Keep the existing lesson content visible; the Retry button remains available.
    } finally { setRegenBusy('') }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <Link to={`/courses/${id}`} className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-link"><ArrowLeft size={14} />Back to course</Link>
      <div className="card p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex gap-1">{[['notes', 'Notes'], ['cards', 'Flashcards'], ['sheet', 'Cheat sheet']].map(([k, t]) => <button key={k} onClick={() => setTab(k)} className={`rounded px-3 py-1.5 text-sm font-medium ${tab === k ? 'bg-brand-50 text-link' : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'}`}>{t}</button>)}</div>
          {canManageContent && draft === null && <div className="flex flex-wrap gap-2"><button className="btn-ghost" disabled={!!regenBusy} onClick={() => regenerate('all')}>{regenBusy ? 'Retrying…' : '↻ Retry'}</button>{canEdit && <button className="btn-ghost" onClick={() => setDraft(l.content_md)}><Pencil size={14} />Edit lesson</button>}</div>}
        </div>
        <>
        {tab === 'notes' && (draft !== null ? (
          <div className="space-y-2"><textarea aria-label="Lesson markdown" rows={18} className="w-full font-mono text-sm" value={draft} onChange={(e) => setDraft(e.target.value)} /><div className="flex justify-end gap-2"><button className="btn-ghost" onClick={() => setDraft(null)}>Cancel</button><button className="btn-primary" onClick={save}>Save lesson</button></div></div>
        ) : <Markdown>{l.content_md}</Markdown>)}
        {tab === 'cards' && <Flashcards cards={l.flashcards} />}
        {tab === 'sheet' && (l.cheat_sheet ? <Markdown>{l.cheat_sheet}</Markdown> : <p className="text-sm text-slate-500">No cheat sheet for this lesson.</p>)}
        </>
        {tab === 'notes' && draft === null && <AdaptivePanel key={lid} lid={lid} courseId={id} lesson={l} />}
      </div>
      <div className="flex items-center justify-between">
        {prev ? <Link className="btn-ghost" to={`/courses/${id}/lessons/${prev.id}`}><ArrowLeft size={15} />Previous</Link> : <span />}
        <button className="btn-primary" onClick={complete}>{l.completed ? <>Next <ArrowRight size={15} /></> : <><Check size={15} />Mark complete{next ? ' & continue' : ''}</>}</button>
      </div>
    </div>
  )
}
