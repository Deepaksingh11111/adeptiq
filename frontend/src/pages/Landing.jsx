import { Link } from 'react-router-dom'
import { ArrowRight, FilePlus2, Gauge, Share2, School } from 'lucide-react'
import Logo from '../components/Logo'

const features = [
  [Gauge, 'Tracks what you actually know', 'Every quiz answer updates your mastery for that concept, so you can see which topics are solid and which need another pass.'],
  [FilePlus2, 'Build a course from a topic', 'Type a subject or paste your syllabus. You get units, lessons, flashcards and quizzes you can edit afterwards.'],
  [School, 'Works for college and for self-study', 'Follow the course your teacher set up, and keep your own courses in the same account.'],
  [Share2, 'Share a course with a code', 'Send a short invite code or a pack file. Your friend gets their own copy and their own progress.'],
]

const sample = [['Asymptotic notation', 86], ['Loop complexity', 64], ['Recurrence relations', 38]]

export default function Landing() {
  return (
    <div className="min-h-screen bg-white dark:bg-slate-950">
      <header className="border-b border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900">
        <div className="mx-auto flex h-20 max-w-6xl items-center justify-between gap-3 px-4">
          <Link to="/" aria-label="Adeptiq home"><Logo className="h-12 sm:h-14" /></Link>
          <div className="flex gap-2"><Link className="btn-ghost" to="/login">Sign in</Link><Link className="btn-primary hidden sm:inline-flex" to="/register">Create free account</Link></div>
        </div>
      </header>

      <section className="border-b border-slate-200 bg-brand-50 dark:border-slate-700">
        <div className="mx-auto grid max-w-6xl items-center gap-8 px-4 py-10 sm:py-14 lg:grid-cols-2">
          <div>
            <h1 className="text-3xl font-semibold leading-tight sm:text-4xl">A learning platform that adjusts to how you are doing</h1>
            <p className="mt-4 max-w-xl text-base text-slate-700 dark:text-slate-300">Adeptiq keeps track of your progress topic by topic. When a topic is weak you get a simpler lesson and more practice. When you already know it, you can skip ahead.</p>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link className="btn-primary px-5 py-2.5 text-base" to="/register">Create free account</Link>
              <Link className="btn-ghost px-5 py-2.5 text-base" to="/login">College sign in <ArrowRight size={16} /></Link>
            </div>
            <p className="mt-3 text-sm text-slate-600 dark:text-slate-400">No college code needed for a free account.</p>
          </div>
          <div className="card p-4 sm:p-5" aria-label="Example of the mastery view">
            <div className="mb-3 flex items-center justify-between"><h2 className="text-base font-semibold">Your mastery</h2><span className="text-xs text-slate-500">Example</span></div>
            <ul className="space-y-3">
              {sample.map(([name, v]) => (
                <li key={name}>
                  <div className="mb-1 flex justify-between text-sm"><span>{name}</span><span className="font-semibold">{v}%</span></div>
                  <div className="h-2 rounded-full bg-slate-200 dark:bg-slate-700"><div className={`h-full rounded-full ${v < 60 ? 'bg-amber-500' : 'bg-brand-600'}`} style={{ width: `${v}%` }} /></div>
                </li>
              ))}
            </ul>
            <div className="mt-4 border-l-4 border-brand-600 bg-brand-50 px-3 py-2 text-sm">Recurrence relations is below 60%. A short remedial lesson and practice set were added to your timeline.</div>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-10 sm:py-12">
        <h2 className="mb-6 text-2xl font-semibold">What you can do</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {features.map(([Icon, t, d]) => (
            <div key={t} className="card p-5">
              <Icon size={22} className="mb-3 text-link" aria-hidden="true" />
              <h3 className="font-semibold">{t}</h3>
              <p className="mt-1.5 text-sm leading-relaxed text-slate-600 dark:text-slate-400">{d}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="border-y border-slate-200 bg-slate-50 dark:border-slate-700 dark:bg-slate-900">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 sm:py-12 md:grid-cols-2">
          <div>
            <h2 className="text-xl font-semibold">If you study at a college</h2>
            <p className="mt-2 text-slate-700 dark:text-slate-300">Your college admin creates your account and gives you a temporary password. You will set your own password the first time you sign in. Teachers create courses, enrol batches and set assignments, and can see where each student is struggling.</p>
          </div>
          <div>
            <h2 className="text-xl font-semibold">If you study on your own</h2>
            <p className="mt-2 text-slate-700 dark:text-slate-300">Register with just an email. Generate as many courses as you like, set your own schedule, and import courses that other learners have shared with you.</p>
          </div>
        </div>
      </section>

      <footer className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-6 text-sm text-slate-600 dark:text-slate-400">
        <span>Adeptiq · Learning that evolves with you</span>
        <span className="flex gap-4"><Link className="text-link hover:underline" to="/login">Sign in</Link><Link className="text-link hover:underline" to="/register">Register</Link></span>
      </footer>
    </div>
  )
}
