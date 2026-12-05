import { useEffect } from 'react'
import { useLocation } from 'react-router-dom'
import PasswordForm from '../components/PasswordForm'
import ProfileForm from '../components/ProfileForm'
import ThemeSelector from '../components/ThemeSelector'

export default function Settings() {
  const { hash } = useLocation()
  useEffect(() => { if (hash) document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: 'smooth' }) }, [hash])
  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <h1 className="text-2xl font-semibold">Settings</h1>
      <section className="card p-5"><h2 className="mb-3 font-semibold">Appearance</h2><ThemeSelector /><p className="mt-2 text-xs text-slate-500">Saved to your account and applied on every device.</p></section>
      <section className="card p-5"><h2 className="mb-3 font-semibold">Profile</h2><ProfileForm /></section>
      <section id="password" className="card p-5"><h2 className="mb-3 font-semibold">Change password</h2><PasswordForm /></section>
    </div>
  )
}
