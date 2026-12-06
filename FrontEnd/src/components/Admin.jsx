import { useEffect, useState } from 'react'
import { recordVisit } from '../visits.js'
import { isSoftSkills, localizedSkill } from '../skills.js'

// field kinds: tt = Thai + English text, str = one text, csv = comma list, lines = one bilingual entry per line
const CARD = {
  skills: [['group', 'tt', 'Group name'], ['items', 'csv', 'Items (comma separated)']],
  projects: [
    ['name', 'tt', 'Name'], ['description', 'tt', 'Description', true], ['tech', 'csv', 'Tech (comma separated)'],
    ['repo', 'repo', 'GitHub repo (name or URL, comma for several)'], ['link', 'str', 'Demo link'],
    ['problem', 'tt', 'Problem it solves', true], ['pipeline', 'lines', 'Pipeline steps (one per line)'], ['results', 'lines', 'Data and results (one per line)'],
    ['role', 'tt', 'My role'], ['challenges', 'lines', 'Challenges and fixes (one per line)'],
  ],
  experience: [['role', 'tt', 'Role'], ['company', 'tt', 'Company'], ['period', 'str', 'Period'], ['points', 'lines', 'Points (one per line)']],
  education: [['degree', 'tt', 'Degree'], ['school', 'tt', 'School'], ['period', 'str', 'Period']],
}
const GENERAL = [
  ['name', 'tt', 'Name'], ['title', 'tt', 'Title'], ['tagline', 'tt', 'Tagline', true], ['about', 'tt', 'About', true],
  ['location', 'tt', 'Location'], ['avatar', 'str', 'Avatar image URL'],
]
const CONTACT = ['email', 'phone', 'github', 'linkedin']
const TITLES = ['about.title', 'skills.title', 'projects.title', 'exp.title', 'edu.title', 'contact.title']
const TABS = ['general', 'skills', 'projects', 'experience', 'education', 'titles']
const NEW = { skills: { group: { th: '', en: '' }, items: [] }, projects: { name: { th: '', en: '' }, description: { th: '', en: '' }, tech: [], repo: '', link: '' }, experience: { role: { th: '', en: '' }, company: { th: '', en: '' }, period: '', points: [] }, education: { degree: { th: '', en: '' }, school: { th: '', en: '' }, period: '' } }

const asTT = (v) => (typeof v === 'string' ? { th: v, en: v } : { th: v?.th || '', en: v?.en || '' })
const splitCsv = (s) => s.split(',').map((x) => x.trim()).filter(Boolean)

function Field({ kind, label, long, value, onChange }) {
  const Input = long ? 'textarea' : 'input'
  if (kind === 'tt' || kind === 'lines') {
    const v = kind === 'lines'
      ? { th: (value || []).map((p) => asTT(p).th).join('\n'), en: (value || []).map((p) => asTT(p).en).join('\n') }
      : asTT(value)
    const set = (lang, text) => {
      if (kind === 'tt') return onChange({ ...v, [lang]: text })
      const next = { ...v, [lang]: text }
      const th = next.th.split('\n'), en = next.en.split('\n')
      onChange(Array.from({ length: Math.max(th.length, en.length) }, (_, i) => ({ th: th[i] || '', en: en[i] || '' })).filter((p) => p.th || p.en))
    }
    const Box = kind === 'lines' ? 'textarea' : Input
    return (
      <fieldset className="adm-field">
        <legend>{label}</legend>
        <label>TH <Box value={v.th} onChange={(e) => set('th', e.target.value)} /></label>
        <label>EN <Box value={v.en} onChange={(e) => set('en', e.target.value)} /></label>
      </fieldset>
    )
  }
  const text = kind === 'csv' || kind === 'repo' ? [].concat(value || []).join(', ') : value || ''
  const parse = (s) => {
    if (kind === 'csv') return splitCsv(s)
    if (kind === 'repo') { const l = splitCsv(s); return l.length > 1 ? l : l[0] || '' }
    return s
  }
  // csv fields keep the raw text while typing so commas are not eaten
  return <label className="adm-field">{label}<Input defaultValue={text} key={text} onBlur={(e) => onChange(parse(e.target.value))} /></label>
}

function Cards({ list, kind, onChange }) {
  const move = (i, d) => { const n = [...list]; [n[i], n[i + d]] = [n[i + d], n[i]]; onChange(n) }
  return (
    <>
      {list.map((card, i) => (
        <div key={i} className="glass adm-card">
          <div className="adm-card-bar">
            <strong>#{i + 1}</strong>
            <button disabled={i === 0} onClick={() => move(i, -1)} aria-label="Move up">↑</button>
            <button disabled={i === list.length - 1} onClick={() => move(i, 1)} aria-label="Move down">↓</button>
            <button className="adm-danger" onClick={() => confirm('Delete this card?') && onChange(list.filter((_, j) => j !== i))}>Delete</button>
          </div>
          {CARD[kind].map(([key, k, label, long]) => {
            const bilingual = kind === 'skills' && key === 'items'
              && (isSoftSkills(card.group) || card.items?.some((item) => typeof item === 'object'))
            return <Field key={key} kind={bilingual ? 'lines' : k}
              label={bilingual ? 'Items (one per line, in matching order)' : label}
              long={long} value={bilingual ? (card.items || []).map(localizedSkill) : card[key]}
              onChange={(v) => onChange(list.map((c, j) => (j === i ? { ...c, [key]: v } : c)))} />
          })}
        </div>
      ))}
      <button className="btn-secondary" onClick={() => onChange([...list, structuredClone(NEW[kind])])}>+ Add</button>
    </>
  )
}

