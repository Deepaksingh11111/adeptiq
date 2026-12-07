import { Link } from 'react-router-dom'
import { Clock, Target } from 'lucide-react'
import { useState } from 'react'
import { useFetch } from '../components/hooks'
import { usePractice } from '../components/PersonalHub'
import { ErrorBox, Spinner, masteryColor, pct } from '../components/ui'

function FlipCard({ c }) {
  const [flip, setFlip] = useState(false)
  return <button onClick={() => setFlip(!flip)} aria-label="Flip card" className="card flex min-h-[72px] items-center justify-center p-3 text-center text-sm hover:shadow-md">{flip ? c.back : c.front}</button>
}

/** Concept refreshers, flashcards and targeted practice for everything the student scored low on or is due to revisit. */
export default function RevisionFeed() {
  const { data, loading, error } = useFetch('/dashboard/revision-feed')
  const practice = usePractice()
  if (loading) return <Spinner />
  const items = data?.items || []
  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div><h1 className="text-2xl font-semibold">Revision feed</h1><p className="text-sm text-slate-500">Topics where your recent quiz scores were low or a review is due, with something to do about each one.</p></div>
      <ErrorBox error={error || practice.err} />
      {items.length === 0 && <div className="card p-6 text-sm text-slate-600 dark:text-slate-400">Nothing needs revising right now. Once you take a module quiz, any topic you score low on will appear here with flashcards and practice.</div>}
      {items.map((it) => (
        <section key={`${it.course_id}-${it.concept_tag}`} className="card space-y-3 p-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0"><h2 className="font-semibold">{it.name}</h2><div className="text-xs text-slate-500">{it.course_title}</div></div>
            <div className="w-40"><div className="flex justify-between text-xs"><span>Mastery</span><span className="font-semibold">{pct(it.mastery)}</span></div><div className="h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700"><div className={`h-full ${masteryColor(it.mastery)}`} style={{ width: `${it.mastery * 100}%` }} /></div></div>
          </div>
          <p className="flex items-center gap-1.5 text-sm text-slate-600 dark:text-slate-400">{it.overdue && <Clock size={14} className="text-amber-500" />}{it.reason}.</p>
          {it.refresher.length > 0 && <ul className="list-disc space-y-1 pl-5 text-sm">{it.refresher.map((r, k) => <li key={k}>{r}</li>)}</ul>}
          {it.flashcards.length > 0 && <div><div className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Flashcards (tap to flip)</div><div className="grid grid-cols-1 gap-2 sm:grid-cols-3">{it.flashcards.map((c, k) => <FlipCard key={k} c={c} />)}</div></div>}
          <div className="flex flex-wrap gap-2">
            <button className="btn-primary" disabled={practice.busy === `${it.course_id}:${it.concept_tag}`} onClick={() => practice.run(it.course_id, it.concept_tag)}><Target size={15} />{practice.busy === `${it.course_id}:${it.concept_tag}` ? 'Preparing…' : 'Practise this topic'}</button>
            {it.lesson && <Link className="btn-ghost" to={`/courses/${it.course_id}/lessons/${it.lesson.id}`}>Re-read: {it.lesson.title}</Link>}
          </div>
        </section>))}
    </div>
  )
}
