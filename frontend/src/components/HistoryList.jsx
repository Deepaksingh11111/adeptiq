import { Link } from 'react-router-dom'
import { FileText } from 'lucide-react'
import { fmtDate } from './ui'

const scoreTone = (s) => (s >= 85 ? 'text-emerald-600' : s >= 60 ? 'text-amber-500' : 'text-red-600')
const kindLabel = { module: 'Module quiz', diagnostic: 'Diagnostic', practice: 'Practice', class: 'Class quiz' }

/** Rows of saved quiz attempts. Each opens the full review, where the result can be downloaded again. */
export default function HistoryList({ attempts }) {
  if (!attempts.length) return <p className="text-sm text-slate-500">No quizzes yet. Finish a module and press Attempt Quiz to take your first one.</p>
  return (
    <ul className="divide-y divide-slate-100 dark:divide-slate-800">
      {attempts.map((a) => (
        <li key={`${a.kind}-${a.id}`}>
          <Link to={`/quiz-history/${a.kind}/${a.id}`} className="flex items-center gap-3 py-3 hover:bg-slate-50 dark:hover:bg-slate-800/60 sm:px-2">
            <FileText size={18} className="shrink-0 text-slate-400" />
            <div className="min-w-0 flex-1">
              <div className="truncate font-medium">{a.title}</div>
              <div className="truncate text-xs text-slate-500">{kindLabel[a.quiz_kind] || 'Quiz'} · {a.context} · {fmtDate(a.submitted_at)}</div>
              {a.weak_topics?.length > 0 && <div className="truncate text-xs text-amber-700 dark:text-amber-300">Revisit: {a.weak_topics.join(', ')}</div>}
            </div>
            <div className="text-right">
              <div className={`text-lg font-semibold ${scoreTone(a.score_pct)}`}>{Math.round(a.score_pct)}%</div>
              {a.total != null && <div className="text-xs text-slate-500">{a.correct}/{a.total}</div>}
            </div>
          </Link>
        </li>
      ))}
    </ul>
  )
}
