import { Link } from 'react-router-dom'
import { Brain, Lightbulb } from 'lucide-react'
import { useFetch } from './hooks'
import { Spinner, masteryColor, pct } from './ui'

export default function MasteryWidget({ refreshKey }) {
  const { data, loading } = useFetch(`/dashboard/mastery?k=${refreshKey || 0}`)
  if (loading && !data) return <div className="card"><Spinner /></div>
  return (
    <section className="card p-4" aria-label="Knowledge mastery">
      <div className="mb-3 flex items-center justify-between"><h2 className="flex items-center gap-2 text-lg font-semibold"><Brain size={18} className="text-link" />Knowledge Mastery</h2><span className="text-2xl font-semibold">{pct(data?.overall)}</span></div>
      {data?.concepts.length === 0 && <p className="text-sm text-slate-500">Take a diagnostic or quiz and your concept mastery will appear here.</p>}
      <ul className="space-y-2">
        {data?.concepts.slice(0, 8).map((c) => (
          <li key={c.course_id + c.concept_tag}>
            <div className="flex justify-between text-sm"><span>{c.name} <span className="text-xs text-slate-500">· {c.course_title}</span></span><span className="font-medium">{pct(c.mastery)}</span></div>
            <div className="h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700"><div className={`h-full ${masteryColor(c.mastery)}`} style={{ width: `${c.mastery * 100}%` }} /></div>
          </li>
        ))}
      </ul>
      {data?.recommendations.length > 0 && (
        <div className="mt-4 rounded-lg bg-amber-50 p-3 dark:bg-amber-950/40">
          <div className="mb-1 flex items-center gap-2 text-sm font-semibold"><Lightbulb size={15} />Recommended next actions</div>
          <ul className="space-y-1 text-sm">{data.recommendations.map((r, i) => <li key={i}><Link className="text-link hover:underline" to={`/courses/${r.course_id}`}>{r.text}</Link></li>)}</ul>
        </div>
      )}
    </section>
  )
}
