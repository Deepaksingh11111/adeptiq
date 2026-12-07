import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Download, ExternalLink, FileText, Link2, ListChecks, NotebookText, Plus, Sparkles, Trash2 } from 'lucide-react'
import { api, download } from '../api'
import { useFetch } from '../components/hooks'
import Markdown from '../components/Markdown'
import { ErrorBox, Modal, Notice, Spinner, fmtDate } from '../components/ui'

const KIND = { note: [NotebookText, 'Notes'], link: [Link2, 'Link'], file: [FileText, 'File'] }
const sizeLabel = (n) => (n > 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round((n || 0) / 1024))} KB`)

/* ------------------------------------------------------------- add material */
function AddMaterial({ aid, onClose, onDone }) {
  const [kind, setKind] = useState('note')
  const [f, setF] = useState({ title: '', description: '', body_text: '', url: '' })
  const [file, setFile] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try {
      if (kind === 'file') {
        if (!file) throw new Error('Choose a file to upload')
        const fd = new FormData()
        fd.append('title', f.title); fd.append('description', f.description); fd.append('file', file)
        await api.post(`/teaching/assignments/${aid}/materials`, fd)
      } else {
        await api.post(`/teaching/assignments/${aid}/materials`, { kind, title: f.title, description: f.description, body_text: f.body_text, url: f.url })
      }
      onDone()
    } catch (x) { setErr(x) } finally { setBusy(false) }
  }
  return (
    <Modal title="Add study material" onClose={onClose} wide>
      <form onSubmit={submit} className="space-y-3">
        <ErrorBox error={err} />
        <div role="tablist" className="flex gap-1 border-b border-slate-200 dark:border-slate-700">
          {Object.entries(KIND).map(([k, [, label]]) => <button type="button" role="tab" aria-selected={kind === k} key={k} className={`tab ${kind === k ? 'tab-active' : ''}`} onClick={() => setKind(k)}>{label}</button>)}
        </div>
        <div><label className="label" htmlFor="m-title">Title</label><input id="m-title" required maxLength={200} className="w-full" value={f.title} onChange={set('title')} placeholder="e.g. Unit 2: Transport layer notes" /></div>
        <div><label className="label" htmlFor="m-desc">Short description (optional)</label><input id="m-desc" maxLength={2000} className="w-full" value={f.description} onChange={set('description')} /></div>
        {kind === 'note' && <div><label className="label" htmlFor="m-body">Notes (Markdown supported)</label><textarea id="m-body" required rows={9} maxLength={20000} className="w-full font-mono text-sm" value={f.body_text} onChange={set('body_text')} /></div>}
        {kind === 'link' && <div><label className="label" htmlFor="m-url">Link</label><input id="m-url" required type="url" className="w-full" value={f.url} onChange={set('url')} placeholder="https://" /></div>}
        {kind === 'file' && <div><label className="label" htmlFor="m-file">File (PDF, Word, PowerPoint, Excel, text or image, up to 8 MB)</label>
          <input id="m-file" type="file" className="w-full" accept=".pdf,.doc,.docx,.ppt,.pptx,.xls,.xlsx,.txt,.md,.png,.jpg,.jpeg" onChange={(e) => setFile(e.target.files[0] || null)} /></div>}
        <p className="text-xs text-slate-500">Students in this class are notified when you add material.</p>
        <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Add material'}</button></div>
      </form>
    </Modal>
  )
}

/* ---------------------------------------------------------------- materials */
function Materials({ aid }) {
  const { data, loading, error, reload } = useFetch(`/teaching/assignments/${aid}/materials`)
  const [adding, setAdding] = useState(false)
  const [view, setView] = useState(null)
  const [err, setErr] = useState(null)
  const remove = async (m) => {
    if (!window.confirm(`Delete "${m.title}"? Students will no longer see it.`)) return
    try { await api.del(`/teaching/materials/${m.id}`); reload() } catch (x) { setErr(x) }
  }
  const get = async (m) => { try { download(await api.blob(`/teaching/materials/${m.id}/download`), m.file_name || m.title) } catch (x) { setErr(x) } }
  return (
    <section className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm text-slate-600 dark:text-slate-400">Notes, links and files that your students see under this subject.</p>
        <button className="btn-primary shrink-0" onClick={() => setAdding(true)}><Plus size={15} />Add material</button>
      </div>
      <ErrorBox error={error || err} />
      {loading && !data ? <Spinner /> : data?.materials.length === 0 ? <div className="card p-6 text-sm text-slate-600 dark:text-slate-400">No study material yet. Add your first note, link or file.</div> : (
        <ul className="space-y-2">
          {data?.materials.map((m) => { const [Icon, label] = KIND[m.kind]; return (
            <li key={m.id} className="card flex items-start gap-3 p-3">
              <Icon size={20} className="mt-0.5 shrink-0 text-brand-600" aria-hidden="true" />
              <div className="min-w-0 flex-1">
                <div className="font-semibold">{m.title}</div>
                {m.description && <div className="text-sm text-slate-600 dark:text-slate-400">{m.description}</div>}
                <div className="mt-0.5 text-xs text-slate-500">{label}{m.kind === 'file' ? ` · ${m.file_name} · ${sizeLabel(m.file_size)}` : ''} · {fmtDate(m.created_at)}</div>
              </div>
              <div className="flex shrink-0 gap-1">
                {m.kind === 'note' && <button className="btn-ghost px-2" onClick={() => setView(m)}>Read</button>}
                {m.kind === 'link' && <a className="btn-ghost px-2" href={m.url} target="_blank" rel="noopener noreferrer"><ExternalLink size={14} />Open</a>}
                {m.kind === 'file' && <button className="btn-ghost px-2" onClick={() => get(m)}><Download size={14} />Download</button>}
                <button className="btn-ghost px-2" aria-label={`Delete ${m.title}`} onClick={() => remove(m)}><Trash2 size={14} /></button>
              </div>
            </li>) })}
        </ul>
      )}
      {adding && <AddMaterial aid={aid} onClose={() => setAdding(false)} onDone={() => { setAdding(false); reload() }} />}
      {view && <Modal title={view.title} onClose={() => setView(null)} wide><Markdown>{view.body_text}</Markdown></Modal>}
    </section>
  )
}

/* ------------------------------------------------------------------ quizzes */
function NewQuiz({ aid, materials, onClose }) {
  const nav = useNavigate()
  const [f, setF] = useState({ title: '', description: '', time_limit_min: '', mode: 'manual', topic: '', material_id: '', count: 5, difficulty: 'medium' })
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try {
      const body = { title: f.title, description: f.description, time_limit_min: f.time_limit_min || null, mode: f.mode }
      if (f.mode === 'ai') body.ai = { topic: f.topic, material_id: f.material_id || null, count: Number(f.count), difficulty: f.difficulty }
      const r = await api.post(`/teaching/assignments/${aid}/quizzes`, body)
      nav(`/teaching/quizzes/${r.quiz.id}`)
    } catch (x) { setErr(x) } finally { setBusy(false) }
  }
  const ai = f.mode === 'ai'
  return (
    <Modal title="New quiz" onClose={onClose} wide>
      <form onSubmit={submit} className="space-y-3">
        <ErrorBox error={err} />
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="sm:col-span-2"><label className="label" htmlFor="q-title">Quiz title</label><input id="q-title" required maxLength={200} className="w-full" value={f.title} onChange={set('title')} placeholder="e.g. Unit 1 test" /></div>
          <div><label className="label" htmlFor="q-time">Time limit (minutes, optional)</label><input id="q-time" type="number" min="1" max="300" className="w-full" value={f.time_limit_min} onChange={set('time_limit_min')} /></div>
        </div>
        <fieldset>
          <legend className="label">How do you want to create the questions?</legend>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            {[['manual', 'Write them myself', 'Create an empty quiz and add each question and answer yourself.', ListChecks], ['ai', 'Generate for me', 'Questions (multiple choice, fill in the blank and matching) are drafted for this subject. You review and edit before students see anything.', Sparkles]].map(([v, t, d, I]) => (
              <label key={v} className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3 text-sm ${f.mode === v ? 'border-brand-600 bg-brand-50' : 'border-slate-200 dark:border-slate-700'}`}>
                <input type="radio" name="mode" className="mt-1" checked={f.mode === v} onChange={() => setF({ ...f, mode: v })} />
                <span><span className="flex items-center gap-1.5 font-semibold"><I size={15} />{t}</span><span className="text-slate-600 dark:text-slate-400">{d}</span></span>
              </label>))}
          </div>
        </fieldset>
        {ai && (
          <div className="space-y-3 rounded-lg border border-slate-200 p-3 dark:border-slate-700">
            <div><label className="label" htmlFor="q-topic">Topic</label><input id="q-topic" className="w-full" maxLength={300} value={f.topic} onChange={set('topic')} placeholder="e.g. TCP congestion control" /></div>
            <div><label className="label" htmlFor="q-mat">…or base it on one of your study materials</label>
              <select id="q-mat" className="w-full" value={f.material_id} onChange={set('material_id')}><option value="">No material (use the topic only)</option>{materials.map((m) => <option key={m.id} value={m.id}>{m.title}</option>)}</select>
              <p className="mt-1 text-xs text-slate-500">Notes, text files and PDFs are read. Other file types and links can't be, so give a topic as well.</p></div>
            <div className="grid grid-cols-2 gap-3">
              <div><label className="label" htmlFor="q-count">Number of questions</label><input id="q-count" type="number" min="1" max="20" className="w-full" value={f.count} onChange={set('count')} /></div>
              <div><label className="label" htmlFor="q-diff">Difficulty</label><select id="q-diff" className="w-full" value={f.difficulty} onChange={set('difficulty')}><option>easy</option><option>medium</option><option>hard</option></select></div>
            </div>
          </div>)}
        <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={busy}>{busy ? (ai ? 'Generating questions…' : 'Creating…') : err && ai ? 'Retry' : ai ? 'Generate quiz' : 'Create quiz'}</button></div>
      </form>
    </Modal>
  )
}

