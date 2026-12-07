import { useState } from 'react'
import { CheckCircle2, Download, Loader2, XCircle } from 'lucide-react'
import { api, download } from '../api'
import { ErrorBox } from './ui'

export const LETTERS = 'ABCDEFGH'
export const TYPE_LABEL = { mcq: 'Multiple choice', fill: 'Fill in the blank', match: 'Match the following' }
export const prettyTag = (t) => String(t || '').replace(/_/g, ' ')

/** Has the student given a usable answer to this question? (match needs every row filled in) */
export function isAnswered(q, v) {
  if (q.qtype === 'fill') return typeof v === 'string' && v.trim() !== ''
  if (q.qtype === 'match') return Array.isArray(v) && v.length === q.left.length && v.every((x) => x !== null && x !== undefined && x !== '')
  return v !== null && v !== undefined
}

/** Is there anything at all to send for this question? (a partly matched question is still sent) */
export function hasAnyAnswer(q, v) {
  if (q.qtype === 'match') return Array.isArray(v) && v.some((x) => x !== null && x !== undefined)
  return isAnswered(q, v)
}

/** The interactive input for one question of any of the three formats. `value` is the canonical answer. */
export function QuestionInput({ q, value, onChange, disabled }) {
  if (q.qtype === 'fill') {
    const parts = q.prompt.split(/_{3,}/)
    return (
      <div className="space-y-3">
        <p className="text-lg font-semibold">
          {parts[0]}
          <input aria-label="Your answer" disabled={disabled} value={value || ''} maxLength={200} autoComplete="off" spellCheck="false"
            onChange={(e) => onChange(e.target.value)} placeholder="type here"
            className="mx-1 inline-block w-44 border-0 border-b-2 border-brand-600 bg-brand-50 px-2 py-0.5 text-center text-base font-semibold text-slate-900 focus:outline-none focus:ring-0 dark:bg-slate-800 dark:text-slate-100" />
          {parts.slice(1).join(' ____ ')}
        </p>
      </div>
    )
  }
  if (q.qtype === 'match') {
    const v = Array.isArray(value) ? value : q.left.map(() => null)
    const set = (k, raw) => { const n = [...v]; n[k] = raw === '' ? null : Number(raw); onChange(n) }
    return (
      <div className="space-y-3">
        <h2 className="text-lg font-semibold">{q.prompt}</h2>
        <div className="rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-700">
          <div className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Choose from</div>
          <ul className="space-y-1">{q.right.map((r, k) => <li key={k} className="flex gap-2"><span className="w-5 shrink-0 font-semibold text-brand-700">{LETTERS[k]}</span><span>{r}</span></li>)}</ul>
        </div>
        <ul className="space-y-2">
          {q.left.map((l, k) => (
            <li key={k} className="flex flex-col gap-2 rounded-lg border border-slate-200 p-3 text-sm sm:flex-row sm:items-center sm:justify-between dark:border-slate-700">
              <span className="font-medium"><span className="mr-2 text-slate-500">{k + 1}.</span>{l}</span>
              <select aria-label={`Match for item ${k + 1}`} disabled={disabled} value={v[k] ?? ''} onChange={(e) => set(k, e.target.value)}
                className="rounded border border-slate-300 bg-white px-2 py-1.5 text-sm sm:w-40 dark:border-slate-600 dark:bg-slate-800">
                <option value="">Select…</option>
                {q.right.map((_, j) => <option key={j} value={j}>{LETTERS[j]}</option>)}
              </select>
            </li>
          ))}
        </ul>
      </div>
    )
  }
  return (
    <div className="space-y-3">
      <h2 className="text-lg font-semibold">{q.prompt}</h2>
      <div role="radiogroup" aria-label="Answer options" className="space-y-2">
        {q.options.map((o, k) => (
          <label key={k} className={`flex cursor-pointer items-center gap-3 rounded-lg border p-3 text-sm transition ${value === k ? 'border-brand-600 bg-brand-50 dark:bg-slate-800' : 'border-slate-200 hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800'}`}>
            <input type="radio" name={`q${q.id}`} className="accent-brand-600" checked={value === k} disabled={disabled} onChange={() => onChange(k)} />
            <span className="w-5 shrink-0 font-semibold text-slate-500">{LETTERS[k]}</span><span>{o}</span>
          </label>
        ))}
      </div>
    </div>
  )
}

const Mark = ({ ok, answered }) => ok
  ? <CheckCircle2 className="mt-0.5 shrink-0 text-emerald-600" size={18} aria-label="Correct" />
  : <XCircle className={`mt-0.5 shrink-0 ${answered ? 'text-red-600' : 'text-slate-400'}`} size={18} aria-label={answered ? 'Incorrect' : 'Not answered'} />

