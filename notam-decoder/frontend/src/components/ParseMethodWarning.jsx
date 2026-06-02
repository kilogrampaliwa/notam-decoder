import { WARN } from '../messages'

export default function ParseMethodWarning({ parseMethod }) {
  if (!parseMethod || parseMethod === 'exact') return null

  const isFuzzy = parseMethod === 'fuzzy'
  return (
    <div
      className={`flex items-start gap-2 rounded-lg px-4 py-3 text-sm border ${
        isFuzzy
          ? 'bg-amber-50 border-amber-300 text-amber-800'
          : 'bg-orange-50 border-orange-300 text-orange-800'
      }`}
    >
      <span className="flex-shrink-0">{isFuzzy ? '⚠' : '🤖'}</span>
      <span>{isFuzzy ? WARN.FUZZY_PARSE : WARN.LLM_PARSE}</span>
    </div>
  )
}
