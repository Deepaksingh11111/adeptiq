import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { Bell, ChevronDown, KeyRound, LifeBuoy, LogOut, Menu, MessageSquare, Moon, Pencil, Settings, Sun, User, X } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import Logo from './Logo'
import { Avatar, fmtDate, roleLabel } from './ui'

function useOutside(ref, fn) {
  useEffect(() => {
    const h = (e) => ref.current && !ref.current.contains(e.target) && fn()
    document.addEventListener('mousedown', h)
    return () => document.removeEventListener('mousedown', h)
  }, [ref, fn])
}

const iconBtn = 'relative flex h-9 w-9 items-center justify-center rounded hover:bg-white/15'
const countBadge = 'absolute right-0 top-0 flex h-4 min-w-4 items-center justify-center rounded-full bg-white px-1 text-[10px] font-bold text-navy'

function Notifications({ data, reload }) {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  useOutside(ref, () => setOpen(false))
  const toggle = async () => {
    setOpen(!open)
    if (!open && data.unread) { try { await api.post('/notifications/read-all'); setTimeout(reload, 1500) } catch { /* ignore */ } }
  }
  return (
    <div className="sm:relative" ref={ref}>
      <button onClick={toggle} aria-label={`Notifications (${data.unread} unread)`} aria-expanded={open} className={iconBtn}>
        <Bell size={18} />
        {data.unread > 0 && <span className={countBadge}>{data.unread}</span>}
      </button>
      {open && (
        <div className="fixed inset-x-2 top-12 z-40 rounded-lg border border-slate-200 bg-white p-2 text-slate-800 shadow-lg dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 sm:absolute sm:inset-x-auto sm:right-0 sm:top-full sm:mt-2 sm:w-80">
          <div className="px-2 py-1 text-sm font-semibold">Notifications</div>
          {data.items.length === 0 && <div className="p-3 text-sm text-slate-500">You're all caught up.</div>}
          <ul className="max-h-72 overflow-y-auto">
            {data.items.map((n) => <li key={n.id} className={`rounded px-2 py-2 text-sm ${n.is_read ? '' : 'bg-brand-50'}`}>{n.text}<div className="text-xs text-slate-500">{fmtDate(n.created_at)}</div></li>)}
          </ul>
        </div>
      )}
    </div>
  )
}

function UserMenu() {
  const { user, logout } = useAuth()
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  const nav = useNavigate()
  useOutside(ref, () => setOpen(false))
  const item = 'flex items-center gap-2 rounded px-3 py-2.5 text-sm hover:bg-slate-100 dark:hover:bg-slate-800'
  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen(!open)} className="flex h-9 items-center gap-1.5 rounded pl-1 pr-1.5 hover:bg-white/15" aria-haspopup="menu" aria-expanded={open} aria-label="Account menu">
        <Avatar user={user} size={26} /><span className="hidden max-w-32 truncate text-sm md:inline">{user.full_name}</span><ChevronDown size={14} />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 top-full z-40 mt-2 w-60 rounded-lg border border-slate-200 bg-white p-1 text-slate-800 shadow-lg dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100">
          <div className="border-b border-slate-200 px-3 py-2 dark:border-slate-700"><div className="truncate text-sm font-semibold">{user.full_name}</div><div className="text-xs text-slate-500">{roleLabel(user.role)}</div></div>
          <Link to="/profile" onClick={() => setOpen(false)} className={item}><User size={15} />Profile</Link>
          <Link to="/settings" onClick={() => setOpen(false)} className={item}><Settings size={15} />Preferences / Settings</Link>
          <Link to="/settings#password" onClick={() => setOpen(false)} className={item}><KeyRound size={15} />Change Password</Link>
          <button onClick={async () => { await logout(); nav('/login') }} className={`${item} w-full text-left`}><LogOut size={15} />Log out</button>
        </div>
      )}
    </div>
  )
}

