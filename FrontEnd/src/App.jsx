import { useEffect, useState } from 'react'
import Admin from './components/Admin.jsx'
import Chat from './components/Chat.jsx'
import Hero from './components/Hero.jsx'
import Projects from './components/Projects.jsx'
import { About, Contact, Experience, Footer, Nav, Skills } from './components/Sections.jsx'
import { useFetchJson, useReveal } from './hooks.js'
import { useLang } from './i18n.jsx'
import { recordVisit } from './visits.js'

export default function App() {
  return window.location.pathname.replace(/\/$/, '') === '/admin' ? <Admin /> : <Site />
}

function Site() {
  const { data: profile, error } = useFetchJson('/api/profile')
  const { pick, lang, setLabels } = useLang()
  useEffect(() => { setLabels(profile?.labels || {}) }, [profile, setLabels])
  const profileLoaded = Boolean(profile)
  useEffect(() => { if (profileLoaded) recordVisit() }, [profileLoaded])
  const [chatOpen, setChatOpen] = useState(false)
  // wake the free-tier intent classifier early, so it is up before the first question
  useEffect(() => { fetch('/api/warm').catch(() => {}) }, [])
  const [ask, setAsk] = useState(null)
  const askAI = (text) => {
    setChatOpen(true)
    setAsk({ text, id: Date.now() })
  }
  useReveal([profile, lang])

  if (error) return <div className="boot">Could not load profile ({error.message}). Is the backend running?</div>
  if (!profile) return <div className="boot"><span className="spinner" /></div>

  const name = pick(profile.name)
  return (
    <>
      <div className="aurora" aria-hidden><span /><span /><span /></div>
      <Nav name={name} />
      <main>
        <Hero profile={profile} onOpenChat={() => setChatOpen(true)} onAsk={askAI} />
        <About profile={profile} />
        <Skills profile={profile} />
        <Projects profile={profile} />
        <Experience profile={profile} />
        <Contact profile={profile} />
      </main>
      <Footer name={name} />
      <Chat open={chatOpen} ask={ask} onOpen={() => setChatOpen(true)} onClose={() => setChatOpen(false)} />
    </>
  )
}
