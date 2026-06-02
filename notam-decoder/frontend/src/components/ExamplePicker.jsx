const EXAMPLES = [
  {
    label: 'Runway closure',
    text: 'A1234/24 NOTAMN\nQ) EPWW/QMRLC/IV/NBO/A/000/999/5214N02058E005\nA) EPWA B) 2401150600 C) 2401151800\nE) RWY 29L/11R CLSD DUE TO MAINTENANCE WORK. ACFT OPS ON RWY 15/33 AND RWY 08/26 ONLY.',
  },
  {
    label: 'ILS outage',
    text: 'A5678/24 NOTAMN\nQ) EPWW/QILXX/I/NBO/A/000/999/5214N02058E005\nA) EPWA B) 2401100800 C) 2401172000\nE) ILS RWY 29L CAT II/III UNSERVICEABLE. LLZ AND GP SERVICEABLE. CAT I OPERATIONS ONLY. OCA/H 241FT/200FT.',
  },
  {
    label: 'Frequency change',
    text: 'A9012/24 NOTAMN\nQ) EPWW/QSCXX/I/NBO/A/000/999/5214N02058E005\nA) EPWA B) 2401080000 C) 2401312359\nE) WARSAW APPROACH CONTROL FREQUENCY 120.925 MHZ REPLACED BY 121.350 MHZ.',
  },
  {
    label: 'Bird activity',
    text: 'A3456/24 NOTAMN\nQ) EPWW/QFAHX/IV/NBO/A/000/010/5214N02058E005\nA) EPWA B) 2401010000 C) 2401312359\nE) BIRD ACTIVITY VICINITY AERODROME. LARGE FLOCKS OF MIGRATORY BIRDS PRESENT. BIRD STRIKE RISK ELEVATED. CAUTION ADVISED.',
  },
]

export default function ExamplePicker({ onSelect }) {
  return (
    <div className="flex flex-wrap gap-2">
      <span className="text-sm text-slate-500 self-center">Try an example:</span>
      {EXAMPLES.map((ex) => (
        <button
          key={ex.label}
          onClick={() => onSelect(ex.text)}
          className="text-xs px-3 py-1.5 rounded-full border border-slate-300 text-slate-600 hover:border-blue-400 hover:text-blue-600 hover:bg-blue-50 transition-colors"
        >
          {ex.label}
        </button>
      ))}
    </div>
  )
}
