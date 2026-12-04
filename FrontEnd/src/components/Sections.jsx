import { useState } from 'react'
import { useLang } from '../i18n.jsx'
import { isSoftSkills, localizedSkill } from '../skills.js'

const NAV = ['about', 'skills', 'projects', 'experience', 'contact']

export function Nav({ name }) {
  const { t, lang, setLang } = useLang()
  const [open, setOpen] = useState(false)
  return (
    <header className="nav">
      <a className="nav-logo" href="#home" aria-label={name}>
        <span className="logo-dot" />
        {name?.split(' ')[0] || 'Portfolio'}
      </a>
      <nav className={`nav-links ${open ? 'open' : ''}`} aria-label="Main">
        {NAV.map((id) => (
          <a key={id} href={`#${id}`} onClick={() => setOpen(false)}>
            {t(`nav.${id}`)}
          </a>
        ))}
      </nav>
      <div className="nav-actions">
        <button className="btn-ghost lang-btn" onClick={() => setLang(lang === 'th' ? 'en' : 'th')} aria-label={t('lang.switch')}>
          <span className={lang === 'th' ? 'on' : ''}>TH</span>
          <span className={lang === 'en' ? 'on' : ''}>EN</span>
        </button>
        <button className="btn-ghost menu-btn" aria-expanded={open} aria-label={t('nav.menu')} onClick={() => setOpen((o) => !o)}>
          <span /><span />
        </button>
      </div>
    </header>
  )
}

export function SectionHead({ index, title }) {
  return (
    <div className="section-head reveal">
      <span className="section-index">{String(index).padStart(2, '0')}</span>
      <h2>{title}</h2>
    </div>
  )
}

export function About({ profile }) {
  const { t, pick } = useLang()
  return (
    <section id="about" className="section">
      <SectionHead index={1} title={t('about.title')} />
      <div className="about-grid">
        <div className="glass about-bio reveal">
          {pick(profile.about).split('\n').map((p, i) => <p key={i}>{p}</p>)}
        </div>
        <div className="glass about-facts reveal">
          {profile.avatar && <img className="avatar" src={profile.avatar} alt={pick(profile.name)} />}
          <dl>
            <dt>{t('about.location')}</dt>
            <dd>{pick(profile.location)}</dd>
            {profile.education?.[0] && (
              <>
                <dt>{t('edu.title')}</dt>
                <dd>{pick(profile.education[0].degree)}<br /><span className="muted">{pick(profile.education[0].school)}</span></dd>
              </>
            )}
          </dl>
        </div>
      </div>
    </section>
  )
}

const SKILL_LOGOS = new Map([
  ['Python', 'python'], ['SQL', 'azuresqldatabase'], ['JavaScript', 'javascript'],
  ['FastAPI', 'fastapi'], ['Flask', 'flask'], ['REST APIs', 'swagger'],
  ['PostgreSQL', 'postgresql'], ['Supabase', 'supabase'], ['Docker', 'docker'],
  ['Git', 'git'], ['GitHub', 'github'], ['Cloudflare', 'cloudflare'],
  ['Railway', 'railway'], ['Vercel', 'vercel'], ['VS Code', 'vscode'],
])
const DARK_SKILL_LOGOS = new Set(['github', 'vercel', 'flask'])

function SkillLogo({ logo, name }) {
  const [open, setOpen] = useState(false)
  return (
    <li className="skill-with-logo">
      <button type="button" aria-label={name} onClick={() => setOpen((visible) => !visible)}
        onBlur={() => setOpen(false)} onKeyDown={(e) => { if (e.key === 'Escape') setOpen(false) }}>
        <img className={DARK_SKILL_LOGOS.has(logo) ? 'skill-logo-inverted' : undefined}
          src={`/skills/${logo}.svg`} alt="" width="30" height="30" loading="lazy" />
        <span aria-hidden="true" className={open ? 'skill-tip is-open' : 'skill-tip'}>{name}</span>
      </button>
    </li>
  )
}

