import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { RotateCcw } from 'lucide-react'
import { api } from '../api'
import QuizTaker from '../components/QuizTaker'
import { DownloadResult, ReviewItem, ScoreCard, WeakTopics } from '../components/QuizKit'
import { ErrorBox, Notice, Spinner } from '../components/ui'

export default function ClassQuizPage() {
  const { qid } = useParams()
  const [round, setRound] = useState(0)          // bumping this starts a clean attempt without reloading the page
  return <ClassQuizRunner key={`${qid}-${round}`} qid={qid} again={() => setRound((r) => r + 1)} />
}

function ClassQuizRunner({ qid, again }) {
  const nav = useNavigate()
  const [quiz, setQuiz] = useState(null)
  const [err, setErr] = useState(null)
  const [result, setResult] = useState(null)

  useEffect(() => { api.get(`/teaching/class-quizzes/${qid}/start`).then(setQuiz).catch(setErr) }, [qid])

  if (err && !quiz) return <div className="mx-auto max-w-xl space-y-3"><ErrorBox error={err} /><button className="btn-ghost" onClick={() => nav(-1)}>Go back</button></div>
  if (!quiz) return <Spinner label="Loading quiz…" />
  const back = `/subjects/${quiz.quiz.subject_id}`

  if (result) {
    const r = result.data
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        {result.auto && <Notice tone="warn">Time was up, so your quiz was submitted automatically. Questions you had not answered count as incorrect.</Notice>}
        <ScoreCard title={quiz.quiz.title} score={r.score_pct} correct={r.correct} total={r.total} />
        <WeakTopics items={r.weak_topics} />
        <div className="flex flex-wrap items-start gap-2">
          <button className="btn-primary" onClick={again}><RotateCcw size={15} />Retake</button>
          <DownloadResult path={`/attempts/class/${r.attempt_id}/report`} />
          <Link className="btn-ghost" to={back}>Back to {quiz.quiz.subject}</Link>
          <Link className="btn-ghost" to="/quiz-history">Quiz history</Link>
        </div>
        <p className="text-xs text-slate-500">Your answers and score were sent to your teacher and saved in your Quiz History.</p>
        <div className="space-y-3">{r.details.map((d, k) => <ReviewItem key={d.question_id} d={d} n={k + 1} />)}</div>
      </div>
    )
  }
  return (
    <QuizTaker title={quiz.quiz.title} description={quiz.quiz.description} questions={quiz.questions} timeLimitMin={quiz.quiz.time_limit_min}
      submitFn={(answers, time_s) => api.post(`/teaching/class-quizzes/${qid}/submit`, { answers, time_s })}
      onResult={(data, auto) => setResult({ data, auto })} />
  )
}
