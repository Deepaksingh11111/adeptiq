import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, TOKEN_KEY } from '../api'
import { useTheme } from './ThemeContext'

const AuthCtx = createContext(null)
export const useAuth = () => useContext(AuthCtx)

export function AuthProvider({ children }) {
  const { setTheme } = useTheme()
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(!!localStorage.getItem(TOKEN_KEY))
  const [editMode, setEditMode] = useState(false)

  const adopt = useCallback((u) => { setUser(u); if (u?.theme_preference) setTheme(u.theme_preference, false) }, [setTheme])

  const refresh = useCallback(async () => {
    try { const r = await api.get('/auth/me'); adopt(r.user) } catch { setUser(null) } finally { setLoading(false) }
  }, [adopt])

  useEffect(() => {
    if (localStorage.getItem(TOKEN_KEY)) refresh()
    const out = () => { setUser(null); setLoading(false) }
    window.addEventListener('adeptiq-logout', out)
    return () => window.removeEventListener('adeptiq-logout', out)
  }, [refresh])

  const login = async (email, password) => {
    const r = await api.post('/auth/login', { email, password })
    localStorage.setItem(TOKEN_KEY, r.token); adopt(r.user); return r.user
  }
  const register = async (full_name, email, password) => {
    const r = await api.post('/auth/register', { full_name, email, password })
    localStorage.setItem(TOKEN_KEY, r.token); adopt(r.user); return r.user
  }
  const logout = async () => {
    try { await api.post('/auth/logout') } catch { /* ignore */ }
    localStorage.removeItem(TOKEN_KEY); setUser(null); setEditMode(false)
  }

  const isStaff = ['super_admin', 'college_admin', 'teacher'].includes(user?.role)
  const isAdmin = ['super_admin', 'college_admin'].includes(user?.role)

  return (
    <AuthCtx.Provider value={{ user, setUser: adopt, loading, login, register, logout, refresh, isStaff, isAdmin, editMode, setEditMode }}>
      {children}
    </AuthCtx.Provider>
  )
}
