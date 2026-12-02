export async function recordVisit({ owner = false } = {}) {
  try {
    const storage = window.localStorage
    const key = 'portfolio-visitor-id'
    let browserId = storage.getItem(key)
    if (!browserId) {
      browserId = window.crypto.randomUUID()
      storage.setItem(key, browserId)
    }
    const recordedKey = 'portfolio-visitor-recorded'
    if (!owner && storage.getItem(recordedKey) === browserId) return
    const response = await fetch('/api/visits', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ browser_id: browserId }),
    })
    if (response.ok) storage.setItem(recordedKey, browserId)
  } catch {
    // Counting is optional when browser storage or the connection is unavailable.
  }
}
