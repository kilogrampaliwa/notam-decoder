import { useState } from 'react'
import { WARN, MSG } from '../messages'
import { LANGUAGE_FLAGS } from '../languages'
import {
  getHistory,
  removeFromHistory,
  clearHistory,
  getHistoryOpen,
  setHistoryOpen,
} from '../history'

const DOT = { high: 'bg-red-500', medium: 'bg-amber-500', low: 'bg-green-500' }
const PARSE_ICON = { fuzzy: '⚠', llm: '🤖', exact: '' }

function timeAgo(iso) {
  const diff = Date.now() - new Date(iso).getTime()
  const min = Math.floor(diff / 60000)
  if (min < 1) return 'just now'
  if (min < 60) return `${min}m ago`
  const h = Math.floor(min / 60)
  if (h < 24) return `${h}h ago`
  return `${Math.floor(h / 24)}d ago`
}

export default function HistoryPanel({ onResult }) {
  const [open, setOpen] = useState(getHistoryOpen)
  const [entries, setEntries] = useState(getHistory)
  const [inlineError, setInlineError] = useState('')

  const toggle = () => {
    setOpen((v) => {
      setHistoryOpen(!v)
      return !v
    })
  }

  const loadEntry = async (share_id) => {
    setInlineError('')
    const apiUrl = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
    try {
      const res = await fetch(`${apiUrl}/notam/${share_id}`)
      const data = await res.json()
      if (res.status === 404) {
        removeFromHistory(share_id)
        setEntries(getHistory())
        setInlineError(WARN.HISTORY_EXPIRED)
        return
      }
      if (!res.ok) throw new Error(data.detail ?? MSG.NOT_FOUND_SHARE)
      onResult(data)
    } catch (err) {
      setInlineError(err.message)
    }
  }

  const handleClear = () => {
    if (window.confirm('Clear all translation history?')) {
      clearHistory()
      setEntries([])
    }
  }

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      <button
        onClick={toggle}
        className="w-full flex items-center justify-between px-5 py-4 text-sm font-medium text-slate-700 hover:bg-slate-50 transition-colors"
      >
        <span>History ({entries.length})</span>
        <svg
          className={`w-4 h-4 text-slate-400 transition-transform ${open ? 'rotate-180' : ''}`}
          viewBox="0 0 20 20"
          fill="currentColor"
        >
          <path fillRule="evenodd" d="M5.293 7.293a1 1 0 011.414 0L10 10.586l3.293-3.293a1 1 0 111.414 1.414l-4 4a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414z" clipRule="evenodd" />
        </svg>
      </button>

      {open && (
        <div className="border-t border-slate-100">
          {inlineError && (
            <p className="px-5 py-2 text-xs text-red-600 bg-red-50">{inlineError}</p>
          )}

          {entries.length === 0 ? (
            <p className="px-5 py-4 text-sm text-slate-400">No translations yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {entries.map((e) => (
                <li key={e.share_id}>
                  <button
                    onClick={() => loadEntry(e.share_id)}
                    className="w-full flex items-center gap-3 px-5 py-3 text-left hover:bg-slate-50 transition-colors"
                  >
                    <span className={`w-2 h-2 rounded-full flex-shrink-0 ${DOT[e.severity] ?? DOT.low}`} />
                    <span className="flex-1 min-w-0 text-sm text-slate-700 truncate">{e.snippet}</span>
                    <span className="flex-shrink-0 text-base leading-none">{LANGUAGE_FLAGS[e.language] ?? ''}</span>
                    {PARSE_ICON[e.parse_method] && (
                      <span className="flex-shrink-0 text-xs">{PARSE_ICON[e.parse_method]}</span>
                    )}
                    <span className="flex-shrink-0 text-xs text-slate-400 whitespace-nowrap">{timeAgo(e.timestamp)}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}

          {entries.length > 0 && (
            <div className="px-5 py-3 border-t border-slate-100">
              <button
                onClick={handleClear}
                className="text-xs text-slate-400 hover:text-red-500 transition-colors"
              >
                Clear history
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
