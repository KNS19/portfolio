/** POST /api/chat and yield parsed SSE events ({type, ...}). */
export async function* streamChat(messages, lang, signal) {
  const res = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ messages, lang }),
    signal,
  })
  if (!res.ok || !res.body) {
    yield { type: 'error', message: null } // UI shows its own translated message
    return
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')
    let i
    while ((i = buf.indexOf('\n\n')) !== -1) {
      const chunk = buf.slice(0, i)
      buf = buf.slice(i + 2)
      if (chunk.startsWith('data: ')) {
        try {
          yield JSON.parse(chunk.slice(6))
        } catch {
          /* ignore malformed line */
        }
      }
    }
  }
}
