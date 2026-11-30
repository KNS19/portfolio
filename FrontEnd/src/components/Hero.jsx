import { lazy, Suspense } from 'react'
import { useMedia } from '../hooks.js'
import { useLang } from '../i18n.jsx'
import { contactLinks, Svg } from './Sections.jsx'

const NeuralScene = lazy(() => import('../three/NeuralScene.jsx'))

export default function Hero({ profile, onOpenChat, onAsk }) {
  const { t, pick, lang } = useLang()
  const mobile = useMedia('(max-width: 720px)')
  const reduced = useMedia('(prefers-reduced-motion: reduce)')
  const touch = useMedia('(hover: none)')
  const gh = contactLinks(profile.contact).github
  return (
    <section id="home" className="hero">
      {/* mouse/touch extra only: the same questions are reachable via the chat's suggestions */}
      <div className="hero-canvas" aria-hidden>
        <Suspense fallback={null}>
          <NeuralScene
            profile={profile}
            onAsk={onAsk}
            effects={!mobile && !reduced}
            animate={!reduced}
            interactive={!touch}
            distance={mobile ? 12 : 8.5}
          />
        </Suspense>
        <span className="canvas-hint" aria-hidden>✦ {t(touch ? 'hero.hintTouch' : 'hero.hint')}</span>
      </div>
      <div className="hero-content">
        <span className="badge"><span className="pulse" />{t('hero.badge')}</span>
        <h1>
          {/* each word stays whole: Thai has no spaces inside words, so the browser otherwise splits the surname */}
          <span className="hero-name">{pick(profile.name).trim().split(/\s+/).map((w, i) => <span key={i} style={{ whiteSpace: 'nowrap', display: lang === 'th' ? 'block' : 'inline' }}>{i > 0 && lang !== 'th' && ' '}{w}</span>)}</span>
          <span className="hero-title gradient-text">{pick(profile.title)}</span>
        </h1>
        <p className="hero-tagline">{pick(profile.tagline)}</p>
        <div className="hero-actions">
          <button className="btn-primary" onClick={onOpenChat}>
            <span className="spark" aria-hidden>✦</span>{t('hero.chat')}
          </button>
          {gh && (
            <a className="btn-secondary" href={gh} target="_blank" rel="noopener noreferrer">
              <Svg name="github" />{t('hero.github')}
            </a>
          )}
        </div>
      </div>
      <a href="#about" className="scroll-hint"><span />{t('hero.scroll')}</a>
    </section>
  )
}
