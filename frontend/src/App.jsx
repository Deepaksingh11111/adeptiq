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
import AIStudio from './pages/AIStudio'
import SharedLibrary from './pages/SharedLibrary'
import Profile from './pages/Profile'
import Settings from './pages/Settings'
import Messages from './pages/Messages'
import Admin from './pages/Admin'
import Academics from './pages/Academics'
import MyClasses from './pages/MyClasses'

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
      <Route path="/first-login-setup" element={<FirstLoginSetup />} />
      <Route element={g(<Layout />)}>
        <Route path="/home" element={<Home />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/courses" element={<Courses />} />
        <Route path="/courses/:id" element={<CoursePlayer />} />
        <Route path="/courses/:id/lessons/:lid" element={<LessonReader />} />
        <Route path="/quiz/:aid" element={<QuizPage />} />
        <Route path="/ai-studio" element={<AIStudio />} />
        <Route path="/shared-library" element={<SharedLibrary />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="/messages" element={<Messages />} />
        <Route path="/academics" element={g(<Academics />, ['super_admin', 'college_admin'])} />
        <Route path="/teaching" element={g(<MyClasses />, ['teacher'])} />
        <Route path="/admin" element={g(<Admin />, ['super_admin', 'college_admin'])} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
