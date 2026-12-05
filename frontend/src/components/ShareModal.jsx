import { useEffect, useState } from 'react'
import { Copy, Download, RefreshCw } from 'lucide-react'
import { api, download } from '../api'
import { ErrorBox, Modal } from './ui'

export async function exportPack(course) {
  const blob = await api.blob(`/courses/${course.id}/export`)
  download(blob, `${course.title.toLowerCase().replace(/[^a-z0-9]+/g, '_')}.adeptiq.json`)
}

export default function ShareModal({ course, onClose }) {
  const [info, setInfo] = useState(null)
  const [err, setErr] = useState(null)
  const [copied, setCopied] = useState('')
  const call = (body = {}) => api.post(`/courses/${course.id}/share`, body).then(setInfo).catch(setErr)
  useEffect(() => { call() }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const link = info ? `${window.location.origin}${info.link_path}` : ''
  const copy = async (text, k) => { try { await navigator.clipboard.writeText(text); setCopied(k); setTimeout(() => setCopied(''), 1500) } catch { setErr(new Error('Copy failed — select and copy manually')) } }
  const classroom = course.course_type === 'classroom'
  return (
    <Modal title={`Share “${course.title}”`} onClose={onClose}>
      <ErrorBox error={err} />
      {info && (
        <div className="space-y-4">
          <div>
            <span className="label">Invite code</span>
            <div className="flex items-center gap-2"><code className="flex-1 rounded bg-slate-100 px-3 py-2 text-lg font-bold tracking-widest dark:bg-slate-800">{info.share_code}</code>
              <button className="btn-ghost" onClick={() => copy(info.share_code, 'c')}><Copy size={15} />{copied === 'c' ? 'Copied' : 'Copy'}</button>
              <button className="btn-ghost" aria-label="Generate a new code" title="Generate a new code (the old one stops working)" onClick={() => call({ rotate: true })}><RefreshCw size={15} /></button></div>
          </div>
          <div>
            <span className="label">Share link</span>
            <div className="flex gap-2"><input readOnly className="flex-1" value={link} onFocus={(e) => e.target.select()} /><button className="btn-ghost" onClick={() => copy(link, 'l')}>{copied === 'l' ? 'Copied' : 'Copy'}</button></div>
            <p className="mt-1 text-xs text-slate-500">Anyone signed in with this link or code can preview the syllabus and fork their own copy.</p>
          </div>
          {!classroom && (
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={info.is_public} onChange={(e) => call({ is_public: e.target.checked })} />List publicly in the Shared Library</label>
          )}
          {classroom && <p className="text-xs text-slate-500">Classroom packs can only be previewed or forked by staff of your institution.</p>}
          <button className="btn-ghost w-full" onClick={() => exportPack(course).catch(setErr)}><Download size={15} />Download .adeptiq.json pack</button>
        </div>
      )}
    </Modal>
  )
}
