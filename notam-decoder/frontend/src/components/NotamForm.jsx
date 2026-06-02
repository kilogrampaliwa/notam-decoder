import { useState } from 'react'
import ExamplePicker from './ExamplePicker'
import { LANGUAGES, SUPPORTED_CODES, detectLanguage } from '../languages'

export default function NotamForm({ onResult, onLoading }) {
  const [notamText, setNotamText] = useState('')
  const [icao, setIcao] = useState('')
  const [language, setLanguage] = useState(() => detectLanguage())
  const [mode, setMode] = useState('text') // 'text' | 'icao'
  const [error, setError] = useState('')

  const clearResult = () => { onResult(null, language, false); setError('') }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')

    if (mode === 'text' && !notamText.trim()) {
      setError('Paste a NOTAM or switch to ICAO mode.')
      return
    }
    if (mode === 'icao' && !icao.trim()) {
      setError('Enter an ICAO airport code.')
      return
    }

    const body = {
      language,
      ...(mode === 'text' ? { notam_text: notamText.trim() } : { icao: icao.trim().toUpperCase() }),
    }

    onLoading(true)
    try {
      const apiUrl = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
      const res = await fetch(`${apiUrl}/translate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail ?? `Error ${res.status}`)
      const translationFailed = res.headers.get('X-Translation-Failed') === 'true'
      onResult(data, language, translationFailed)
    } catch (err) {
      setError(err.message)
      onResult(null, language, false)
    } finally {
      onLoading(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {/* Mode toggle + language selector */}
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div className="flex rounded-lg border border-slate-200 overflow-hidden text-sm">
          <button
            type="button"
            onClick={() => { setMode('text'); clearResult() }}
            className={`px-4 py-2 transition-colors ${mode === 'text' ? 'bg-blue-600 text-white' : 'text-slate-600 hover:bg-slate-50'}`}
          >
            Paste NOTAM
          </button>
          <button
            type="button"
            onClick={() => { setMode('icao'); clearResult() }}
            className={`px-4 py-2 transition-colors ${mode === 'icao' ? 'bg-blue-600 text-white' : 'text-slate-600 hover:bg-slate-50'}`}
          >
            ICAO code
          </button>
        </div>

        <select
          value={language}
          onChange={(e) => { setLanguage(e.target.value); clearResult() }}
          className="text-sm border border-slate-200 rounded-lg px-3 py-2 bg-white text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-400"
        >
          {LANGUAGES.map((l) => (
            <option key={l.code} value={l.code}>{l.label}</option>
          ))}
        </select>
      </div>

      {/* Input */}
      {mode === 'text' ? (
        <textarea
          value={notamText}
          onChange={(e) => { setNotamText(e.target.value); clearResult() }}
          placeholder="Paste raw NOTAM text here…"
          rows={6}
          className="w-full font-mono text-sm border border-slate-200 rounded-xl p-4 focus:outline-none focus:ring-2 focus:ring-blue-400 resize-y text-slate-700 placeholder-slate-400"
        />
      ) : (
        <input
          value={icao}
          onChange={(e) => { setIcao(e.target.value.toUpperCase()); clearResult() }}
          placeholder="e.g. EPWA"
          maxLength={4}
          className="w-full text-xl font-mono tracking-widest border border-slate-200 rounded-xl px-4 py-3 focus:outline-none focus:ring-2 focus:ring-blue-400 uppercase text-slate-700 placeholder-slate-400"
        />
      )}

      {/* Examples (text mode only) */}
      {mode === 'text' && (
        <ExamplePicker onSelect={(text) => { setNotamText(text); setMode('text'); clearResult() }} />
      )}

      {/* Inline error */}
      {error && <p className="text-sm text-red-600">{error}</p>}

      <button
        type="submit"
        className="w-full py-3 rounded-xl bg-blue-600 text-white font-semibold hover:bg-blue-700 active:bg-blue-800 transition-colors"
      >
        Translate
      </button>
    </form>
  )
}
