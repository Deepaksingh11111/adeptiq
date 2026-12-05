import { useCallback, useEffect, useState } from 'react'
import { ArrowLeft, Pencil, Plus, Trash2 } from 'lucide-react'
import { api } from '../api'
import { useFetch } from '../components/hooks'
import { ErrorBox, Modal, Notice, Spinner } from '../components/ui'
import { useAuth } from '../context/AuthContext'

/** Shared state for the College Admin screens: which institution (super admin only), messages, and a safe action runner. */
function useCollege() {
  const { user } = useAuth()
  const sup = user.role === 'super_admin'
  const tenants = useFetch(sup ? '/admin/tenants' : null)
  const [tenant, setTenant] = useState('')
  const [msg, setMsg] = useState(null)
  const [err, setErr] = useState(null)
  const ready = !sup || !!tenant
  const url = useCallback((p) => (sup ? `${p}${p.includes('?') ? '&' : '?'}tenant_id=${tenant}` : p), [sup, tenant])
  const body = (b = {}) => (sup ? { ...b, tenant_id: Number(tenant) } : b)
  const run = async (fn, okText) => {
    setErr(null); setMsg(null)
    try { const r = await fn(); if (okText) setMsg(typeof okText === 'function' ? okText(r) : okText); return r } catch (x) { setErr(x); return null }
  }
  return { sup, tenants: tenants.data?.tenants || [], tenant, setTenant, ready, url, body, msg, setMsg, err, setErr, run }
}

const Table = ({ head, children, empty }) => (
  <div className="card overflow-x-auto">
    <table className="w-full min-w-[480px] text-sm">
      <thead><tr className="border-b border-slate-200 text-left text-xs font-semibold text-slate-600 dark:border-slate-700 dark:text-slate-400">{head.map((h) => <th key={h} className="p-3">{h}</th>)}</tr></thead>
      <tbody>{children}{empty && <tr><td colSpan={head.length} className="p-6 text-center text-slate-500">{empty}</td></tr>}</tbody>
    </table>
  </div>
)

/* ----------------------------------------------------------------- Overview */
function Overview({ C }) {
  const { data, loading } = useFetch(C.url('/college/overview'))
  if (loading && !data) return <Spinner />
  const n = data?.counts || {}
  const tiles = [['Classes', n.classes], ['Subjects', n.subjects], ['Teachers', n.teachers], ['Students', n.students], ['Students without a class', n.unplaced_students], ['Teacher assignments', n.assignments], ['Courses', n.courses]]
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
        {tiles.map(([k, v]) => <div key={k} className="card p-4"><div className="text-sm text-slate-600 dark:text-slate-400">{k}</div><div className="mt-1 text-2xl font-semibold">{v ?? 0}</div></div>)}
      </div>
      <h2 className="text-lg font-semibold">Classes</h2>
      <Table head={['Class', 'Year', 'Students', 'Subjects', 'Teachers']} empty={data?.classes.length === 0 && 'No classes yet. Create an academic year and a class in the Classes tab.'}>
        {data?.classes.map((c) => <tr key={c.id} className="border-t border-slate-200 dark:border-slate-700"><td className="p-3 font-medium">{c.name}</td><td>{c.year}</td><td>{c.students}</td><td>{c.subjects}</td><td>{c.teachers}</td></tr>)}
      </Table>
    </div>
  )
}

