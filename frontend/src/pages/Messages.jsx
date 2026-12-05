import { useEffect, useRef, useState } from 'react'
import { Send } from 'lucide-react'
import { api } from '../api'
import { useFetch } from '../components/hooks'
import { ErrorBox, Spinner, fmtDate, roleLabel } from '../components/ui'

export default function Messages() {
  const threads = useFetch('/messages')
  const contacts = useFetch('/messages/contacts')
  const [peer, setPeer] = useState(null)
  const [msgs, setMsgs] = useState([])
  const [text, setText] = useState('')
  const [err, setErr] = useState(null)
  const end = useRef(null)

  const load = async (p) => { try { setMsgs((await api.get(`/messages/${p.id}`)).messages) } catch (x) { setErr(x) } }
  useEffect(() => { if (peer) load(peer) }, [peer]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { end.current?.scrollIntoView() }, [msgs])
  const send = async (e) => {
    e.preventDefault(); setErr(null)
    try { await api.post('/messages', { recipient_id: peer.id, body: text }); setText(''); load(peer); threads.reload() } catch (x) { setErr(x) }
  }
  const list = contacts.data?.contacts || []
  const unread = Object.fromEntries((threads.data?.threads || []).map((t) => [t.user_id, t.unread]))

  return (
    <div className="space-y-3">
      <h1 className="text-2xl font-semibold">Messages</h1>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <aside className="card max-h-[60vh] overflow-y-auto p-2">
          {contacts.loading ? <Spinner /> : list.length === 0 ? <p className="p-4 text-sm text-slate-500">Direct messages connect you with people at your institution. Independent learners have no contacts yet.</p> : list.map((c) => (
            <button key={c.id} onClick={() => setPeer(c)} className={`flex w-full items-center justify-between rounded px-3 py-2 text-left text-sm ${peer?.id === c.id ? 'bg-brand-50' : 'hover:bg-slate-100 dark:hover:bg-slate-800'}`}>
              <span><div className="font-medium">{c.name}</div><div className="text-xs text-slate-500">{roleLabel(c.role)}</div></span>
              {unread[c.id] > 0 && <span className="rounded-full bg-brand-600 px-2 text-xs text-white">{unread[c.id]}</span>}
            </button>
          ))}
        </aside>
        <section className="card flex min-h-[50vh] flex-col md:col-span-2">
          {!peer ? <div className="m-auto text-sm text-slate-500">Select a person to start a conversation.</div> : (
            <>
              <div className="border-b border-slate-200 p-3 font-semibold dark:border-slate-800">{peer.name}</div>
              <div className="flex-1 space-y-2 overflow-y-auto p-3" aria-live="polite">
                {msgs.map((m) => <div key={m.id} className={`max-w-[80%] rounded-lg px-3 py-2 text-sm ${m.mine ? 'ml-auto bg-brand-600 text-white' : 'bg-slate-100 dark:bg-slate-800'}`}>{m.body}<div className={`text-[10px] ${m.mine ? 'text-white/80' : 'text-slate-500'}`}>{fmtDate(m.at)}</div></div>)}
                <div ref={end} />
              </div>
              <form onSubmit={send} className="flex gap-2 border-t border-slate-200 p-3 dark:border-slate-800"><input className="flex-1" aria-label="Message" placeholder="Write a message…" value={text} onChange={(e) => setText(e.target.value)} maxLength={4000} /><button className="btn-primary" disabled={!text.trim()}><Send size={15} />Send</button></form>
            </>
          )}
        </section>
      </div>
      <ErrorBox error={err} />
    </div>
  )
}
