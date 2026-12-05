import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Copy, Search } from 'lucide-react'
import { api } from '../api'
import { useDebounced, useFetch } from '../components/hooks'
import { Banner, ErrorBox, Modal, Spinner } from '../components/ui'

function Preview({ course, onClose, onForked }) {
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const fork = async () => {
    setBusy(true); setErr(null)
    try { const r = await api.post('/shared/clone', course.share_code && course._byCode ? { code: course.share_code } : { course_id: course.id }); onForked(r.course) } catch (x) { setErr(x); setBusy(false) }
  }
  const s = course.syllabus || {}
  return (
    <Modal title={course.title} onClose={onClose} wide>
      <ErrorBox error={err} />
      <p className="mb-3 text-sm text-slate-600 dark:text-slate-400">{course.description}</p>
      <div className="mb-3 text-xs text-slate-500">By {course.creator_name} · {course.stats.modules} modules · {course.stats.lessons} lessons{s.total_hours ? ` · ~${s.total_hours} h` : ''}</div>
      <ol className="mb-4 max-h-72 space-y-2 overflow-y-auto">
        {(s.units || []).map((u, i) => (
          <li key={i} className="rounded border border-slate-200 p-3 dark:border-slate-700"><div className="font-medium">{i + 1}. {u.title} <span className="text-xs text-slate-500">· {u.estimated_hours} h</span></div>
            <div className="mt-1 text-xs text-slate-500">{u.topics.join(' · ')}</div></li>
        ))}
      </ol>
      <p className="mb-3 text-xs text-slate-500">Forking creates your own copy with independent adaptive progress.</p>
      <div className="flex justify-end gap-2"><button className="btn-ghost" onClick={onClose}>Close</button><button className="btn-primary" disabled={busy} onClick={fork}><Copy size={15} />{busy ? 'Forking…' : 'Add to My Courses'}</button></div>
    </Modal>
  )
}

export default function SharedLibrary() {
  const nav = useNavigate()
  const [params] = useSearchParams()
  const [code, setCode] = useState(params.get('code') || '')
  const [q, setQ] = useState('')
  const dq = useDebounced(q)
  const { data, loading, error } = useFetch(`/shared/library?q=${encodeURIComponent(dq)}`)
  const [preview, setPreview] = useState(null)
  const [err, setErr] = useState(null)

  const lookup = async (c = code) => {
    setErr(null)
    try { const r = await api.get(`/shared/lookup/${encodeURIComponent(c.trim().toUpperCase())}`); setPreview({ ...r.course, _byCode: true }) } catch (x) { setErr(x) }
  }
  useEffect(() => { if (params.get('code')) lookup(params.get('code')) }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const openPublic = async (c) => { try { const r = await api.get(`/shared/lookup/${c.share_code}`); setPreview(r.course) } catch (x) { setErr(x) } }

  return (
    <div className="space-y-5">
      <div><h1 className="text-2xl font-semibold">Study Packs & Sharing</h1><p className="text-slate-600 dark:text-slate-400">Import a pack with an invite code, or fork one from the public library.</p></div>
      <div className="card flex flex-wrap items-end gap-2 p-4">
        <div className="min-w-56 flex-1"><label className="label" htmlFor="code">Invite code</label><input id="code" className="w-full uppercase tracking-widest" placeholder="ADQ-XXXX" value={code} onChange={(e) => setCode(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && code && lookup()} /></div>
        <button className="btn-primary" disabled={!code.trim()} onClick={() => lookup()}>Preview pack</button>
      </div>
      <ErrorBox error={err || error} />
      <div className="relative"><Search size={15} className="absolute left-3 top-3 text-slate-400" /><input className="w-full pl-9" placeholder="Search public packs" aria-label="Search public packs" value={q} onChange={(e) => setQ(e.target.value)} /></div>
      {loading && !data ? <Spinner /> : data?.courses.length === 0 ? <div className="card p-8 text-center text-slate-500">No public packs yet. Share one of your self-paced courses to start the library.</div> : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {data?.courses.map((c) => (
            <article key={c.id} className="card overflow-hidden">
              <Banner style={c.banner_style} className="h-16" />
              <div className="space-y-2 p-4"><div className="font-semibold">{c.title}</div><p className="line-clamp-2 text-sm text-slate-500">{c.description}</p>
                <div className="text-xs text-slate-500">By {c.creator_name} · {c.stats.modules} modules · {c.stats.lessons} lessons</div>
                <div className="flex gap-2">
                  <button className="btn-ghost flex-1" onClick={() => openPublic(c)}>Preview</button>
                  {c.already_have ? <button className="btn-ghost flex-1" onClick={() => nav(`/courses/${c.id}`)}>Open</button> : null}</div></div>
            </article>
          ))}
        </div>
      )}
      {preview && <Preview course={preview} onClose={() => setPreview(null)} onForked={(c) => nav(`/courses/${c.id}`)} />}
    </div>
  )
}