/* ----------------------------------------------------------------- Classes */
function ClassDetail({ C, id, onBack }) {
  const { data, loading, reload } = useFetch(C.url(`/college/classes/${id}`))
  const subjects = useFetch(C.url('/college/subjects'))
  const teachers = useFetch(C.url('/college/people?role=teacher'))
  const students = useFetch(C.url('/college/people?role=classroom_student'))
  const [sec, setSec] = useState('')
  const [pickSubject, setPickSubject] = useState('')
  const [as, setAs] = useState({ teacher_id: '', subject_id: '', section_id: '' })
  const [emails, setEmails] = useState('')
  const [studentSection, setStudentSection] = useState('')
  if (loading && !data) return <Spinner />
  const c = data?.class
  if (!c) return <ErrorBox error={new Error('Class not found')} />
  const act = (fn, text) => C.run(async () => { const r = await fn(); reload(); students.reload(); return r }, text)
  const free = (subjects.data?.subjects || []).filter((s) => !c.subjects.some((x) => x.id === s.id))
  const unplaced = (students.data?.people || []).filter((p) => !p.class)

  return (
    <div className="space-y-4">
      <button className="btn-ghost" onClick={onBack}><ArrowLeft size={15} />All classes</button>
      <div><h2 className="text-xl font-semibold">{c.name}</h2><p className="text-sm text-slate-600 dark:text-slate-400">Academic year {c.year} · {c.student_count} students</p></div>

      <section className="card p-4">
        <h3 className="mb-2 font-semibold">Sections</h3>
        <div className="mb-3 flex flex-wrap gap-2">{c.sections.length === 0 && <span className="text-sm text-slate-500">No sections. Students and teachers apply to the whole class.</span>}
          {c.sections.map((s) => <span key={s.id} className="chip gap-1 bg-slate-100 text-slate-800 dark:bg-slate-800 dark:text-slate-200">Section {s.name}
            <button aria-label={`Delete section ${s.name}`} className="ml-1 text-slate-500 hover:text-slate-900 dark:hover:text-white" onClick={() => act(() => api.del(C.url(`/college/classes/${id}/sections/${s.id}`)), 'Section removed')}>×</button></span>)}</div>
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); act(() => api.post(C.url(`/college/classes/${id}/sections`), C.body({ name: sec })), 'Section added').then(() => setSec('')) }}>
          <input aria-label="New section name" placeholder="Section name, e.g. A" className="w-40" value={sec} onChange={(e) => setSec(e.target.value)} /><button className="btn-ghost" disabled={!sec.trim()}>Add section</button></form>
      </section>

      <section className="card p-4">
        <h3 className="mb-2 font-semibold">Subjects in this class</h3>
        <ul className="mb-3 divide-y divide-slate-200 dark:divide-slate-700">
          {c.subjects.length === 0 && <li className="py-2 text-sm text-slate-500">No subjects yet.</li>}
          {c.subjects.map((s) => <li key={s.id} className="flex items-center justify-between gap-2 py-2 text-sm"><span><b>{s.code}</b> {s.name}</span>
            <button aria-label={`Remove ${s.name}`} className="btn-ghost px-2" onClick={() => act(() => api.del(C.url(`/college/classes/${id}/subjects/${s.id}`)), 'Subject removed from class')}><Trash2 size={14} /></button></li>)}
        </ul>
        <div className="flex flex-wrap gap-2">
          <select aria-label="Subject to add" className="min-w-0 flex-1" value={pickSubject} onChange={(e) => setPickSubject(e.target.value)}><option value="">Add a subject…</option>{free.map((s) => <option key={s.id} value={s.id}>{s.code} {s.name}</option>)}</select>
          <button className="btn-ghost" disabled={!pickSubject} onClick={() => act(() => api.post(C.url(`/college/classes/${id}/subjects`), C.body({ subject_ids: [Number(pickSubject)] })), 'Subject added').then(() => setPickSubject(''))}>Add to class</button>
        </div>
        {free.length === 0 && <p className="mt-2 text-xs text-slate-500">All subjects are already in this class. Create more in the Subjects tab.</p>}
      </section>

      <section className="card p-4">
        <h3 className="mb-2 font-semibold">Teachers</h3>
        <ul className="mb-3 divide-y divide-slate-200 dark:divide-slate-700">
          {c.assignments.length === 0 && <li className="py-2 text-sm text-slate-500">No teachers assigned yet.</li>}
          {c.assignments.map((a) => <li key={a.id} className="flex items-center justify-between gap-2 py-2 text-sm"><span><b>{a.teacher}</b> teaches {a.subject}{a.section ? ` (section ${a.section})` : ''}</span>
            <button aria-label="Remove assignment" className="btn-ghost px-2" onClick={() => act(() => api.del(C.url(`/college/teacher-assignments/${a.id}`)), 'Assignment removed')}><Trash2 size={14} /></button></li>)}
        </ul>
        <form className="grid grid-cols-1 gap-2 sm:grid-cols-4" onSubmit={(e) => { e.preventDefault(); act(() => api.post(C.url('/college/teacher-assignments'), C.body({ class_id: id, teacher_id: Number(as.teacher_id), subject_id: Number(as.subject_id), section_id: as.section_id ? Number(as.section_id) : null })), 'Teacher assigned').then(() => setAs({ ...as, subject_id: '' })) }}>
          <select aria-label="Teacher" required value={as.teacher_id} onChange={(e) => setAs({ ...as, teacher_id: e.target.value })}><option value="">Teacher…</option>{(teachers.data?.people || []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select>
          <select aria-label="Subject" required value={as.subject_id} onChange={(e) => setAs({ ...as, subject_id: e.target.value })}><option value="">Subject…</option>{c.subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select>
          <select aria-label="Section" value={as.section_id} onChange={(e) => setAs({ ...as, section_id: e.target.value })}><option value="">Whole class</option>{c.sections.map((s) => <option key={s.id} value={s.id}>Section {s.name}</option>)}</select>
          <button className="btn-primary">Assign teacher</button>
        </form>
      </section>

      <section className="card p-4">
        <h3 className="mb-2 font-semibold">Students ({c.students.length})</h3>
        <div className="mb-3 max-h-64 overflow-y-auto">
          <Table head={['Name', 'Email', 'Section', '']} empty={c.students.length === 0 && 'No students in this class yet.'}>
            {c.students.map((s) => <tr key={s.id} className="border-t border-slate-200 dark:border-slate-700"><td className="p-3">{s.name}</td><td>{s.email}</td><td>{s.section || '—'}</td>
              <td className="p-2 text-right"><button aria-label={`Remove ${s.name}`} className="btn-ghost px-2" onClick={() => act(() => api.del(C.url(`/college/classes/${id}/students/${s.id}`)), 'Student removed from class')}><Trash2 size={14} /></button></td></tr>)}
          </Table>
        </div>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
          <select aria-label="Section for new students" value={studentSection} onChange={(e) => setStudentSection(e.target.value)}><option value="">No section</option>{c.sections.map((s) => <option key={s.id} value={s.id}>Section {s.name}</option>)}</select>
          <select aria-label="Student without a class" className="sm:col-span-2" value="" onChange={(e) => e.target.value && act(() => api.post(C.url(`/college/classes/${id}/students`), C.body({ student_ids: [Number(e.target.value)], section_id: studentSection ? Number(studentSection) : null })), 'Student added')}>
            <option value="">Add a student without a class…</option>{unplaced.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.email})</option>)}</select>
        </div>
        <label className="label mt-3" htmlFor="emails">Or add many by email (comma or new line)</label>
        <textarea id="emails" rows={3} className="w-full" value={emails} onChange={(e) => setEmails(e.target.value)} />
        <button className="btn-ghost mt-2" disabled={!emails.trim()} onClick={() => act(() => api.post(C.url(`/college/classes/${id}/students`), C.body({ emails: emails.split(/[\s,;]+/).filter(Boolean), section_id: studentSection ? Number(studentSection) : null })),
          (r) => `${r.added} added${r.skipped.length ? `, ${r.skipped.length} skipped: ${r.skipped.slice(0, 3).map((s) => `${s.email} (${s.reason})`).join('; ')}` : ''}`).then(() => setEmails(''))}>Add students</button>
      </section>
    </div>
  )
}

