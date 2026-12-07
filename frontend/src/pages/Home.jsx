import { Link } from 'react-router-dom'
import { ChevronRight } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useFetch } from '../components/hooks'
import { Banner, ProgressBar, Spinner, roleLabel } from '../components/ui'

function MySubjects() {
  const { data, loading } = useFetch('/teaching/my-subjects')
  if (loading) return <Spinner />
  if (!data?.placement) return <section className="card p-4 text-sm text-slate-600 dark:text-slate-400">You have not been placed in a class yet. Your College Admin will add you, and your subjects will appear here.</section>
  const p = data.placement
  return (
    <section>
      <h2 className="text-xl font-semibold">My subjects</h2>
      <p className="mb-3 text-sm text-slate-600 dark:text-slate-400">{p.class}{p.section ? `, section ${p.section}` : ''} · {p.year}</p>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {data.subjects.map((s) => <Link key={s.id} to={`/subjects/${s.id}`} className="card block p-4 transition-colors hover:border-brand-600"><div className="text-xs font-semibold text-slate-500">{s.code}</div><div className="font-semibold">{s.name}</div><div className="mt-1 text-sm text-slate-600 dark:text-slate-400">{s.teachers.length ? s.teachers.join(', ') : 'Teacher not assigned yet'}</div><div className="mt-2 text-xs font-semibold text-link">Study materials &amp; quizzes</div></Link>)}
      </div>
    </section>
  )
}

export default function Home() {
  const { user } = useAuth()
  const { data, loading } = useFetch('/courses?sort=accessed')
  const recent = (data?.courses || []).slice(0, 3)
  return (
    <div className="space-y-8">
      <section className="border-l-4 border-brand-600 bg-brand-50 px-4 py-5 sm:px-6">
        <h1 className="text-2xl font-semibold">Welcome back, {user.full_name.split(' ')[0]}</h1>
        <p className="mt-1 text-sm text-slate-700 dark:text-slate-300">{roleLabel(user.role)}{user.tenant_name ? ` at ${user.tenant_name}` : ', independent learner'}</p>
        <div className="mt-4 flex flex-wrap gap-2"><Link to="/dashboard" className="btn-primary">Go to dashboard</Link><Link to="/course-studio" className="btn-ghost">Create a course</Link></div>
      </section>

      {user.role === 'classroom_student' && <MySubjects />}

      <section>
        <div className="mb-3 flex items-center justify-between gap-3"><h2 className="text-xl font-semibold">Continue learning</h2><Link to="/courses" className="text-sm font-semibold text-link hover:underline">All my courses</Link></div>
        {loading ? <Spinner /> : recent.length === 0 ? (
          <div className="card p-6 text-slate-600 dark:text-slate-400">You have no courses yet. <Link className="font-semibold text-link hover:underline" to="/course-studio">Create your first course</Link> or <Link className="font-semibold text-link hover:underline" to="/shared-library">look for a shared one</Link>.</div>
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {recent.map((c) => (
              <Link key={c.id} to={`/courses/${c.id}`} className="card block overflow-hidden transition-colors hover:border-brand-600">
                <Banner style={c.banner_style} className="h-20" />
                <div className="p-4"><div className="font-semibold leading-snug">{c.title}</div><div className="mt-3"><ProgressBar value={c.progress_pct} label={`${Math.round(c.progress_pct)}% complete`} /></div></div>
              </Link>
            ))}
          </div>
        )}
      </section>

      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {[['/course-studio', 'Course Studio', 'Turn a topic or a syllabus into a full course.'], ['/shared-library', 'Study Packs & Sharing', 'Import a course with an invite code, or share yours.']].map(([to, t, d]) => (
          <Link key={to} to={to} className="card flex items-center justify-between gap-3 p-4 transition-colors hover:border-brand-600">
            <span><span className="block font-semibold">{t}</span><span className="text-sm text-slate-600 dark:text-slate-400">{d}</span></span>
            <ChevronRight size={18} className="shrink-0 text-slate-400" aria-hidden="true" />
          </Link>
        ))}
      </section>
    </div>
  )
}
