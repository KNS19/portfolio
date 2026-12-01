import { useEffect, useRef, useState } from 'react'
import Markdown, { defaultUrlTransform } from 'react-markdown'
import { streamChat, streamDocument } from '../chatStream.js'
import { useLang } from '../i18n.jsx'

const HISTORY = 20
const CHAT_STORAGE_KEY = 'portfolio-chat-history-v1'
const DOCUMENT_UPLOADS = import.meta.env.VITE_ENABLE_DOCUMENT_UPLOADS === '1'
// eslint-disable-next-line no-unused-vars
const mdComponents = { a: ({ node, ...props }) => (
  <a {...props} target={props.href?.startsWith('tel:') ? undefined : '_blank'} rel="noopener noreferrer" />
) }
// model output must not load arbitrary third-party URLs (README prompt-injection could exfiltrate the chat)
const mdBlocked = ['img']

function chatUrlTransform(url, key, node) {
  if (node.tagName === 'a' && key === 'href' && /^tel:\+?[0-9]{6,15}$/.test(url)) return url
  return defaultUrlTransform(url)
}

function loadMessages() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(CHAT_STORAGE_KEY))
    if (!Array.isArray(saved)) return []
    return saved.filter((m) => (m?.role === 'user' || m?.role === 'assistant')
      && typeof m.content === 'string' && m.content.trim()).slice(-HISTORY)
  } catch {
    return []
  }
}

function toolLabel(t, tool) {
  const detail = tool.input?.section || tool.input?.repo
  return `${t(`tool.${tool.name}`)}${detail ? `: ${detail}` : ''}`
}

export default function Chat({ open, ask, onOpen, onClose }) {
  const { t, lang } = useLang()
  const [messages, setMessages] = useState(loadMessages)
  const [input, setInput] = useState('')
  const [file, setFile] = useState(null)
  const [fileError, setFileError] = useState('')
  const fileRef = useRef(null)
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
  }, [messages, open])

  useEffect(() => {
    const saved = messages
      .filter((m) => m.content && !m.document && !m.pending && !m.error)
      .slice(-HISTORY)
      .map(({ role, content }) => ({ role, content }))
    try {
      sessionStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify(saved))
    } catch {
      // Keep the active conversation usable when browser storage is unavailable.
    }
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

  async function send(text, attachment = null) {
    const q = text.trim()
    if ((!q && !attachment) || busy) return
    setInput('')
    setFile(null)
    setFileError('')
    const next = [...messages, { role: 'user', content: attachment ? attachment.name : q, document: Boolean(attachment) }]
    setMessages([...next, { role: 'assistant', content: '', tools: [], document: Boolean(attachment), pending: true }])
    setBusy(true)
    const history = next.filter((m) => m.content && !m.error && !m.document && !m.pending).slice(-HISTORY)
    while (history.length && history[0].role !== 'user') history.shift()
    const ctrl = new AbortController()
    abortRef.current = ctrl
    let finished = false
    try {
      const events = attachment
        ? streamDocument(attachment, lang, ctrl.signal)
        : streamChat(history.map(({ role, content }) => ({ role, content })), lang, ctrl.signal)
      for await (const ev of events) {
        if (ev.type === 'done' || ev.type === 'error') finished = true
        if (ev.type === 'text') update((m) => ({ ...m, content: m.content + ev.text }))
        else if (ev.type === 'tool_start') update((m) => ({ ...m, tools: [...m.tools, { name: ev.name, input: ev.input, done: false }] }))
        else if (ev.type === 'tool_end')
          update((m) => {
            const i = m.tools.findIndex((x) => x.name === ev.name && !x.done)
            return { ...m, tools: m.tools.map((x, j) => (j === i ? { ...x, done: true } : x)) }
          })
        else if (ev.type === 'error') update((m) => ({ ...m, error: ev.message || t('chat.error') }))
        else if (ev.type === 'done') update((m) => ({ ...m, pending: false }))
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
                      {m.role === 'assistant' ? <Markdown components={mdComponents} disallowedElements={mdBlocked} urlTransform={chatUrlTransform}>{m.content}</Markdown> : m.content}
                      {streaming && <span className="caret" aria-hidden />}
                    </div>
                  )}
                  {m.error && <div className="bubble error">{m.error}</div>}
                </div>
              )
            })}
          </div>
          {fileError && <p className="chat-attachment" role="alert">{fileError}</p>}
          {file && (
            <div className="chat-attachment">
              <span>{file.name}<small>{t('chat.documentHint')}</small></span>
              <button type="button" className="btn-ghost small" onClick={() => setFile(null)} aria-label={t('chat.removeFile')}>✕</button>
            </div>
          )}
          <form
            className="chat-input"
            onSubmit={(e) => {
              e.preventDefault()
              send(input, file)
            }}
          >
            {DOCUMENT_UPLOADS && <>
            <input
              ref={fileRef}
              type="file"
              hidden
              accept=".pdf,.jpg,.jpeg,.png"
              onChange={(event) => {
                const selected = event.target.files[0]
                event.target.value = ''
                if (!selected) return
                setFile(selected.size <= 4_000_000 ? selected : null)
                setFileError(selected.size <= 4_000_000 ? '' : t('chat.fileTooLarge'))
              }}
            />
            <button type="button" className="btn-ghost small" disabled={busy} onClick={() => fileRef.current?.click()}>
              {t('chat.attach')}
            </button>
            </>}
            <textarea
              ref={inputRef}
              rows={1}
              value={input}
              disabled={Boolean(file)}
              maxLength={2000}
              placeholder={t('chat.placeholder')}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault()
                  send(input, file)
                }
              }}
              aria-label={t('chat.placeholder')}
            />
            {busy ? (
              <button type="button" className="btn-primary small" onClick={() => abortRef.current?.abort()}>{t('chat.stop')}</button>
            ) : (
              <button type="submit" className="btn-primary small" disabled={!file && !input.trim()}>{t('chat.send')}</button>
            )}
          </form>
        </div>
      )}
    </>
  )
}