function Classes({ C }) {
  const years = useFetch(C.url('/college/years'))
  const classes = useFetch(C.url('/college/classes'))
  const [open, setOpen] = useState(null)
  const [dlg, setDlg] = useState(null)
  const [f, setF] = useState({ name: '', academic_year_id: '', sections: 'A' })
  const [y, setY] = useState({ name: '', start_date: '', end_date: '' })
  if (open) return <><ErrorBox error={C.err} />{C.msg && <Notice tone="ok">{C.msg}</Notice>}<ClassDetail C={C} id={open} onBack={() => { setOpen(null); classes.reload() }} /></>
  const yl = years.data?.years || []
  const current = yl.find((x) => x.is_current)
  return (
    <div className="space-y-4">
      <ErrorBox error={C.err || classes.error} />{C.msg && <Notice tone="ok">{C.msg}</Notice>}
      <div className="flex flex-wrap items-center gap-2">
        <button className="btn-primary" onClick={() => { setF({ name: '', academic_year_id: current?.id || '', sections: 'A' }); setDlg('class') }} disabled={yl.length === 0}><Plus size={15} />New class</button>
        <button className="btn-ghost" onClick={() => setDlg('year')}>New academic year</button>
        <span className="text-sm text-slate-600 dark:text-slate-400">{current ? `Current year: ${current.name}` : 'Create an academic year before adding classes.'}</span>
      </div>
      {classes.loading && !classes.data ? <Spinner /> : (
        <Table head={['Class', 'Year', 'Sections', 'Students', '']} empty={classes.data?.classes.length === 0 && 'No classes yet.'}>
          {classes.data?.classes.map((c) => (
            <tr key={c.id} className="border-t border-slate-200 dark:border-slate-700"><td className="p-3 font-medium">{c.name}</td><td>{c.year}</td><td>{c.sections.map((s) => s.name).join(', ') || '—'}</td><td>{c.student_count}</td>
              <td className="space-x-1 whitespace-nowrap p-2 text-right"><button className="btn-ghost" onClick={() => setOpen(c.id)}>Manage</button>
                <button aria-label={`Delete ${c.name}`} className="btn-ghost px-2" onClick={() => window.confirm(`Delete class “${c.name}”?`) && C.run(async () => { await api.del(C.url(`/college/classes/${c.id}`)); classes.reload() }, 'Class deleted')}><Trash2 size={14} /></button></td></tr>))}
        </Table>
      )}
      {dlg === 'year' && (
        <Modal title="New academic year" onClose={() => setDlg(null)}>
          <form className="space-y-3" onSubmit={async (e) => { e.preventDefault(); const r = await C.run(() => api.post(C.url('/college/years'), C.body({ ...y, is_current: true })), 'Academic year created'); if (r) { setDlg(null); years.reload() } }}>
            <ErrorBox error={C.err} />
            <div><label className="label" htmlFor="yn">Name</label><input id="yn" required placeholder="2026-27" className="w-full" value={y.name} onChange={(e) => setY({ ...y, name: e.target.value })} /></div>
            <div className="grid grid-cols-2 gap-2"><div><label className="label" htmlFor="ys">Starts</label><input id="ys" type="date" className="w-full" value={y.start_date} onChange={(e) => setY({ ...y, start_date: e.target.value })} /></div>
              <div><label className="label" htmlFor="ye">Ends</label><input id="ye" type="date" className="w-full" value={y.end_date} onChange={(e) => setY({ ...y, end_date: e.target.value })} /></div></div>
            <p className="text-xs text-slate-500">The new year becomes the current year.</p>
            <div className="flex justify-end"><button className="btn-primary">Create year</button></div></form>
        </Modal>)}
      {dlg === 'class' && (
        <Modal title="New class" onClose={() => setDlg(null)}>
          <form className="space-y-3" onSubmit={async (e) => { e.preventDefault(); const r = await C.run(() => api.post(C.url('/college/classes'), C.body({ name: f.name, academic_year_id: Number(f.academic_year_id), sections: f.sections.split(',').map((s) => s.trim()).filter(Boolean) })), 'Class created'); if (r) { setDlg(null); classes.reload() } }}>
            <ErrorBox error={C.err} />
            <div><label className="label" htmlFor="cn">Class name</label><input id="cn" required placeholder="BCA Semester 5" className="w-full" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></div>
            <div><label className="label" htmlFor="cy">Academic year</label><select id="cy" required className="w-full" value={f.academic_year_id} onChange={(e) => setF({ ...f, academic_year_id: e.target.value })}>{yl.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></div>
            <div><label className="label" htmlFor="cs">Sections (comma separated, optional)</label><input id="cs" className="w-full" value={f.sections} onChange={(e) => setF({ ...f, sections: e.target.value })} /></div>
            <div className="flex justify-end"><button className="btn-primary">Create class</button></div></form>
        </Modal>)}
    </div>
  )
}

/* ----------------------------------------------------------------- Subjects */
function Subjects({ C }) {
  const { data, loading, error, reload } = useFetch(C.url('/college/subjects'))
  const [edit, setEdit] = useState(null)
  const blank = { name: '', code: '', semester: '', description: '' }
  const save = async (e) => {
    e.preventDefault()
    const b = C.body({ ...edit, semester: edit.semester === '' ? null : Number(edit.semester) })
    const r = await C.run(() => (edit.id ? api.patch(C.url(`/college/subjects/${edit.id}`), b) : api.post(C.url('/college/subjects'), b)), edit.id ? 'Subject updated' : 'Subject created')
    if (r) { setEdit(null); reload() }
  }
  return (
    <div className="space-y-4">
      <ErrorBox error={error || (!edit && C.err)} />{C.msg && <Notice tone="ok">{C.msg}</Notice>}
      <button className="btn-primary" onClick={() => { C.setErr(null); setEdit(blank) }}><Plus size={15} />New subject</button>
      {loading && !data ? <Spinner /> : (
        <Table head={['Code', 'Subject', 'Semester', 'Classes', '']} empty={data?.subjects.length === 0 && 'No subjects yet.'}>
          {data?.subjects.map((s) => (
            <tr key={s.id} className="border-t border-slate-200 dark:border-slate-700"><td className="p-3 font-medium">{s.code}</td><td>{s.name}</td><td>{s.semester ?? '—'}</td><td>{s.classes}</td>
              <td className="space-x-1 whitespace-nowrap p-2 text-right"><button aria-label={`Edit ${s.name}`} className="btn-ghost px-2" onClick={() => { C.setErr(null); setEdit({ ...s, semester: s.semester ?? '' }) }}><Pencil size={14} /></button>
                <button aria-label={`Delete ${s.name}`} className="btn-ghost px-2" onClick={() => window.confirm(`Delete subject “${s.name}”?`) && C.run(async () => { await api.del(C.url(`/college/subjects/${s.id}`)); reload() }, 'Subject deleted')}><Trash2 size={14} /></button></td></tr>))}
        </Table>
      )}
      {edit && (
        <Modal title={edit.id ? 'Edit subject' : 'New subject'} onClose={() => setEdit(null)}>
          <form className="space-y-3" onSubmit={save}><ErrorBox error={C.err} />
            <div className="grid grid-cols-3 gap-2"><div className="col-span-2"><label className="label" htmlFor="sn">Name</label><input id="sn" required className="w-full" value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></div>
              <div><label className="label" htmlFor="sc">Code</label><input id="sc" required className="w-full uppercase" value={edit.code} onChange={(e) => setEdit({ ...edit, code: e.target.value })} /></div></div>
            <div><label className="label" htmlFor="ss">Semester</label><input id="ss" type="number" min="1" max="12" className="w-full" value={edit.semester} onChange={(e) => setEdit({ ...edit, semester: e.target.value })} /></div>
            <div><label className="label" htmlFor="sd">Description</label><textarea id="sd" rows={3} className="w-full" value={edit.description || ''} onChange={(e) => setEdit({ ...edit, description: e.target.value })} /></div>
            <div className="flex justify-end"><button className="btn-primary">Save subject</button></div></form>
        </Modal>)}
    </div>
  )
}

/* ----------------------------------------------------------------- Teachers */
function Teachers({ C }) {
  const { data, loading, error, reload } = useFetch(C.url('/college/teacher-assignments'))
  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-600 dark:text-slate-400">Every teacher assignment in the college. Add or change assignments from a class (Classes → Manage). Teachers are created in the Admin Panel.</p>
      <ErrorBox error={error || C.err} />
      {loading && !data ? <Spinner /> : (
        <Table head={['Teacher', 'Subject', 'Class', 'Section', '']} empty={data?.assignments.length === 0 && 'No teacher assignments yet.'}>
          {data?.assignments.map((a) => (
            <tr key={a.id} className="border-t border-slate-200 dark:border-slate-700"><td className="p-3">{a.teacher}<div className="text-xs text-slate-500">{a.teacher_email}</div></td><td>{a.subject_code} {a.subject}</td><td>{a.class}</td><td>{a.section || 'All'}</td>
              <td className="p-2 text-right"><button aria-label="Remove assignment" className="btn-ghost px-2" onClick={() => C.run(async () => { await api.del(C.url(`/college/teacher-assignments/${a.id}`)); reload() }, 'Assignment removed')}><Trash2 size={14} /></button></td></tr>))}
        </Table>
      )}
    </div>
  )
}

