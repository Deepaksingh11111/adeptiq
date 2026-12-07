import { useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import HistoryList from '../components/HistoryList'
import { AttemptReview } from '../components/QuizKit'
import { useFetch } from '../components/hooks'
import { ErrorBox, Spinner } from '../components/ui'

export function QuizHistory() {
  const [sp] = useSearchParams()
  const course = sp.get('course')
  const { data, error, loading } = useFetch(`/attempts${course ? `?course_id=${encodeURIComponent(course)}` : ''}`)
  const [filter, setFilter] = useState('all')
  if (loading) return <Spinner />
  const rows = (data?.attempts || []).filter((a) => filter === 'all' || a.kind === filter)
  const s = data?.summary
  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div><h1 className="text-2xl font-semibold">Quiz history</h1><p className="text-sm text-slate-500">Every quiz you have submitted is saved here. Open one to review your answers or download the result again.</p></div>
      <ErrorBox error={error} />
      {s && (
        <div className="grid grid-cols-3 gap-3 text-center">
          {[['Quizzes taken', s.count], ['Average score', s.average == null ? '—' : `${Math.round(s.average)}%`], ['Best score', s.best == null ? '—' : `${Math.round(s.best)}%`]].map(([l, v]) => (
            <div key={l} className="card p-3"><div className="text-xl font-semibold">{v}</div><div className="text-xs text-slate-500">{l}</div></div>))}
        </div>
      )}
      <div className="card p-4">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="font-semibold">Attempts</h2>
          {!course && <select aria-label="Filter" className="w-auto text-sm" value={filter} onChange={(e) => setFilter(e.target.value)}><option value="all">All quizzes</option><option value="course">Course quizzes</option><option value="class">Class quizzes</option></select>}
        </div>
        <HistoryList attempts={rows} />
      </div>
    </div>
  )
}

export function QuizReview() {
  const { kind, id } = useParams()
  const { data, error, loading } = useFetch(`/attempts/${kind}/${id}`)
  if (loading) return <Spinner />
  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <Link to="/quiz-history" className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-link"><ArrowLeft size={14} />Quiz history</Link>
      <ErrorBox error={error} />
      {data && <AttemptReview snapshot={data.snapshot} reportPath={`/attempts/${kind}/${id}/report`} />}
    </div>
  )
}
