const KEY = 'notam_history'
const OPEN_KEY = 'notam_history_open'
const MAX = 20

export function getHistory() {
  try {
    return JSON.parse(localStorage.getItem(KEY) || '[]')
  } catch {
    return []
  }
}

export function addToHistory({ share_id, snippet, severity, language, parse_method }) {
  const history = getHistory()
  const idx = history.findIndex((e) => e.share_id === share_id)
  const entry = { share_id, snippet, severity, language, parse_method, timestamp: new Date().toISOString() }
  if (idx !== -1) history.splice(idx, 1)
  history.unshift(entry)
  if (history.length > MAX) history.splice(MAX)
  localStorage.setItem(KEY, JSON.stringify(history))
}

export function removeFromHistory(share_id) {
  const history = getHistory().filter((e) => e.share_id !== share_id)
  localStorage.setItem(KEY, JSON.stringify(history))
}

export function clearHistory() {
  localStorage.removeItem(KEY)
}

export function getHistoryOpen() {
  return localStorage.getItem(OPEN_KEY) === 'true'
}

export function setHistoryOpen(open) {
  localStorage.setItem(OPEN_KEY, String(open))
}