export default function Layout() {
  const { user, isAdmin, isStaff, editMode, setEditMode } = useAuth()
  const { theme, toggle } = useTheme()
  const [notes, setNotes] = useState({ unread: 0, unread_messages: 0, items: [] })
  const [menu, setMenu] = useState(false)
  const loc = useLocation()
  const load = () => api.get('/notifications').then(setNotes).catch(() => {})
  useEffect(() => { load(); const t = setInterval(load, 60000); return () => clearInterval(t) }, [])
  useEffect(() => { setMenu(false) }, [loc.pathname])

  const links = [['/home', 'Home'], ['/dashboard', 'Dashboard'], ['/courses', 'My Courses'], ['/course-studio', 'Course Studio'], ['/shared-library', 'Study Packs & Sharing'], ...(['classroom_student', 'self_student'].includes(user.role) ? [['/revision', 'Revision'], ['/quiz-history', 'Quiz History']] : []), ...(user.role === 'teacher' ? [['/teaching', 'My Classes']] : []), ...(isAdmin ? [['/academics', 'Academics'], ['/admin', 'Admin Panel']] : [])]
  return (
    <div className="flex min-h-screen flex-col">
      <div className="bg-navy text-white">
        <div className="mx-auto flex h-11 max-w-7xl items-center justify-between gap-2 px-3 text-sm sm:px-4">
          <div className="flex min-w-0 items-center gap-2 text-white/85"><LifeBuoy size={15} className="shrink-0" /><span className="truncate"><span className="sm:hidden">Support</span><span className="hidden sm:inline">Support: support@adeptiq.app</span><span className="hidden md:inline"> · All systems operational</span></span></div>
          <div className="flex shrink-0 items-center gap-0.5 sm:gap-1">
            <div className="mr-1 flex items-center gap-2 text-xs sm:mr-2" title="Edit Mode lets you customise modules and lessons of courses you own">
              <Pencil size={13} aria-hidden="true" /><span id="edit-mode-label" className="hidden sm:inline">Edit Mode</span>
              <button role="switch" aria-checked={editMode} aria-labelledby="edit-mode-label" aria-label="Edit Mode" onClick={() => setEditMode(!editMode)} className={`relative h-5 w-9 rounded-full transition-colors ${editMode ? 'bg-white' : 'bg-white/30'}`}>
                <span className={`absolute top-0.5 h-4 w-4 rounded-full transition-all ${editMode ? 'left-[18px] bg-navy' : 'left-0.5 bg-white'}`} />
              </button>
            </div>
            <button onClick={toggle} aria-label="Toggle theme" className={iconBtn}>{theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}</button>
            <Notifications data={notes} reload={load} />
            <Link to="/messages" aria-label={`Messages (${notes.unread_messages} unread)`} className={iconBtn}>
              <MessageSquare size={18} />
              {notes.unread_messages > 0 && <span className={countBadge}>{notes.unread_messages}</span>}
            </Link>
            <UserMenu />
          </div>
        </div>
      </div>

      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-3 px-3 sm:h-[68px] sm:px-4">
          <Link to="/home" className="shrink-0 py-1"><Logo className="h-10 sm:h-12" /></Link>
          <nav className="hidden h-full lg:flex" aria-label="Main">
            {links.map(([to, label]) => (
              <NavLink key={to} to={to} className={({ isActive }) => `flex h-full items-center border-b-2 px-3 text-sm font-semibold ${isActive ? 'border-brand-600 text-slate-900 dark:text-white' : 'border-transparent text-slate-600 hover:border-slate-300 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'}`}>{label}</NavLink>
            ))}
          </nav>
          <button className="btn-ghost px-2.5 lg:hidden" aria-label={menu ? 'Close menu' : 'Open menu'} aria-expanded={menu} onClick={() => setMenu(!menu)}>{menu ? <X size={20} /> : <Menu size={20} />}<span className="text-sm">Menu</span></button>
        </div>
        {menu && (
          <nav className="border-t border-slate-200 bg-white lg:hidden dark:border-slate-700 dark:bg-slate-900" aria-label="Main">
            {links.map(([to, label]) => (
              <NavLink key={to} to={to} className={({ isActive }) => `block border-l-4 px-4 py-3 text-[15px] font-semibold ${isActive ? 'border-brand-600 bg-brand-50 text-slate-900 dark:text-white' : 'border-transparent text-slate-700 dark:text-slate-300'}`}>{label}</NavLink>
            ))}
          </nav>
        )}
      </header>

      {editMode && <div className="bg-amber-100 px-4 py-1.5 text-center text-xs text-amber-900">Edit Mode is on. Open a course you own to rename, add or remove modules and lessons.</div>}
      <main className="mx-auto w-full max-w-7xl flex-1 px-3 py-5 sm:px-4 sm:py-6"><Outlet /></main>
      <footer className="border-t border-slate-200 py-4 text-center text-xs text-slate-500 dark:border-slate-700">Adeptiq · Learning that evolves with you</footer>
    </div>
  )
}
