export const LANGUAGES = [
  { code: 'en', label: '🇬🇧 English' },
  { code: 'pl', label: '🇵🇱 Polski' },
  { code: 'de', label: '🇩🇪 Deutsch' },
  { code: 'fr', label: '🇫🇷 Français' },
  { code: 'es', label: '🇪🇸 Español' },
  { code: 'it', label: '🇮🇹 Italiano' },
  { code: 'pt', label: '🇵🇹 Português' },
  { code: 'nl', label: '🇳🇱 Nederlands' },
  { code: 'cs', label: '🇨🇿 Čeština' },
  { code: 'sk', label: '🇸🇰 Slovenčina' },
  { code: 'hu', label: '🇭🇺 Magyar' },
  { code: 'ro', label: '🇷🇴 Română' },
  { code: 'uk', label: '🇺🇦 Українська' },
  { code: 'ru', label: '🇷🇺 Русский' },
  { code: 'tr', label: '🇹🇷 Türkçe' },
]

export const SUPPORTED_CODES = new Set(LANGUAGES.map((l) => l.code))

export const LANGUAGE_FLAGS = Object.fromEntries(
  LANGUAGES.map((l) => [l.code, l.label.split(' ')[0]])
)

export function detectLanguage() {
  const code = (navigator.language || 'en').slice(0, 2).toLowerCase()
  return SUPPORTED_CODES.has(code) ? code : 'en'
}
