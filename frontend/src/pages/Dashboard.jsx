import { useState } from 'react'
import CalendarCard from '../components/CalendarCard'
import { useFetch } from '../components/hooks'
import MasteryWidget from '../components/MasteryWidget'
import PersonalHub from '../components/PersonalHub'
import TeacherInsights from '../components/TeacherInsights'
import Timeline from '../components/Timeline'
import { useAuth } from '../context/AuthContext'

function MyLearning() {
  const [k, setK] = useState(0)
  const { data } = useFetch('/courses')
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-5">
      <div className="min-w-0 lg:col-span-3"><Timeline onChange={() => setK((x) => x + 1)} /></div>
      <div className="min-w-0 space-y-4 lg:col-span-2"><CalendarCard courses={data?.courses || []} onChange={() => setK((x) => x + 1)} /><MasteryWidget refreshKey={k} /></div>
    </div>
  )
}

export default function Dashboard() {
  const { isStaff } = useAuth()
  const [tab, setTab] = useState('insights')
  if (!isStaff) {
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-semibold">Dashboard</h1>
        <PersonalHub />
        <MyLearning />
      </div>
    )
  }
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Dashboard</h1>
      <div className="flex gap-1 border-b border-slate-200 dark:border-slate-700" role="tablist">
        {[['insights', 'Class insights'], ['learning', 'My learning']].map(([k, t]) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={`tab ${tab === k ? 'tab-active' : ''}`}>{t}</button>)}
      </div>
      {tab === 'insights' ? <TeacherInsights /> : <><PersonalHub /><MyLearning /></>}
    </div>
  )
}