export function Skills({ profile }) {
  const { t, pick } = useLang()
  return (
    <section id="skills" className="section">
      <SectionHead index={2} title={t('skills.title')} />
      <div className="skills-grid">
        {(profile.skills || []).map((g, i) => {
          const englishGroup = typeof g.group === 'string' ? g.group : g.group?.en
          const deployment = englishGroup === 'DevOps & Deployment' || englishGroup === 'Tools & Deployment'
          const soft = isSoftSkills(g.group)
          const items = deployment
            ? [...new Set([...g.items.map(pick).map((name) => name === 'GitHub Actions' ? 'GitHub' : name), 'VS Code'])]
            : g.items.map((item) => pick(soft ? localizedSkill(item) : item))
          return (
          <div key={i} className={`glass skill-card reveal${g.items.length > 8 ? ' skill-card-wide' : ''}${soft ? ' skill-card-soft' : ''}`} style={{ '--d': `${i * 80}ms` }}>
            <h3>{deployment ? 'Tools & Deployment' : pick(g.group)}</h3>
            <ul className="chips skill-chips">
              {items.map((name, j) => {
                const logo = SKILL_LOGOS.get(name)
                return logo ? <SkillLogo key={j} logo={logo} name={name} /> : <li key={j}>{name}</li>
              })}
            </ul>
          </div>
          )
        })}
      </div>
    </section>
  )
}

export function Experience({ profile }) {
  const { t, pick } = useLang()
  const items = [
    ...(profile.experience || []).map((e) => ({ title: pick(e.role), org: pick(e.company), period: pick(e.period), points: e.points || [] })),
    ...(profile.education || []).map((e) => ({ title: pick(e.degree), org: pick(e.school), period: pick(e.period), points: [], edu: true })),
  ]
  return (
    <section id="experience" className="section">
      <SectionHead index={4} title={t('exp.title')} />
      <ol className="timeline">
        {items.map((it, i) => (
          <li key={i} className={`timeline-item reveal ${it.edu ? 'edu' : ''}`}>
            <span className="timeline-dot" aria-hidden />
            <div className="glass timeline-card">
              <div className="timeline-top">
                <h3>{it.title}</h3>
                <span className="mono muted">{it.period}</span>
              </div>
              <p className="accent-text">{it.edu ? `${t('edu.title')} · ` : ''}{it.org}</p>
              {it.points.length > 0 && (
                <ul>{it.points.map((p, j) => <li key={j}>{pick(p)}</li>)}</ul>
              )}
            </div>
          </li>
        ))}
      </ol>
    </section>
  )
}

const Icon = {
  mail: <path d="M4 6h16v12H4zM4 7l8 6 8-6" />,
  phone: <path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2" />,
  github: <path d="M9 19c-4 1.5-4-2-6-2.5m12 5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12 12 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21" />,
  linkedin: <path d="M4 9h4v11H4zM6 4a2 2 0 1 1 0 4 2 2 0 0 1 0-4M10 9h4v1.6A4 4 0 0 1 20 13v7h-4v-6a2 2 0 0 0-4 0v6h-2z" />,
}

export function Svg({ name }) {
  return (
    <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      {Icon[name]}
    </svg>
  )
}

export function contactLinks(contact = {}) {
  const tel = (contact.phone || '').replace(/[^+\d]/g, '')
  return {
    // mailto: does nothing on computers with no mail app set up, so open Gmail's compose page instead
    email: contact.email ? `https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(contact.email)}` : '',
    phone: tel ? `tel:${tel}` : '',
    github: contact.github ? `https://github.com/${contact.github}` : '',
    linkedin: contact.linkedin ? (contact.linkedin.startsWith('http') ? contact.linkedin : `https://www.linkedin.com/in/${contact.linkedin}`) : '',
  }
}

export function Contact({ profile }) {
  const { t } = useLang()
  const c = profile.contact || {}
  const l = contactLinks(c)
  return (
    <section id="contact" className="section">
      <div className="glass contact-card reveal">
        <div className="contact-glow" aria-hidden />
        <span className="section-index">05</span>
        <h2>{t('contact.title')}</h2>
        <p className="muted">{t('contact.sub')}</p>
        <div className="contact-actions">
          {l.email && <a className="btn-primary" href={l.email} target="_blank" rel="noopener noreferrer"><Svg name="mail" />{t('contact.email')}<span className="mono small">{c.email}</span></a>}
          {l.phone && <a className="btn-secondary" href={l.phone}><Svg name="phone" />{t('contact.call')}<span className="mono small">{c.phone}</span></a>}
          {l.github && <a className="btn-secondary" href={l.github} target="_blank" rel="noopener noreferrer"><Svg name="github" />GitHub</a>}
          {l.linkedin && <a className="btn-secondary" href={l.linkedin} target="_blank" rel="noopener noreferrer"><Svg name="linkedin" />LinkedIn</a>}
        </div>
      </div>
    </section>
  )
}

export function Footer({ name }) {
  const { t } = useLang()
  return (
    <footer className="footer">
      <span>© {new Date().getFullYear()} {name}</span>
      <span className="muted">{t('footer.built')}</span>
    </footer>
  )
}
