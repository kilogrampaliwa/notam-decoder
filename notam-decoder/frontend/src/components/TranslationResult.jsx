import { useState } from 'react'
import AbbreviationTooltip from './AbbreviationTooltip'
import ParseMethodWarning from './ParseMethodWarning'
import { WARN } from '../messages'

const SEVERITY = {
  high:   { label: 'HIGH',   bg: 'bg-red-50',    border: 'border-red-300',    badge: 'bg-red-600 text-white' },
  medium: { label: 'MEDIUM', bg: 'bg-amber-50',  border: 'border-amber-300',  badge: 'bg-amber-500 text-white' },
  low:    { label: 'LOW',    bg: 'bg-green-50',  border: 'border-green-300',  badge: 'bg-green-600 text-white' },
}

function annotateNotam(text, abbreviations) {
  if (!abbreviations?.length) return [text]

  const sorted = [...abbreviations].sort((a, b) => b.term.length - a.term.length)
  const pattern = new RegExp(
    `\\b(${sorted.map((a) => a.term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})\\b`,
    'g'
  )

  const parts = []
  let last = 0
  let match
  while ((match = pattern.exec(text)) !== null) {
    if (match.index > last) parts.push(text.slice(last, match.index))
    const abbr = abbreviations.find((a) => a.term === match[0])
    parts.push(<AbbreviationTooltip key={match.index} term={match[0]} meaning={abbr.meaning} />)
    last = match.index + match[0].length
  }
  if (last < text.length) parts.push(text.slice(last))
  return parts
}

function formatDate(iso) {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleString('en-GB', {
      day: '2-digit', month: 'short', year: 'numeric',
      hour: '2-digit', minute: '2-digit', timeZone: 'UTC',
    }) + ' UTC'
  } catch {
    return iso
  }
}

function ShareButton({ shareId }) {
  const [copied, setCopied] = useState(false)

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(`${window.location.origin}/share/${shareId}`)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      // clipboard not available (e.g. non-HTTPS)
    }
  }

  return (
    <button
      onClick={copy}
      className="text-xs px-3 py-1.5 rounded-full border border-slate-300 text-slate-600 hover:border-blue-400 hover:text-blue-600 transition-colors"
    >
      {copied ? 'Copied!' : 'Copy share link'}
    </button>
  )
}

export default function TranslationResult({ result }) {
  const sev = SEVERITY[result.severity] ?? SEVERITY.low
  const annotated = annotateNotam(result.original_notam, result.abbreviations)

  return (
    <div className={`rounded-xl border-2 ${sev.border} ${sev.bg} p-6 space-y-5`}>

      {/* 1. Parse method warning */}
      <ParseMethodWarning parseMethod={result.parse_method} />

      {/* 2. Severity badge + cached + share */}
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div className="flex items-center gap-3">
          <span className={`text-xs font-bold px-3 py-1 rounded-full ${sev.badge}`}>
            {sev.label}
          </span>
          {result.cached && (
            <span className="text-xs px-2 py-0.5 rounded-full bg-slate-200 text-slate-500">cached</span>
          )}
        </div>
        <ShareButton shareId={result.share_id} />
      </div>

      {/* Translation-failed note */}
      {result.translationFailed && (
        <p className="text-xs text-slate-500 italic">{WARN.TRANSLATION_FAILED}</p>
      )}

      {/* 3. Summary */}
      <p className="text-slate-800 text-base font-medium leading-relaxed">
        {result.summary ?? '—'}
      </p>

      {/* 4. 3-column grid: affected area / valid from / valid to */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-sm">
        <div className="bg-white rounded-lg px-4 py-3 border border-slate-200">
          <p className="text-xs text-slate-400 uppercase tracking-wide mb-1">Affected</p>
          <p className="text-slate-700 font-medium">{result.affected_area || '—'}</p>
        </div>
        <div className="bg-white rounded-lg px-4 py-3 border border-slate-200">
          <p className="text-xs text-slate-400 uppercase tracking-wide mb-1">Valid from</p>
          <p className="text-slate-700">{formatDate(result.valid_from)}</p>
        </div>
        <div className="bg-white rounded-lg px-4 py-3 border border-slate-200">
          <p className="text-xs text-slate-400 uppercase tracking-wide mb-1">Valid to</p>
          <p className="text-slate-700">{formatDate(result.valid_to)}</p>
        </div>
      </div>

      {/* 5. Recommendation */}
      {result.recommendation && (
        <div className="bg-white rounded-lg px-4 py-3 border border-slate-200">
          <p className="text-xs text-slate-400 uppercase tracking-wide mb-1">Recommendation</p>
          <p className="text-slate-700">{result.recommendation}</p>
        </div>
      )}

      {/* 6. Original NOTAM with abbreviation tooltips */}
      <div>
        <p className="text-xs text-slate-400 uppercase tracking-wide mb-2">Original NOTAM</p>
        <pre className="text-xs font-mono bg-white border border-slate-200 rounded-lg p-4 whitespace-pre-wrap text-slate-600 leading-relaxed">
          {annotated}
        </pre>
      </div>

      {/* 7. Abbreviations list */}
      {result.abbreviations?.length > 0 && (
        <div>
          <p className="text-xs text-slate-400 uppercase tracking-wide mb-2">Abbreviations</p>
          <div className="flex flex-wrap gap-2">
            {result.abbreviations.map((a) => (
              <span key={a.term} className="text-xs bg-white border border-slate-200 rounded-md px-2.5 py-1 text-slate-600">
                <span className="font-semibold text-slate-800">{a.term}</span> — {a.meaning}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
