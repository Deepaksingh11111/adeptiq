import { useState } from 'react'
import CalendarCard from '../components/CalendarCard'
import { useFetch } from '../components/hooks'
import MasteryWidget from '../components/MasteryWidget'
import Timeline from '../components/Timeline'

export default function Dashboard() {
  const [k, setK] = useState(0)
  const { data } = useFetch('/courses')
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Dashboard</h1>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-5">
        <div className="min-w-0 lg:col-span-3"><Timeline onChange={() => setK((x) => x + 1)} /></div>
        <div className="min-w-0 space-y-4 lg:col-span-2"><CalendarCard courses={data?.courses || []} onChange={() => setK((x) => x + 1)} /><MasteryWidget refreshKey={k} /></div>
      </div>
    </div>
  )
}