export default function Academics() {
  const C = useCollege()
  const [tab, setTab] = useState('overview')
  useEffect(() => { C.setErr(null); C.setMsg(null) }, [tab]) // eslint-disable-line react-hooks/exhaustive-deps
  const tabs = [['overview', 'Overview'], ['classes', 'Classes'], ['subjects', 'Subjects'], ['teachers', 'Teacher assignments']]
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Academics</h1>
      {C.sup && (
        <div className="max-w-sm"><label className="label" htmlFor="inst">Institution</label>
          <select id="inst" className="w-full" value={C.tenant} onChange={(e) => C.setTenant(e.target.value)}><option value="">Select an institution…</option>{C.tenants.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select></div>
      )}
      {!C.ready ? <Notice>Choose an institution to manage its classes and subjects.</Notice> : (
        <>
          <div className="flex flex-wrap border-b border-slate-200 dark:border-slate-700" role="tablist">
            {tabs.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={`tab ${tab === k ? 'tab-active' : ''}`}>{l}</button>)}
          </div>
          <div key={C.tenant + tab}>
            {tab === 'overview' && <Overview C={C} />}
            {tab === 'classes' && <Classes C={C} />}
            {tab === 'subjects' && <Subjects C={C} />}
            {tab === 'teachers' && <Teachers C={C} />}
          </div>
        </>
      )}
    </div>
  )
}
