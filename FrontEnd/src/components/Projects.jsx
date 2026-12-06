import { useId, useRef, useState } from 'react'
import { useFetchJson, useMedia } from '../hooks.js'
import { useLang } from '../i18n.jsx'
import { contactLinks, SectionHead, Svg } from './Sections.jsx'

const MAX = 6
// any profile field may be a plain string or a {th,en} object
const str = (v) => (typeof v === 'string' ? v : v?.en || v?.th || '')

// `repo` may be one name or a list (e.g. separate frontend + backend repos); the first one is the code link
const repoList = (p) => [].concat(p.repo || []).map(str).filter(Boolean)

// `showcase`: optional list of GitHub repo names to show besides the featured projects (others stay hidden)
export function mergeProjects(featured = [], repos = [], showcase) {
  const taken = new Set(featured.flatMap((p) => [...repoList(p), str(p.name)]).filter(Boolean).map((s) => s.toLowerCase()))
  const allowed = Array.isArray(showcase) ? new Set(showcase.map((s) => s.toLowerCase())) : null
  const fromGithub = repos
    .filter((r) => !taken.has(r.name.toLowerCase()) && (!allowed || allowed.has(r.name.toLowerCase())))
    .map((r) => ({ name: r.name, description: r.description, tech: [r.language, ...(r.topics || [])].filter(Boolean), stars: r.stars, code: r.url }))
  return [...featured.map((p) => ({ ...p, code: repoList(p)[0] || '', link: str(p.link) })), ...fromGithub].slice(0, MAX)
}

const DETAIL_KEYS = ['problem', 'pipeline', 'results', 'role', 'challenges']

function Details({ p }) {
  const { t, pick } = useLang()
  const [open, setOpen] = useState(false)
  const id = useId()
  const filled = (v) => (Array.isArray(v) ? v.length > 0 : !!pick(v))
  if (!DETAIL_KEYS.some((k) => filled(p[k]))) return null
  const list = (k) => filled(p[k]) && (
    <div className="detail-block"><h4>{t(`projects.${k}`)}</h4><ul>{p[k].map((x, j) => <li key={j}>{pick(x)}</li>)}</ul></div>
  )
  const text = (k) => filled(p[k]) && <div className="detail-block"><h4>{t(`projects.${k}`)}</h4><p>{pick(p[k])}</p></div>
  return (
    <>
      <button type="button" className="read-more" aria-expanded={open} aria-controls={id} onClick={() => setOpen((o) => !o)}>
        {open ? t('projects.less') : t('projects.more')}
      </button>
      {open && (
        <div id={id} className="project-details">
          {text('problem')}
          {filled(p.pipeline) && (
            <div className="detail-block"><h4>{t('projects.pipeline')}</h4>
              <ol className="pipeline">{p.pipeline.map((s, j) => <li key={j}>{pick(s)}</li>)}</ol>
            </div>
          )}
          {list('results')}
          {text('role')}
          {list('challenges')}
        </div>
      )}
    </>
  )
}

function TiltCard({ children }) {
  const ref = useRef()
  const still = useMedia('(hover: none), (prefers-reduced-motion: reduce)')
  const move = (e) => {
    if (still) return
    const el = ref.current
    const r = el.getBoundingClientRect()
    const x = (e.clientX - r.left) / r.width - 0.5
    const y = (e.clientY - r.top) / r.height - 0.5
    el.style.transform = `perspective(900px) rotateX(${-y * 8}deg) rotateY(${x * 8}deg) translateY(-4px)`
    el.style.setProperty('--mx', `${(x + 0.5) * 100}%`)
    el.style.setProperty('--my', `${(y + 0.5) * 100}%`)
  }
  const leave = () => {
    ref.current.style.transform = ''
  }
  return (
    <div ref={ref} className="glass project-card" onPointerMove={move} onPointerLeave={leave}>
      {children}
    </div>
  )
}

export default function Projects({ profile }) {
  const { t, pick } = useLang()
  const { data: repos } = useFetchJson('/api/repos')
  const gh = contactLinks(profile.contact).github
  const ghUser = profile.contact?.github
  const items = mergeProjects(profile.projects, repos || [], profile.github_showcase)
  return (
    <section id="projects" className="section">
      <SectionHead index={3} title={t('projects.title')} />
      {items.length === 0 && <p className="muted">{t('projects.empty')}</p>}
      <div className="projects-grid">
        {items.map((p, i) => {
          const code = p.code && (p.code.startsWith('http') ? p.code : ghUser ? `https://github.com/${ghUser}/${p.code}` : '')
          return (
            <div key={str(p.name) || i} className="reveal" style={{ '--d': `${(i % 3) * 90}ms` }}>
              <TiltCard>
                <div className="project-top">
                  <span className="project-num mono">{String(i + 1).padStart(2, '0')}</span>
                  {p.stars > 0 && <span className="mono muted small">★ {p.stars}</span>}
                </div>
                <h3>{pick(p.name)}</h3>
                <p className="muted">{pick(p.description)}</p>
                <ul className="chips small">{(p.tech || []).slice(0, 5).map((x, j) => <li key={j}>{pick(x)}</li>)}</ul>
                <Details p={p} />
                <div className="project-links">
                  {code && <a href={code} target="_blank" rel="noopener noreferrer"><Svg name="github" />{t('projects.code')}</a>}
                  {p.link && <a href={p.link} target="_blank" rel="noopener noreferrer">↗ {t('projects.live')}</a>}
                </div>
              </TiltCard>
            </div>
          )
        })}
      </div>
      {gh && (
        <a className="btn-ghost see-all" href={`${gh}?tab=repositories`} target="_blank" rel="noopener noreferrer">
          {t('projects.all')} →
        </a>
      )}
    </section>
  )
}
