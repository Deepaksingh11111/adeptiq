import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Download, ExternalLink, FileText, Link2, NotebookText, PlayCircle } from 'lucide-react'
import { api, download } from '../api'
import { useFetch } from '../components/hooks'
import Markdown from '../components/Markdown'
import { ErrorBox, Modal, Spinner, fmtDate } from '../components/ui'

const ICON = { note: NotebookText, link: Link2, file: FileText }
const sizeLabel = (n) => (n > 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round((n || 0) / 1024))} KB`)

export default function SubjectPage() {
  const { sid } = useParams()
  const { data, loading, error } = useFetch(`/teaching/my-subjects/${sid}/content`)
  const [view, setView] = useState(null)
  const [err, setErr] = useState(null)
  const get = async (m) => { try { download(await api.blob(`/teaching/materials/${m.id}/download`), m.file_name || m.title) } catch (x) { setErr(x) } }
  if (loading && !data) return <Spinner />
  if (error) return <div className="space-y-3"><ErrorBox error={error} /><Link to="/home" className="btn-ghost">Back to home</Link></div>
  const { subject, materials, quizzes } = data
  return (
    <div className="space-y-6">
      <Link to="/home" className="inline-flex items-center gap-1 text-sm font-semibold text-link hover:underline"><ArrowLeft size={14} />Home</Link>
      <div><div className="text-xs font-semibold text-slate-500">{subject.code}</div><h1 className="text-2xl font-semibold">{subject.name}</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">{subject.teachers.length ? `Taught by ${subject.teachers.join(', ')}` : 'Teacher not assigned yet'}</p></div>
      <ErrorBox error={err} />

      <section>
        <h2 className="mb-2 text-lg font-semibold">Study materials</h2>
        {materials.length === 0 ? <div className="card p-5 text-sm text-slate-600 dark:text-slate-400">Your teacher has not added any study material yet.</div> : (
          <ul className="space-y-2">{materials.map((m) => { const Icon = ICON[m.kind]; return (
            <li key={m.id} className="card flex items-start gap-3 p-3">
              <Icon size={20} className="mt-0.5 shrink-0 text-brand-600" aria-hidden="true" />
              <div className="min-w-0 flex-1"><div className="font-semibold">{m.title}</div>
                {m.description && <div className="text-sm text-slate-600 dark:text-slate-400">{m.description}</div>}
                <div className="mt-0.5 text-xs text-slate-500">{m.teacher}{m.kind === 'file' ? ` · ${m.file_name} · ${sizeLabel(m.file_size)}` : ''} · {fmtDate(m.created_at)}</div></div>
              {m.kind === 'note' && <button className="btn-ghost shrink-0 px-2" onClick={() => setView(m)}>Read</button>}
              {m.kind === 'link' && <a className="btn-ghost shrink-0 px-2" href={m.url} target="_blank" rel="noopener noreferrer"><ExternalLink size={14} />Open</a>}
              {m.kind === 'file' && <button className="btn-ghost shrink-0 px-2" onClick={() => get(m)}><Download size={14} />Download</button>}
            </li>) })}</ul>)}
      </section>

      <section>
        <h2 className="mb-2 text-lg font-semibold">Quizzes</h2>
        {quizzes.length === 0 ? <div className="card p-5 text-sm text-slate-600 dark:text-slate-400">No quizzes have been published for this subject yet.</div> : (
          <ul className="space-y-2">{quizzes.map((q) => (
            <li key={q.id} className="card flex items-center justify-between gap-3 p-3">
              <div className="min-w-0"><div className="truncate font-semibold">{q.title}</div>
                <div className="text-xs text-slate-500">{q.question_count} question{q.question_count === 1 ? '' : 's'}{q.time_limit_min ? ` · ${q.time_limit_min} min limit` : ' · untimed'}
                  {q.attempts > 0 ? ` · best ${Math.round(q.best_score)}% · ${q.attempts} attempt${q.attempts === 1 ? '' : 's'}` : ' · not attempted'}</div></div>
              <Link to={`/class-quiz/${q.id}`} className="btn-primary shrink-0"><PlayCircle size={15} />{q.attempts > 0 ? 'Retake' : 'Start'}</Link>
            </li>))}</ul>)}
      </section>
      {view && <Modal title={view.title} onClose={() => setView(null)} wide><Markdown>{view.body_text}</Markdown></Modal>}
    </div>
  )
}
