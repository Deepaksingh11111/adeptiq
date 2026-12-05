import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Check, ClipboardCheck, FastForward, Pencil, Plus, Rocket, Share2, Trash2, Users, Wrench } from 'lucide-react'
import { api } from '../api'
import { useFetch } from '../components/hooks'
import PromptModal from '../components/PromptModal'
import ShareModal from '../components/ShareModal'
import { Banner, ErrorBox, Modal, Notice, ProgressBar, Spinner, fmtDate, masteryColor, pct } from '../components/ui'
import { useAuth } from '../context/AuthContext'

const KIND = { remedial: ['Remedial', 'bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-200'], advanced: ['Advanced', 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-200'] }

function StaffTools({ course }) {
  const [dlg, setDlg] = useState(null)
  const [msg, setMsg] = useState(null)
  const [err, setErr] = useState(null)
  const { data: an, reload } = useFetch(`/courses/${course.id}/analytics`)
  const { data: batches } = useFetch('/admin/batches')
  const [batch, setBatch] = useState('')
  const [due, setDue] = useState('')
  const [atitle, setATitle] = useState('')
  const run = async (fn) => { setErr(null); try { setMsg(await fn()) ; reload() } catch (x) { setErr(x) } }
  return (
    <section className="card p-4">
      <h2 className="mb-3 flex items-center gap-2 text-lg font-semibold"><Users size={18} />Classroom tools</h2>
      <ErrorBox error={err} />{msg && <Notice tone="ok">{msg}</Notice>}
      {course.course_type === 'classroom' && (
        <div className="mb-4 flex flex-wrap items-end gap-2">
          <button className="btn-ghost" onClick={() => setDlg('emails')}>Enrol by email</button>
          <select value={batch} onChange={(e) => setBatch(e.target.value)} aria-label="Batch"><option value="">Select batch…</option>{batches?.batches.map((b) => <option key={b.id} value={b.id}>{b.name} ({b.members})</option>)}</select>
          <button className="btn-ghost" disabled={!batch} onClick={() => run(async () => `Enrolled ${(await api.post(`/courses/${course.id}/enroll`, { batch_id: Number(batch) })).enrolled} new students`)}>Enrol batch</button>
          <button className="btn-primary" onClick={() => setDlg('assign')}>Assign coursework</button>
        </div>
      )}
      <div className="overflow-x-auto">
        <table className="w-full text-sm"><thead><tr className="text-left text-xs font-semibold text-slate-600 dark:text-slate-400"><th className="py-1">Student</th><th>Progress</th><th>Mastery</th><th>Weak concepts</th></tr></thead>
          <tbody>{an?.students.length === 0 && <tr><td colSpan={4} className="py-4 text-center text-slate-500">No students yet.</td></tr>}
            {an?.students.map((s) => <tr key={s.user_id} className="border-t border-slate-200 dark:border-slate-800"><td className="py-2">{s.name}<div className="text-xs text-slate-500">{s.email}</div></td><td>{Math.round(s.progress_pct)}%</td><td>{pct(s.mastery)}</td><td className="text-xs">{s.weak_concepts.join(', ') || '—'}</td></tr>)}</tbody></table>
      </div>
      {dlg === 'emails' && <PromptModal title="Enrol students" label="Student emails (comma separated)" multiline cta="Enrol" onClose={() => setDlg(null)}
        onSubmit={(v) => run(async () => `Enrolled ${(await api.post(`/courses/${course.id}/enroll`, { emails: v.split(/[,\s]+/).filter(Boolean) })).enrolled} new students`)} />}
      {dlg === 'assign' && (
        <Modal title="Assign coursework" onClose={() => setDlg(null)}>
          <form className="space-y-3" onSubmit={async (e) => {
            e.preventDefault()
            await run(async () => `Assigned to ${(await api.post(`/courses/${course.id}/assignments`, { title: atitle, due_date: new Date(due).toISOString() })).assigned_to} students`)
            setDlg(null); setATitle(''); setDue('')
          }}>
            <div><label className="label" htmlFor="at">Title</label><input id="at" required className="w-full" value={atitle} onChange={(e) => setATitle(e.target.value)} /></div>
            <div><label className="label" htmlFor="due">Due date</label><input id="due" type="datetime-local" required className="w-full" value={due} onChange={(e) => setDue(e.target.value)} /></div>
            <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={() => setDlg(null)}>Cancel</button><button className="btn-primary">Assign</button></div>
          </form>
        </Modal>
      )}
    </section>
  )
}

export default function CoursePlayer() {
  const { id } = useParams()
  const nav = useNavigate()
  const { editMode, isStaff } = useAuth()
  const { data, error, loading, reload } = useFetch(`/courses/${id}`)
  const [share, setShare] = useState(false)
  const [dlg, setDlg] = useState(null)
  const [err, setErr] = useState(null)
  const [quizBusy, setQuizBusy] = useState(null)
  const [quizMessage, setQuizMessage] = useState('')
  if (loading && !data) return <Spinner />
  if (error) return <ErrorBox error={error} />
  const { course, modules, enrollment: en, knowledge, diagnostics, can_edit } = data
  const edit = editMode && can_edit
  const act = (fn) => async () => { setErr(null); try { await fn(); reload() } catch (x) { setErr(x) } }
  const diag = diagnostics[0]

  return (
    <div className="space-y-4">
      {quizMessage && <Notice tone="ok">{quizMessage}</Notice>}
      <ErrorBox error={err} />
      <div className="card overflow-hidden">
        <Banner style={course.banner_style} className="h-28" />
        <div className="space-y-3 p-5">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div><h1 className="text-2xl font-semibold">{course.title}</h1><div className="mt-1 flex gap-2"><span className={`chip ${course.course_type === 'classroom' ? 'bg-sky-100 text-sky-800 dark:bg-sky-900/40 dark:text-sky-200' : 'bg-violet-100 text-violet-800 dark:bg-violet-900/40 dark:text-violet-200'}`}>{course.course_type === 'classroom' ? 'Classroom' : 'Self-Study AI Course'}</span><span className="text-sm text-slate-500">by {course.creator_name}</span></div></div>
            <div className="flex gap-2">
              {edit && <button className="btn-ghost" onClick={() => setDlg({ kind: 'course' })}><Pencil size={15} />Edit details</button>}
              {(course.course_type === 'self_paced' || isStaff) && <button className="btn-ghost" onClick={() => setShare(true)}><Share2 size={15} />Share</button>}
              {edit && <button className="btn-danger" onClick={async () => { if (window.confirm('Delete this course for everyone? This cannot be undone.')) { await api.del(`/courses/${id}`); nav('/courses') } }}><Trash2 size={15} />Delete</button>}
            </div>
          </div>
          {course.description && <p className="text-slate-600 dark:text-slate-400">{course.description}</p>}
          {en && <ProgressBar value={en.progress_pct} label={`${Math.round(en.progress_pct)}% complete`} />}
        </div>
      </div>
      <ErrorBox error={err} />

      {en && !en.diagnostic_done && diag && (
        <div className="card flex flex-wrap items-center justify-between gap-3 border-brand-300 p-4">
          <div><div className="font-semibold">Personalise this course</div><div className="text-sm text-slate-500">A short diagnostic ({diag.question_count} questions) lets Adeptiq skip what you know and reinforce what you don't.</div></div>
          <Link className="btn-primary" to={`/quiz/${diag.id}`}><ClipboardCheck size={16} />Take the diagnostic</Link>
        </div>
      )}
      {en?.fast_track && (
        <Notice tone="ok"><div className="flex flex-wrap items-center justify-between gap-2"><span className="flex items-center gap-2"><Rocket size={16} />Fast-track unlocked — you scored above 85% on the diagnostic. Advanced challenges are at the end of the course.</span>
          <button className="btn-primary px-2.5 py-1 text-xs" onClick={act(() => api.post(`/courses/${id}/skip-basics`))}><FastForward size={14} />Skip basics</button></div></Notice>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="space-y-3 lg:col-span-2">
          {modules.map((m, mi) => (
            <section key={m.id} className="card p-4">
              <div className="mb-2 flex items-start justify-between gap-2">
                <div><h2 className="font-semibold">Module {mi + 1}: {m.title}</h2><div className="text-xs text-slate-500">{m.estimated_hours} h · {m.difficulty_level}</div>{m.summary && <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">{m.summary}</p>}</div>
                {edit && <div className="flex gap-1"><button aria-label="Rename module" className="btn-ghost p-1.5" onClick={() => setDlg({ kind: 'module', m })}><Pencil size={14} /></button><button aria-label="Delete module" className="btn-ghost p-1.5" onClick={act(async () => { if (window.confirm(`Delete module “${m.title}”?`)) await api.del(`/modules/${m.id}`) })}><Trash2 size={14} /></button></div>}
              </div>
              <ul className="divide-y divide-slate-200 dark:divide-slate-800">
                {m.lessons.map((l) => (
                  <li key={l.id} className="flex items-center gap-2 py-2">
                    <span className={`flex h-5 w-5 items-center justify-center rounded-full border ${l.completed ? 'border-emerald-500 bg-emerald-500 text-white' : 'border-slate-300'}`}>{l.completed && <Check size={12} />}</span>
                    <Link to={`/courses/${id}/lessons/${l.id}`} className="flex-1 text-sm hover:text-link">{l.title}</Link>
                    {KIND[l.kind] && <span className={`chip ${KIND[l.kind][1]}`}>{l.kind === 'remedial' && <Wrench size={11} className="mr-1" />}{KIND[l.kind][0]}</span>}
                    <span className="text-xs text-slate-500">{l.estimated_minutes} min</span>
                    {edit && l.kind === 'core' && <button aria-label="Delete lesson" className="rounded p-1 hover:bg-slate-100 dark:hover:bg-slate-800" onClick={act(async () => { if (window.confirm(`Delete lesson “${l.title}”?`)) await api.del(`/lessons/${l.id}`) })}><Trash2 size={13} /></button>}
                  </li>
                ))}
              </ul>
              {edit && <button className="btn-ghost mt-2 text-xs" onClick={() => setDlg({ kind: 'lesson', m })}><Plus size={14} />Add lesson</button>}
              {m.assessments.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2 border-t border-slate-200 pt-3 dark:border-slate-800">
                  {m.assessments.map((a) => <Link key={a.id} to={`/quiz/${a.id}`} className={`btn border text-xs ${a.personal ? 'border-amber-400 bg-amber-50 text-amber-900 dark:bg-amber-950 dark:text-amber-200' : 'border-slate-300 dark:border-slate-700'}`}><ClipboardCheck size={14} />{a.title}{a.best_score != null && <span className="font-semibold">· best {Math.round(a.best_score)}%</span>}</Link>)}
                </div>
              )}
              {edit && <button className="btn-ghost mt-2 text-xs" disabled={quizBusy === m.id} onClick={async () => { setQuizBusy(m.id); setQuizMessage(''); setErr(null); try { const r = await api.post(`/modules/${m.id}/regenerate-quiz`); setQuizMessage(r.source === 'ai' ? `New AI quiz created (${r.question_count} questions).` : `AI unavailable; fallback quiz created (${r.question_count} questions).`); await reload() } catch (x) { setErr(x) } finally { setQuizBusy(null) } }}>{quizBusy === m.id ? 'Generating quiz…' : '↻ Regenerate quiz'}</button>}
            </section>
          ))}
          {edit && <button className="btn-ghost" onClick={() => setDlg({ kind: 'newmodule' })}><Plus size={15} />Add module</button>}
        </div>
        <aside className="space-y-4">
          <section className="card p-4">
            <h2 className="mb-3 font-semibold">Your concept mastery</h2>
            {knowledge.length === 0 ? <p className="text-sm text-slate-500">Take the diagnostic or a quiz to start tracking mastery.</p> : (
              <ul className="space-y-2">{knowledge.map((k) => (
                <li key={k.concept_tag}><div className="flex justify-between text-sm"><span>{k.name}</span><span className="font-medium">{pct(k.mastery)}</span></div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700"><div className={`h-full ${masteryColor(k.mastery)}`} style={{ width: `${k.mastery * 100}%` }} /></div>
                  {k.next_review_due && <div className="text-xs text-slate-500">Review {fmtDate(k.next_review_due)}</div>}</li>))}</ul>
            )}
          </section>
        </aside>
      </div>
      {isStaff && <StaffTools course={course} />}

      {share && <ShareModal course={course} onClose={() => setShare(false)} />}
      {dlg?.kind === 'course' && <Modal title="Edit course" onClose={() => setDlg(null)}><CourseForm course={course} onDone={() => { setDlg(null); reload() }} /></Modal>}
      {dlg?.kind === 'module' && <PromptModal title="Rename module" label="Module title" initial={dlg.m.title} onClose={() => setDlg(null)} onSubmit={async (v) => { await api.patch(`/modules/${dlg.m.id}`, { title: v }); reload() }} />}
      {dlg?.kind === 'lesson' && <PromptModal title={`Add lesson to “${dlg.m.title}”`} label="Lesson title" cta="Add" onClose={() => setDlg(null)} onSubmit={async (v) => { await api.post(`/modules/${dlg.m.id}/lessons`, { title: v, content_md: `# ${v}\n\nWrite your notes here.` }); reload() }} />}
      {dlg?.kind === 'newmodule' && <PromptModal title="Add module" label="Module title" cta="Add" onClose={() => setDlg(null)} onSubmit={async (v) => { await api.post(`/courses/${id}/modules`, { title: v }); reload() }} />}
    </div>
  )
}

const BANNER_KEYS = ['indigo', 'rose', 'emerald', 'amber', 'sky', 'violet', 'teal', 'fuchsia']
function CourseForm({ course, onDone }) {
  const [f, setF] = useState({ title: course.title, description: course.description || '', banner_style: course.banner_style })
  const [err, setErr] = useState(null)
  return (
    <form className="space-y-3" onSubmit={async (e) => { e.preventDefault(); try { await api.patch(`/courses/${course.id}`, f); onDone() } catch (x) { setErr(x) } }}>
      <ErrorBox error={err} />
      <div><label className="label" htmlFor="ct">Title</label><input id="ct" className="w-full" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></div>
      <div><label className="label" htmlFor="cd">Description</label><textarea id="cd" rows={3} className="w-full" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></div>
      <div><span className="label">Banner</span><div className="flex flex-wrap gap-2">{BANNER_KEYS.map((b) => <button type="button" key={b} onClick={() => setF({ ...f, banner_style: b })} className={`rounded border-2 px-2 py-1 text-xs ${f.banner_style === b ? 'border-brand-600' : 'border-transparent bg-slate-100 dark:bg-slate-800'}`}>{b}</button>)}</div></div>
      <div className="flex justify-end"><button className="btn-primary">Save</button></div>
    </form>
  )
}
