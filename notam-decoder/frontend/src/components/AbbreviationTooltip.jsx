import { useState, useEffect, useRef } from 'react'

export default function AbbreviationTooltip({ term, meaning }) {
  const [visible, setVisible] = useState(false)
  const ref = useRef(null)

  // Close on click outside (mobile tap-to-dismiss)
  useEffect(() => {
    if (!visible) return
    const handler = (e) => {
      if (ref.current && !ref.current.contains(e.target)) setVisible(false)
    }
    document.addEventListener('mousedown', handler)
    document.addEventListener('touchstart', handler)
    return () => {
      document.removeEventListener('mousedown', handler)
      document.removeEventListener('touchstart', handler)
    }
  }, [visible])

  return (
    <span ref={ref} className="relative inline-block">
      <span
        className="underline decoration-dotted decoration-blue-400 cursor-help text-blue-700 font-medium"
        onMouseEnter={() => setVisible(true)}
        onMouseLeave={() => setVisible(false)}
        onClick={() => setVisible((v) => !v)}
      >
        {term}
      </span>
      {visible && (
        <span className="absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 z-10 w-48 rounded bg-slate-800 text-white text-xs px-2.5 py-1.5 shadow-lg pointer-events-none">
          {meaning}
          <span className="absolute top-full left-1/2 -translate-x-1/2 border-4 border-transparent border-t-slate-800" />
        </span>
      )}
    </span>
  )
}
