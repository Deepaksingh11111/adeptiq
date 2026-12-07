import { useState } from 'react'
import { Link } from 'react-router-dom'
import { BookOpenCheck, Users } from 'lucide-react'
import { api } from '../api'
import { useFetch } from '../components/hooks'
import { ErrorBox, Modal, Spinner } from '../components/ui'

export default function MyClasses() {
  const { data, loading, error } = useFetch('/teaching/overview')
  const [open, setOpen] = useState(null)
  const [list, setList] = useState(null)
  const [err, setErr] = useState(null)
  const show = async (a) => {
    setOpen(a); setList(null); setErr(null)
    try { setList((await api.get(`/teaching/assignments/${a.id}/students`)).students) } catch (x) { setErr(x) }
  }
  if (loading && !data) return <Spinner />
  const t = data?.totals || {}
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">My classes</h1>
      <ErrorBox error={error} />
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[['Classes', t.classes], ['Subjects', t.subjects], ['Assignments', t.assignments], ['Students', t.students]].map(([k, v]) => (
          <div key={k} className="card p-4"><div className="text-sm text-slate-600 dark:text-slate-400">{k}</div><div className="mt-1 text-2xl font-semibold">{v ?? 0}</div></div>))}
      </div>
      {data?.assignments.length === 0 ? (
        <div className="card p-6 text-slate-600 dark:text-slate-400">You have not been assigned to any class yet. Ask your College Admin to assign you to a subject.</div>
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {data?.assignments.map((a) => (
            <article key={a.id} className="card p-4">
              <div className="text-xs font-semibold text-slate-500">{a.subject_code}</div>
              <h2 className="font-semibold">{a.subject}</h2>
              <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">{a.class}{a.section ? `, section ${a.section}` : ''}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Link to={`/teaching/${a.id}`} className="btn-primary"><BookOpenCheck size={15} />Materials &amp; quizzes</Link>
                <button className="btn-ghost" onClick={() => show(a)}><Users size={15} />{a.student_count} students</button>
              </div>
            </article>))}
        </div>
      )}
      {open && (
        <Modal title={`${open.subject}: ${open.class}${open.section ? ` ${open.section}` : ''}`} onClose={() => setOpen(null)} wide>
          <ErrorBox error={err} />
          {!list && !err ? <Spinner /> : list?.length === 0 ? <p className="text-sm text-slate-500">No students in this class yet.</p> : (
            <ul className="divide-y divide-slate-200 dark:divide-slate-700">{list?.map((s) => <li key={s.id} className="flex justify-between gap-3 py-2 text-sm"><span>{s.name}<span className="block text-xs text-slate-500">{s.email}</span></span><span className="text-slate-500">{s.section ? `Section ${s.section}` : ''}</span></li>)}</ul>)}
        </Modal>
      )}
    </div>
  )
}