/** One reviewed question (after submission): what was chosen, what was right, and why. Works for all three formats. */
export function ReviewItem({ d, n }) {
  const t = d.qtype || 'mcq'
  return (
    <div className="card p-4">
      <div className="mb-2 flex items-start gap-2">
        <Mark ok={d.is_correct} answered={d.answered} />
        <div className="min-w-0 flex-1">
          <div className="mb-0.5 text-xs text-slate-500">{n ? `Question ${n} · ` : ''}{TYPE_LABEL[t]}{d.concept_tag ? ` · ${prettyTag(d.concept_tag)}` : ''}{!d.answered ? ' · not answered' : ''}</div>
          <div className="font-medium">{d.prompt}</div>
        </div>
      </div>
      {t === 'mcq' && (
        <ul className="ml-7 space-y-1 text-sm">
          {d.options.map((o, k) => (
            <li key={k} className={k === d.correct_index ? 'font-semibold text-emerald-700 dark:text-emerald-400' : k === d.chosen_index ? 'text-red-600 line-through' : ''}>
              <span className="mr-2 text-slate-500">{LETTERS[k]}.</span>{o}{k === d.chosen_index ? '  (your answer)' : ''}
            </li>
          ))}
        </ul>
      )}
      {t === 'fill' && (
        <div className="ml-7 space-y-1 text-sm">
          <div>Your answer: <span className={d.is_correct ? 'font-semibold text-emerald-700 dark:text-emerald-400' : 'text-red-600'}>{d.your_answer || '(blank)'}</span></div>
          {!d.is_correct && <div>Correct answer: <span className="font-semibold text-emerald-700 dark:text-emerald-400">{d.correct_answer}</span></div>}
          {d.is_correct && d.accepted?.length > 1 && <div className="text-slate-500">Also accepted: {d.accepted.slice(1).join(', ')}</div>}
        </div>
      )}
      {t === 'match' && (
        <div className="ml-7 overflow-x-auto">
          <table className="w-full min-w-[420px] text-left text-sm">
            <thead><tr className="text-xs text-slate-500"><th className="py-1 pr-3">Item</th><th className="py-1 pr-3">Your match</th><th className="py-1">Correct match</th></tr></thead>
            <tbody>{d.pairs.map((p, k) => (
              <tr key={k} className="border-t border-slate-100 dark:border-slate-800">
                <td className="py-1 pr-3">{p.left}</td>
                <td className={`py-1 pr-3 ${p.ok ? 'font-semibold text-emerald-700 dark:text-emerald-400' : 'text-red-600'}`}>{p.your || '(blank)'}</td>
                <td className="py-1">{p.correct}</td>
              </tr>))}</tbody>
          </table>
        </div>
      )}
      {d.explanation && <p className="ml-7 mt-2 text-sm text-slate-600 dark:text-slate-400">{d.explanation}</p>}
    </div>
  )
}

export function ScoreCard({ title, subtitle, score, correct, total }) {
  const tone = score >= 85 ? 'text-emerald-600' : score >= 60 ? 'text-amber-500' : 'text-red-600'
  return (
    <div className="card p-6 text-center">
      <div className="text-sm text-slate-500">{title}</div>
      {subtitle && <div className="text-xs text-slate-400">{subtitle}</div>}
      <div className={`my-2 text-5xl font-semibold ${tone}`}>{Math.round(score)}%</div>
      <div className="text-slate-600 dark:text-slate-400">{correct} of {total} correct</div>
    </div>
  )
}

export function WeakTopics({ items }) {
  if (!items?.length) return null
  return (
    <div className="card p-4">
      <h2 className="mb-2 font-semibold">Topics to revisit</h2>
      <div className="flex flex-wrap gap-2">{items.map((w) => <span key={w.concept} className="chip bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200">{w.label} · {w.pct}%</span>)}</div>
    </div>
  )
}

/** Downloads the result report from `path` (PDF by default; an HTML copy is one click away). */
export function DownloadResult({ path, className = 'btn-ghost', label = 'Download result' }) {
  const [busy, setBusy] = useState(null)
  const [err, setErr] = useState(null)
  const go = async (fmt) => {
    setBusy(fmt); setErr(null)
    try { const { blob, filename } = await api.file(`${path}${path.includes('?') ? '&' : '?'}format=${fmt}`); download(blob, filename) }
    catch (x) { setErr(x) } finally { setBusy(null) }
  }
  return (
    <div className="inline-flex flex-col gap-1">
      <div className="inline-flex items-center gap-2">
        <button className={className} disabled={!!busy} onClick={() => go('pdf')}>{busy === 'pdf' ? <Loader2 size={15} className="animate-spin" /> : <Download size={15} />}{label}</button>
        <button className="text-xs text-slate-500 underline hover:text-link" disabled={!!busy} onClick={() => go('html')}>{busy === 'html' ? 'Preparing…' : 'HTML copy'}</button>
      </div>
      <ErrorBox error={err} />
    </div>
  )
}

/** A saved attempt, rebuilt from its snapshot: score, weak topics and every question reviewed. */
export function AttemptReview({ snapshot, reportPath, header }) {
  const m = snapshot.meta || {}
  return (
    <div className="space-y-4">
      <ScoreCard title={m.title || 'Quiz'} subtitle={[m.course_title || m.subject, m.module_title, m.student_name].filter(Boolean).join(' · ')} score={m.score_pct || 0} correct={m.correct || 0} total={m.total || 0} />
      {header}
      <WeakTopics items={snapshot.weak_topics} />
      {reportPath && <div><DownloadResult path={reportPath} /></div>}
      <div className="space-y-3">{(snapshot.items || []).map((d, k) => <ReviewItem key={`${d.question_id}-${k}`} d={d} n={k + 1} />)}</div>
    </div>
  )
}
