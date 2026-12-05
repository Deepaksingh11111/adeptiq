import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Check, Pencil } from 'lucide-react'
import { api } from '../api'
import { useFetch } from '../components/hooks'
import Markdown from '../components/Markdown'
import { ErrorBox, Spinner } from '../components/ui'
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

export default function LessonReader() {
  const { id, lid } = useParams()
  const nav = useNavigate()
  const { editMode } = useAuth()
  const { data, error, loading, reload } = useFetch(`/lessons/${lid}`)
  const course = useFetch(`/courses/${id}`)
  const [tab, setTab] = useState('notes')
  const [draft, setDraft] = useState(null)
  const [err, setErr] = useState(null)
  const [regenBusy, setRegenBusy] = useState('')
  const [regenNotice, setRegenNotice] = useState('')
  const [regenFailed, setRegenFailed] = useState(false)
  const [retryAsset, setRetryAsset] = useState('notes')
  useEffect(() => { setTab('notes'); setDraft(null) }, [lid])
  if (loading && !data) return <Spinner />
  if (error) return <ErrorBox error={error} />
  const l = data.lesson
  const flat = (course.data?.modules || []).flatMap((m) => m.lessons)
  const idx = flat.findIndex((x) => x.id === l.id)
  const prev = flat[idx - 1], next = flat[idx + 1]
  const canEdit = editMode && course.data?.can_edit && l.kind === 'core'
  const contentNeedsRetry = regenFailed || /Offline generator:|produced without an AI model/i.test(l.content_md || '')

  const complete = async () => { try { await api.post(`/lessons/${lid}/complete`); await reload(); next ? nav(`/courses/${id}/lessons/${next.id}`) : nav(`/courses/${id}`) } catch (x) { setErr(x) } }
  const save = async () => { try { await api.patch(`/lessons/${lid}`, { content_md: draft }); setDraft(null); reload() } catch (x) { setErr(x) } }
  const regenerate = async (asset) => {
    setErr(null); setRegenNotice(''); setRegenBusy(asset); setRetryAsset(asset); setRegenFailed(false)
    try {
      await api.post(`/lessons/${lid}/regenerate`, { asset })
      await reload()
      setRegenNotice('Content generated successfully.')
    } catch (x) {
      setRegenFailed(true)
    } finally { setRegenBusy('') }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <Link to={`/courses/${id}`} className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-link"><ArrowLeft size={14} />Back to course</Link>
      <div className="card p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex gap-1">{[['notes', 'Notes'], ['cards', 'Flashcards'], ['sheet', 'Cheat sheet']].map(([k, t]) => <button key={k} onClick={() => setTab(k)} className={`rounded px-3 py-1.5 text-sm font-medium ${tab === k ? 'bg-brand-50 text-link' : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'}`}>{t}</button>)}</div>
          {canEdit && tab === 'notes' && draft === null && <div className="flex flex-wrap gap-2"><button className="btn-ghost" disabled={!!regenBusy} onClick={() => regenerate('notes')}>{regenBusy === 'notes' ? 'Regenerating…' : '↻ Regenerate notes'}</button><button className="btn-ghost" disabled={!!regenBusy} onClick={() => regenerate('all')}>{regenBusy === 'all' ? 'Regenerating…' : 'Regenerate all content'}</button><button className="btn-ghost" onClick={() => setDraft(l.content_md)}><Pencil size={14} />Edit lesson</button></div>}
          {canEdit && tab === 'cards' && <button className="btn-ghost" disabled={!!regenBusy} onClick={() => regenerate('flashcards')}>{regenBusy ? 'Regenerating…' : '↻ Regenerate flashcards'}</button>}
          {canEdit && tab === 'sheet' && <button className="btn-ghost" disabled={!!regenBusy} onClick={() => regenerate('cheat_sheet')}>{regenBusy ? 'Regenerating…' : '↻ Regenerate cheat sheet'}</button>}
        </div>
        {contentNeedsRetry ? (
          <div className="rounded-lg border border-amber-300 bg-amber-50 p-5 text-center dark:border-amber-800 dark:bg-amber-950">
            <p className="mb-3 text-sm font-medium text-amber-900 dark:text-amber-100">Could not generate the content. Please reload the content and try again.</p>
            {canEdit ? <button className="btn-primary" disabled={!!regenBusy} onClick={() => regenerate('all')}>{regenBusy ? 'Generating…' : '↻ Retry'}</button> : <p className="text-xs text-amber-800 dark:text-amber-200">Ask your teacher to regenerate this lesson.</p>}
          </div>
        ) : <>
        <ErrorBox error={err} />
        {regenNotice && <p className="mb-3 rounded-lg bg-emerald-50 p-2 text-sm text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">{regenNotice}</p>}
        {tab === 'notes' && (draft !== null ? (
          <div className="space-y-2"><textarea aria-label="Lesson markdown" rows={18} className="w-full font-mono text-sm" value={draft} onChange={(e) => setDraft(e.target.value)} /><div className="flex justify-end gap-2"><button className="btn-ghost" onClick={() => setDraft(null)}>Cancel</button><button className="btn-primary" onClick={save}>Save lesson</button></div></div>
        ) : <Markdown>{l.content_md}</Markdown>)}
        {tab === 'cards' && <Flashcards cards={l.flashcards} />}
        {tab === 'sheet' && (l.cheat_sheet ? <Markdown>{l.cheat_sheet}</Markdown> : <p className="text-sm text-slate-500">No cheat sheet for this lesson.</p>)}
        </>}
      </div>
      <div className="flex items-center justify-between">
        {prev ? <Link className="btn-ghost" to={`/courses/${id}/lessons/${prev.id}`}><ArrowLeft size={15} />Previous</Link> : <span />}
        <button className="btn-primary" onClick={complete}>{l.completed ? <>Next <ArrowRight size={15} /></> : <><Check size={15} />Mark complete{next ? ' & continue' : ''}</>}</button>
      </div>
    </div>
  )
}
