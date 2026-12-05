import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { FileUp, FilePlus2, Upload } from 'lucide-react'
import { api } from '../api'
import { ErrorBox, Notice } from '../components/ui'
import { useAuth } from '../context/AuthContext'

export default function AIStudio() {
  const nav = useNavigate()
  const { isStaff } = useAuth()
  const [mode, setMode] = useState('topic')
  const [f, setF] = useState({ topic: '', syllabus_text: '', level: 'Beginner', course_type: isStaff ? 'classroom' : 'self_paced' })
  const [file, setFile] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const [done, setDone] = useState(null)
  const packRef = useRef(null)

  const generate = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try {
      let r
      if (file) {
        const fd = new FormData()
        fd.append('file', file); fd.append('topic', f.topic); fd.append('level', f.level); fd.append('course_type', f.course_type)
        r = await api.post('/courses/generate', fd)
      } else r = await api.post('/courses/generate', f)
      setDone(r)
    } catch (x) { setErr(x) } finally { setBusy(false) }
  }
  const importPack = async (e) => {
    const fl = e.target.files[0]; e.target.value = ''
    if (!fl) return
    setErr(null); setBusy(true)
    try {
      const pack = JSON.parse(await fl.text())
      const r = await api.post('/courses/import', { pack, course_type: f.course_type })
      nav(`/courses/${r.course.id}`)
    } catch (x) { setErr(x instanceof SyntaxError ? new Error('That file is not valid JSON') : x) } finally { setBusy(false) }
  }

  if (done) return (
    <div className="mx-auto max-w-xl space-y-3 text-center">
      <div className="card p-8"><FilePlus2 className="mx-auto mb-2 text-link" size={32} /><h1 className="text-2xl font-semibold">Your course is ready</h1><p className="mt-1 text-slate-600 dark:text-slate-400">{done.course.title}</p></div>
      {done.source === 'mock' && <Notice tone="warn">Generated with the built-in offline generator, so lesson notes are a structured scaffold. Add a <code>GROQ_API_KEY</code> on the server for rich subject-specific content, or refine lessons yourself in Edit Mode.</Notice>}
      <button className="btn-primary" onClick={() => nav(`/courses/${done.course.id}`)}>Open course</button>
    </div>
  )

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div><h1 className="text-2xl font-semibold">AI Course & Syllabus Studio</h1><p className="text-slate-600 dark:text-slate-400">Generate a complete course pack — syllabus, lessons, a diagnostic and adaptive quizzes, flashcards and cheat sheets.</p></div>
      <div className="card p-5">
        <div className="mb-4 flex gap-1 rounded-lg bg-slate-100 p-1 dark:bg-slate-800">
          {[['topic', 'From a topic or goal'], ['syllabus', 'From a syllabus']].map(([k, t]) => <button key={k} onClick={() => setMode(k)} className={`flex-1 rounded px-3 py-2 text-sm font-medium ${mode === k ? 'bg-white shadow dark:bg-slate-900' : 'text-slate-500'}`}>{t}</button>)}
        </div>
        <ErrorBox error={err} />
        <form onSubmit={generate} className="space-y-4">
          <div><label className="label" htmlFor="topic">{mode === 'topic' ? 'Topic / goal' : 'Course title (optional)'}</label><input id="topic" className="w-full" required={mode === 'topic'} placeholder="e.g. Design and Analysis of Algorithms" value={f.topic} onChange={(e) => setF({ ...f, topic: e.target.value })} /></div>
          {mode === 'syllabus' && (
            <>
              <div><label className="label" htmlFor="syl">Paste syllabus (text or JSON)</label><textarea id="syl" rows={8} className="w-full font-mono text-sm" placeholder={'Unit 1: Sorting\n  Merge sort, Quick sort\nUnit 2: Graphs\n  BFS; DFS'} value={f.syllabus_text} onChange={(e) => setF({ ...f, syllabus_text: e.target.value })} /></div>
              <div><span className="label">…or upload a file (PDF, TXT, JSON)</span>
                <label className="btn-ghost cursor-pointer"><FileUp size={15} />{file ? file.name : 'Choose file'}<input type="file" hidden accept=".pdf,.txt,.json,.md" onChange={(e) => setFile(e.target.files[0] || null)} /></label>
                {file && <button type="button" className="ml-2 text-xs text-slate-500 underline" onClick={() => setFile(null)}>remove</button>}</div>
            </>
          )}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div><label className="label" htmlFor="lvl">Level</label><select id="lvl" className="w-full" value={f.level} onChange={(e) => setF({ ...f, level: e.target.value })}><option>Beginner</option><option>Intermediate</option><option>Advanced</option></select></div>
            {isStaff && <div><label className="label" htmlFor="ty">Course type</label><select id="ty" className="w-full" value={f.course_type} onChange={(e) => setF({ ...f, course_type: e.target.value })}><option value="classroom">Classroom (institution)</option><option value="self_paced">Self-paced (personal)</option></select></div>}
          </div>
          <button className="btn-primary w-full py-2.5" disabled={busy || (mode === 'syllabus' && !f.syllabus_text.trim() && !file && !f.topic.trim())}>
            {busy ? <><span className="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />Generating — this can take a minute…</> : <><FilePlus2 size={16} />Generate course pack</>}
          </button>
        </form>
      </div>
      <div className="card flex flex-wrap items-center justify-between gap-3 p-4">
        <div><div className="font-semibold">Have a course pack file?</div><div className="text-sm text-slate-500">Import a portable <code>.adeptiq.json</code> pack.</div></div>
        <button className="btn-ghost" disabled={busy} onClick={() => packRef.current.click()}><Upload size={15} />Import pack</button>
        <input ref={packRef} type="file" hidden accept=".json,application/json" onChange={importPack} />
      </div>
    </div>
  )
}