export default function Admin() {
  const [me, setMe] = useState(undefined)
  const [doc, setDoc] = useState(null)
  const [version, setVersion] = useState(0)
  const [tab, setTab] = useState('general')
  const [msg, setMsg] = useState('')
  const [dirty, setDirty] = useState(false)
  const [visitorCount, setVisitorCount] = useState(undefined)

  const load = () => fetch('/api/admin/profile').then(async (r) => {
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText)
    const j = await r.json()
    setDoc(j.doc); setVersion(j.version); setDirty(false); setMsg('')
  }).catch((e) => setMsg(`Could not load: ${e.message}`))

  useEffect(() => {
    fetch('/api/auth/me').then((r) => (r.ok ? r.json() : null)).then((j) => { setMe(j?.login || null); if (j) load() })
  }, [])
  useEffect(() => {
    if (!me) return
    recordVisit({ owner: true })
      .then(() => fetch('/api/admin/visits', { cache: 'no-store' }))
      .then((r) => r.ok ? r.json() : null)
      .then((data) => setVisitorCount(data?.total ?? null))
      .catch(() => setVisitorCount(null))
  }, [me])
  useEffect(() => {
    const warn = (e) => { if (dirty) e.preventDefault() }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  const update = (patch) => { setDoc((d) => ({ ...d, ...patch })); setDirty(true) }
  const save = async () => {
    setMsg('Saving…')
    const r = await fetch('/api/admin/profile', { method: 'PUT', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ doc, version }) })
    const j = await r.json().catch(() => ({}))
    if (r.ok) { setVersion(j.version); setDirty(false); setMsg('Saved. The site and the chat update within ~10 seconds.') }
    else if (r.status === 409) setMsg('Someone saved changes elsewhere. Reload to get them (your unsaved edits will be lost).')
    else setMsg(`Not saved: ${j.detail || r.statusText}`)
  }
  const reset = async () => {
    if (!confirm('Replace everything saved here with BackEnd/data/profile.json from the repo?')) return
    const r = await fetch('/api/admin/reset', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ version }) })
    const j = await r.json().catch(() => ({}))
    if (r.ok) load().then(() => setMsg('Loaded profile.json from the repo.'))
    else setMsg(`Not loaded: ${j.detail || r.statusText}`)
  }
  const logout = () => fetch('/api/auth/logout', { method: 'POST' }).then(() => location.reload())

  if (me === undefined) return <div className="boot"><span className="spinner" /></div>
  if (!me) return (
    <main className="adm"><div className="glass adm-card"><h1>Portfolio admin</h1><p>Sign in with an allowed GitHub account to edit the site.</p>
      <a className="btn-primary" href="/api/auth/login">Sign in with GitHub</a> <a className="btn-ghost" href="/">Back to site</a></div></main>
  )

  return (
    <main className="adm">
      <header className="adm-head">
        <h1>Portfolio admin</h1>
        <span className="muted">@{me}</span>
        <a className="btn-ghost" href="/" target="_blank" rel="noreferrer">View site</a>
        <button className="btn-ghost" onClick={reset}>Load profile.json</button>
        <button className="btn-ghost" onClick={logout}>Sign out</button>
      </header>
      <p className="glass adm-card">
        Unique visitor browsers <strong>{visitorCount?.toLocaleString() ?? (visitorCount === null ? 'Unavailable' : 'Loading…')}</strong>
      </p>
      <nav className="adm-tabs">{TABS.map((t) => <button key={t} className={t === tab ? 'active' : ''} onClick={() => setTab(t)}>{t}</button>)}</nav>
      {!doc ? <p>{msg || 'Loading…'}</p> : (
        <section className="adm-body">
          {tab === 'general' && (
            <div className="glass adm-card">
              {GENERAL.map(([key, k, label, long]) => <Field key={key} kind={k} label={label} long={long} value={doc[key]} onChange={(v) => update({ [key]: v })} />)}
              {CONTACT.map((key) => <Field key={key} kind="str" label={`Contact: ${key}`} value={doc.contact?.[key]} onChange={(v) => update({ contact: { ...doc.contact, [key]: v } })} />)}
            </div>
          )}
          {CARD[tab] && <Cards kind={tab} list={doc[tab] || []} onChange={(v) => update({ [tab]: v })} />}
          {tab === 'titles' && (
            <div className="glass adm-card">
              <p className="muted">Leave empty to use the built-in title.</p>
              {TITLES.map((key) => <Field key={key} kind="tt" label={key.replace('.title', '')} value={doc.labels?.[key]} onChange={(v) => update({ labels: { ...doc.labels, [key]: v } })} />)}
            </div>
          )}
        </section>
      )}
      <footer className="adm-save glass">
        <span>{msg || (dirty ? 'Unsaved changes' : 'All changes saved')}</span>
        {msg.startsWith('Someone') && <button className="btn-ghost" onClick={load}>Reload</button>}
        <button className="btn-primary" disabled={!dirty || !doc} onClick={save}>Save</button>
      </footer>
    </main>
  )
}
