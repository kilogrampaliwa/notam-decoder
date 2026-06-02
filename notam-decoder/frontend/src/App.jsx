import { useState } from 'react'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import NotamForm from './components/NotamForm'
import TranslationResult from './components/TranslationResult'
import HistoryPanel from './components/HistoryPanel'
import SharePage from './pages/SharePage'
import { addToHistory } from './history'

function Spinner() {
  return (
    <div className="flex justify-center py-12">
      <div className="w-10 h-10 border-4 border-blue-200 border-t-blue-600 rounded-full animate-spin" />
    </div>
  )
}

function Header() {
  return (
    <header className="bg-white border-b border-slate-200 px-4 py-4">
      <div className="max-w-3xl mx-auto flex items-center gap-3">
        <span className="text-2xl">✈️</span>
        <div>
          <h1 className="text-lg font-bold text-slate-900 leading-none">NOTAM Decoder</h1>
          <p className="text-xs text-slate-500">Aviation notices in plain language</p>
        </div>
      </div>
    </header>
  )
}

function Footer() {
  return (
    <footer className="border-t border-slate-200 mt-12 py-6 px-4">
      <div className="max-w-3xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3 text-sm text-slate-500">
        <span>Built by <span className="font-medium text-slate-700">koligrampaliwa</span></span>
        <div className="flex items-center gap-4">
          <a href="https://github.com/kilogrampaliwa" target="_blank" rel="noopener noreferrer" className="flex items-center gap-1.5 hover:text-slate-900 transition-colors">
            <svg className="w-4 h-4" viewBox="0 0 24 24" fill="currentColor">
              <path d="M12 2C6.477 2 2 6.477 2 12c0 4.418 2.865 8.166 6.839 9.489.5.092.682-.217.682-.482 0-.237-.009-.868-.013-1.703-2.782.604-3.369-1.341-3.369-1.341-.454-1.155-1.11-1.463-1.11-1.463-.908-.62.069-.608.069-.608 1.003.07 1.531 1.03 1.531 1.03.892 1.529 2.341 1.087 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.11-4.555-4.943 0-1.091.39-1.984 1.029-2.683-.103-.253-.446-1.27.098-2.647 0 0 .84-.269 2.75 1.025A9.578 9.578 0 0 1 12 6.836a9.59 9.59 0 0 1 2.504.337c1.909-1.294 2.747-1.025 2.747-1.025.546 1.377.202 2.394.1 2.647.64.699 1.028 1.592 1.028 2.683 0 3.842-2.339 4.687-4.566 4.935.359.309.678.919.678 1.852 0 1.336-.012 2.415-.012 2.744 0 .267.18.578.688.48C19.138 20.163 22 16.418 22 12c0-5.523-4.477-10-10-10z" />
            </svg>
            GitHub
          </a>
          <a href="https://www.linkedin.com/in/filip-ciader" target="_blank" rel="noopener noreferrer" className="flex items-center gap-1.5 hover:text-slate-900 transition-colors">
            <svg className="w-4 h-4" viewBox="0 0 24 24" fill="currentColor">
              <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 0 1-2.063-2.065 2.064 2.064 0 1 1 2.063 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z" />
            </svg>
            LinkedIn
          </a>
        </div>
      </div>
    </footer>
  )
}

function MainPage() {
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleResult = (data, language, translationFailed) => {
    setError('')
    if (data) {
      const enriched = translationFailed ? { ...data, translationFailed: true } : data
      setResult(enriched)
      addToHistory({
        share_id: data.share_id,
        snippet: (data.original_notam ?? '').trim().slice(0, 60),
        severity: data.severity,
        language,
        parse_method: data.parse_method,
      })
    } else {
      setResult(null)
    }
  }

  return (
    <main className="max-w-3xl mx-auto px-4 py-8 space-y-6">
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6">
        <NotamForm
          onResult={handleResult}
          onLoading={(v) => { setLoading(v); if (v) { setError(''); setResult(null) } }}
        />
      </div>

      <HistoryPanel onResult={(data) => { setResult(data); setError('') }} />

      {error && <p className="text-sm text-red-600 px-1">{error}</p>}
      {loading && <Spinner />}
      {!loading && result && <TranslationResult result={result} />}
    </main>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-slate-50">
        <Header />
        <Routes>
          <Route path="/" element={<MainPage />} />
          <Route path="/share/:id" element={<SharePage />} />
        </Routes>
        <Footer />
      </div>
    </BrowserRouter>
  )
}
