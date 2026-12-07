import { useEffect } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import Layout from './components/Layout'
import { Spinner } from './components/ui'
import { useAuth } from './context/AuthContext'
import Landing from './pages/Landing'
import { Login, Register } from './pages/AuthPages'
import FirstLoginSetup from './pages/FirstLoginSetup'
import Home from './pages/Home'
import Dashboard from './pages/Dashboard'
import Courses from './pages/Courses'
import CoursePlayer from './pages/CoursePlayer'
import LessonReader from './pages/LessonReader'
import QuizPage from './pages/QuizPage'
import CourseStudio from './pages/CourseStudio'
import PublicQuiz from './pages/PublicQuiz'
import RevisionFeed from './pages/RevisionFeed'
import { QuizHistory, QuizReview } from './pages/QuizHistory'
import SharedLibrary from './pages/SharedLibrary'
import Profile from './pages/Profile'
import Settings from './pages/Settings'
import Messages from './pages/Messages'
import Admin from './pages/Admin'
import Academics from './pages/Academics'
import MyClasses from './pages/MyClasses'
import ClassWorkspace from './pages/ClassWorkspace'
import QuizBuilder from './pages/QuizBuilder'
import SubjectPage from './pages/SubjectPage'
import ClassQuizPage from './pages/ClassQuizPage'

/** Auth + forced-password-change + role guard. */
function Guard({ children, roles }) {
  const { user, loading, refresh } = useAuth()
  const loc = useLocation()
  useEffect(() => {
    const h = () => refresh()  // server says a password change is pending: re-sync the user
    window.addEventListener('adeptiq-pwd-required', h)
    return () => window.removeEventListener('adeptiq-pwd-required', h)
  }, [refresh])
  if (loading) return <Spinner />
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname + loc.search }} />
  if (user.must_change_password) return <Navigate to="/first-login-setup" replace />
  if (roles && !roles.includes(user.role)) return <Navigate to="/home" replace />
  return children
}

function Public({ children }) {
  const { user, loading } = useAuth()
  if (loading) return <Spinner />
  if (user) return <Navigate to={user.must_change_password ? '/first-login-setup' : '/home'} replace />
  return children
}

export default function App() {
  const g = (el, roles) => <Guard roles={roles}>{el}</Guard>
  return (
    <Routes>
      <Route path="/" element={<Public><Landing /></Public>} />
      <Route path="/login" element={<Public><Login /></Public>} />
      <Route path="/register" element={<Public><Register /></Public>} />
      <Route path="/q/:token" element={<PublicQuiz />} />
      <Route path="/first-login-setup" element={<FirstLoginSetup />} />
      <Route element={g(<Layout />)}>
        <Route path="/home" element={<Home />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/courses" element={<Courses />} />
        <Route path="/courses/:id" element={<CoursePlayer />} />
        <Route path="/courses/:id/lessons/:lid" element={<LessonReader />} />
        <Route path="/quiz/:aid" element={<QuizPage />} />
        <Route path="/course-studio" element={<CourseStudio />} />
        <Route path="/ai-studio" element={<Navigate to="/course-studio" replace />} />
        <Route path="/revision" element={<RevisionFeed />} />
        <Route path="/quiz-history" element={<QuizHistory />} />
        <Route path="/quiz-history/:kind/:id" element={<QuizReview />} />
        <Route path="/shared-library" element={<SharedLibrary />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="/messages" element={<Messages />} />
        <Route path="/academics" element={g(<Academics />, ['super_admin', 'college_admin'])} />
        <Route path="/teaching" element={g(<MyClasses />, ['teacher'])} />
        <Route path="/teaching/quizzes/:qid" element={g(<QuizBuilder />, ['teacher'])} />
        <Route path="/teaching/:aid" element={g(<ClassWorkspace />, ['teacher'])} />
        <Route path="/subjects/:sid" element={g(<SubjectPage />, ['classroom_student'])} />
        <Route path="/class-quiz/:qid" element={g(<ClassQuizPage />, ['classroom_student'])} />
        <Route path="/admin" element={g(<Admin />, ['super_admin', 'college_admin'])} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
