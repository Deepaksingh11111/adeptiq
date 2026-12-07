import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api } from '../api'

const ThemeCtx = createContext(null)
export const useTheme = () => useContext(ThemeCtx)

const mq = () => window.matchMedia('(prefers-color-scheme: dark)')
const valid = (v) => (['light', 'dark', 'system'].includes(v) ? v : 'system')

export function ThemeProvider({ children }) {
  // preference: what the user chose (light | dark | system); theme: what is actually shown (light | dark)
  const [preference, setPref] = useState(() => valid(localStorage.getItem('adeptiq-theme')))
  const [systemDark, setSystemDark] = useState(() => mq().matches)
  const theme = preference === 'system' ? (systemDark ? 'dark' : 'light') : preference

  useEffect(() => {
    const m = mq()
    const h = (e) => setSystemDark(e.matches)   // follows the OS/browser live (e.g. automatic night mode)
    m.addEventListener('change', h)
    return () => m.removeEventListener('change', h)
  }, [])

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    localStorage.setItem('adeptiq-theme', preference)
  }, [theme, preference])

  // `persist` also saves the choice to the user's backend profile (when signed in)
  const setTheme = useCallback(async (next, persist = true) => {
    const v = valid(next)
    setPref(v)
    if (persist && localStorage.getItem('adeptiq-token')) {
      try { await api.patch('/auth/me', { theme_preference: v }) } catch { /* keep local choice */ }
    }
  }, [])

  const toggle = () => setTheme(theme === 'dark' ? 'light' : 'dark')
  return <ThemeCtx.Provider value={{ theme, preference, setTheme, toggle }}>{children}</ThemeCtx.Provider>
}
