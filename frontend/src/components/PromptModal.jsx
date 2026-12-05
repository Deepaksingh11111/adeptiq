import { useState } from 'react'
import { ErrorBox, Modal } from './ui'

/** Small single-field form modal (used by Edit Mode and staff tools). */
export default function PromptModal({ title, label, initial = '', multiline, type = 'text', cta = 'Save', onSubmit, onClose }) {
  const [v, setV] = useState(initial)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const go = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try { await onSubmit(v); onClose() } catch (x) { setErr(x); setBusy(false) }
  }
  return (
    <Modal title={title} onClose={onClose}>
      <form onSubmit={go} className="space-y-3">
        <ErrorBox error={err} />
        <div>
          <label className="label" htmlFor="pm">{label}</label>
          {multiline ? <textarea id="pm" rows={5} className="w-full" value={v} onChange={(e) => setV(e.target.value)} autoFocus />
            : <input id="pm" type={type} className="w-full" value={v} onChange={(e) => setV(e.target.value)} autoFocus />}
        </div>
        <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={busy || !v.trim()}>{cta}</button></div>
      </form>
    </Modal>
  )
}