function Quizzes({ aid }) {
  const { data, loading, error } = useFetch(`/teaching/assignments/${aid}/quizzes`)
  const mats = useFetch(`/teaching/assignments/${aid}/materials`)
  const [adding, setAdding] = useState(false)
  return (
    <section className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm text-slate-600 dark:text-slate-400">Quizzes stay hidden from students until you publish them.</p>
        <button className="btn-primary shrink-0" onClick={() => setAdding(true)}><Plus size={15} />New quiz</button>
      </div>
      <ErrorBox error={error} />
      {loading && !data ? <Spinner /> : data?.quizzes.length === 0 ? <div className="card p-6 text-sm text-slate-600 dark:text-slate-400">No quizzes yet. Create one manually or let the questions be drafted for you.</div> : (
        <ul className="space-y-2">
          {data?.quizzes.map((q) => (
            <li key={q.id}><Link to={`/teaching/quizzes/${q.id}`} className="card flex items-center justify-between gap-3 p-3 transition-colors hover:border-brand-600">
              <span className="min-w-0"><span className="block truncate font-semibold">{q.title}</span>
                <span className="text-xs text-slate-500">{q.question_count} question{q.question_count === 1 ? '' : 's'}{q.time_limit_min ? ` · ${q.time_limit_min} min` : ''} · {q.attempts} attempt{q.attempts === 1 ? '' : 's'}</span></span>
              <span className={`chip shrink-0 ${q.is_published ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200' : 'bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200'}`}>{q.is_published ? 'Published' : 'Draft'}</span>
            </Link></li>))}
        </ul>)}
      {adding && <NewQuiz aid={aid} materials={mats.data?.materials || []} onClose={() => setAdding(false)} />}
    </section>
  )
}

