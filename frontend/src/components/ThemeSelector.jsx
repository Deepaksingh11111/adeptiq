import { Monitor, Moon, Sun } from 'lucide-react'
import { useTheme } from '../context/ThemeContext'

export default function ThemeSelector({ persist = true }) {
  const { preference, setTheme } = useTheme()
  return (
    <div role="radiogroup" aria-label="Theme" className="grid grid-cols-3 gap-3">
      {[['light', Sun, 'Light'], ['dark', Moon, 'Dark'], ['system', Monitor, 'System']].map(([v, Icon, label]) => (
        <button type="button" key={v} role="radio" aria-checked={preference === v} onClick={() => setTheme(v, persist)} className={`flex flex-col items-center gap-2 rounded-lg border-2 p-4 text-sm font-medium transition ${preference === v ? 'border-brand-600 bg-brand-50 text-link' : 'border-slate-200 hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800'}`}>
          <Icon size={22} />{label}
        </button>
      ))}
    </div>
  )
}
