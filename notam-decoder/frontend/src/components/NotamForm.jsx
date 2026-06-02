import { useState } from 'react'
import ExamplePicker from './ExamplePicker'
import { LANGUAGES, detectLanguage } from '../languages'

export default function NotamForm({ onResult, onLoading }) {
  const [notamText, setNotamText] = useState('')
  const [language, setLanguage] = useState(() => detectLanguage())
  const [error, setError] = useState('')

  const clearResult = () => { onResult(null, language, false); setError('') }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')

    if (!notamText.trim()) {
      setError('Paste a NOTAM to translate.')
      return
    }

    onLoading(true)
    try {
      const apiUrl = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
      const res = await fetch(`${apiUrl}/translate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ notam_text: notamText.trim(), language }),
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
      <div className="flex justify-end">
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

      <textarea
        value={notamText}
        onChange={(e) => { setNotamText(e.target.value); clearResult() }}
        placeholder="Paste raw NOTAM text here…"
        rows={6}
        className="w-full font-mono text-sm border border-slate-200 rounded-xl p-4 focus:outline-none focus:ring-2 focus:ring-blue-400 resize-y text-slate-700 placeholder-slate-400"
      />

      <ExamplePicker onSelect={(text) => { setNotamText(text); clearResult() }} />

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