/* --------------------------------------------------------------------- page */
export default function ClassWorkspace() {
  const { aid } = useParams()
  const { data, loading } = useFetch('/teaching/overview')
  const [tab, setTab] = useState('materials')
  if (loading && !data) return <Spinner />
  const a = data?.assignments.find((x) => x.id === Number(aid))
  if (!a) return <div className="space-y-3"><Notice tone="warn">This class assignment was not found. It may have been removed by your College Admin.</Notice><Link to="/teaching" className="btn-ghost">Back to my classes</Link></div>
  return (
    <div className="space-y-4">
      <Link to="/teaching" className="inline-flex items-center gap-1 text-sm font-semibold text-link hover:underline"><ArrowLeft size={14} />My classes</Link>
      <div><div className="text-xs font-semibold text-slate-500">{a.subject_code}</div><h1 className="text-2xl font-semibold">{a.subject}</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">{a.class}{a.section ? `, section ${a.section}` : ''} · {a.student_count} students</p></div>
      <div role="tablist" className="flex gap-1 border-b border-slate-200 dark:border-slate-700">
        {[['materials', 'Study materials'], ['quizzes', 'Quizzes']].map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={`tab ${tab === k ? 'tab-active' : ''}`} onClick={() => setTab(k)}>{l}</button>)}
      </div>
      {tab === 'materials' ? <Materials aid={aid} /> : <Quizzes aid={aid} />}
    </div>
  )
}
