import { useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import { streamChat } from '../chatStream.js'
import { useLang } from '../i18n.jsx'

const HISTORY = 20
// eslint-disable-next-line no-unused-vars
const mdComponents = { a: ({ node, ...props }) => <a {...props} target="_blank" rel="noopener noreferrer" /> }
// model output must not load arbitrary third-party URLs (README prompt-injection could exfiltrate the chat)
const mdBlocked = ['img']

function toolLabel(t, tool) {
  const detail = tool.input?.section || tool.input?.repo
  return `${t(`tool.${tool.name}`)}${detail ? `: ${detail}` : ''}`
}

export default function Chat({ open, ask, onOpen, onClose }) {
  const { t, lang } = useLang()
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const abortRef = useRef(null)
  const panelRef = useRef(null)
  const inputRef = useRef(null)
  const listRef = useRef(null)

  const fabRef = useRef(null)
  const wasOpen = useRef(false)
  useEffect(() => {
    if (open) inputRef.current?.focus()
    else if (wasOpen.current) fabRef.current?.focus() // give focus back when the dialog closes
    wasOpen.current = open
  }, [open])

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight })
  }, [messages])

  // a question sent from outside the panel (clicking a node in the 3D scene)
  useEffect(() => {
    if (ask) send(ask.text)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ask?.id])

  const update = (fn) =>
    setMessages((ms) => {
      const copy = ms.slice()
      copy[copy.length - 1] = fn({ ...copy[copy.length - 1] })
      return copy
    })

  async function send(text) {
    const q = text.trim()
    if (!q || busy) return
    setInput('')
    const next = [...messages, { role: 'user', content: q }]
    setMessages([...next, { role: 'assistant', content: '', tools: [] }])
    setBusy(true)
    const history = next.filter((m) => m.content && !m.error).slice(-HISTORY)
    while (history.length && history[0].role !== 'user') history.shift()
    const ctrl = new AbortController()
    abortRef.current = ctrl
    let finished = false
    try {
      for await (const ev of streamChat(history.map(({ role, content }) => ({ role, content })), lang, ctrl.signal)) {
        if (ev.type === 'done' || ev.type === 'error') finished = true
        if (ev.type === 'text') update((m) => ({ ...m, content: m.content + ev.text }))
        else if (ev.type === 'tool_start') update((m) => ({ ...m, tools: [...m.tools, { name: ev.name, input: ev.input, done: false }] }))
        else if (ev.type === 'tool_end')
          update((m) => {
            const i = m.tools.findIndex((x) => x.name === ev.name && !x.done)
            return { ...m, tools: m.tools.map((x, j) => (j === i ? { ...x, done: true } : x)) }
          })
        else if (ev.type === 'error') update((m) => ({ ...m, error: ev.message || t('chat.error') }))
      }
      // stream ended without done/error: the server broke mid-answer
      if (!finished) update((m) => ({ ...m, error: t('chat.error') }))
    } catch (e) {
      if (e.name !== 'AbortError') update((m) => ({ ...m, error: t('chat.error') }))
    } finally {
      setBusy(false)
      abortRef.current = null
      inputRef.current?.focus()
    }
  }

  function onKeyDown(e) {
    if (e.key === 'Escape') onClose()
    if (e.key !== 'Tab') return
    const f = panelRef.current.querySelectorAll('button:not([disabled]), textarea, a[href]')
    const first = f[0]
    const last = f[f.length - 1]
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault()
      last.focus()
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault()
      first.focus()
    }
  }

  return (
    <>
      <button ref={fabRef} className={`chat-fab ${open ? 'hidden' : ''}`} onClick={onOpen} aria-label={t('chat.open')} tabIndex={open ? -1 : 0}>
        <span className="fab-ring" aria-hidden />
        <span aria-hidden>✦</span>
        <span className="fab-label">{t('chat.open')}</span>
      </button>
      {open && (
        <div className="chat-panel glass" role="dialog" aria-modal="true" aria-label={t('chat.title')} ref={panelRef} onKeyDown={onKeyDown}>
          <div className="chat-head">
            <div className="chat-avatar" aria-hidden>✦</div>
            <div>
              <strong>{t('chat.title')}</strong>
              <span className="muted small">{t('chat.sub')}</span>
            </div>
            <button className="btn-ghost icon" onClick={onClose} aria-label={t('chat.close')}>✕</button>
          </div>
          <div className="chat-list" ref={listRef} aria-live="polite" aria-busy={busy}>
            <div className="msg assistant"><div className="bubble">{t('chat.hello')}</div></div>
            {messages.length === 0 && (
              <div className="suggestions">
                {['chat.q1', 'chat.q2', 'chat.q3', 'chat.q4'].map((k) => (
                  <button key={k} className="suggestion" onClick={() => send(t(k))}>{t(k)}</button>
                ))}
              </div>
            )}
            {messages.map((m, i) => {
              const streaming = busy && i === messages.length - 1
              return (
                <div key={i} className={`msg ${m.role}`}>
                  {m.tools?.length > 0 && (
                    <ul className="tool-steps">
                      {m.tools.map((tool, j) => (
                        <li key={j} className={tool.done ? 'done' : ''}>
                          <span className="tool-icon">{tool.done ? '✓' : <span className="spinner" />}</span>
                          {toolLabel(t, tool)}
                        </li>
                      ))}
                    </ul>
                  )}
                  {(m.content || (streaming && !m.error)) && (
                    <div className="bubble">
                      {m.role === 'assistant' ? <Markdown components={mdComponents} disallowedElements={mdBlocked}>{m.content}</Markdown> : m.content}
                      {streaming && <span className="caret" aria-hidden />}
                    </div>
                  )}
                  {m.error && <div className="bubble error">{m.error}</div>}
                </div>
              )
            })}
          </div>
          <form
            className="chat-input"
            onSubmit={(e) => {
              e.preventDefault()
              send(input)
            }}
          >
            <textarea
              ref={inputRef}
              rows={1}
              value={input}
              maxLength={2000}
              placeholder={t('chat.placeholder')}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault()
                  send(input)
                }
              }}
              aria-label={t('chat.placeholder')}
            />
            {busy ? (
              <button type="button" className="btn-primary small" onClick={() => abortRef.current?.abort()}>{t('chat.stop')}</button>
            ) : (
              <button type="submit" className="btn-primary small" disabled={!input.trim()}>{t('chat.send')}</button>
            )}
          </form>
        </div>
      )}
    </>
  )
}
