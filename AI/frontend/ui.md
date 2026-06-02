# Frontend UI Specification

## General
- Language: English only — no i18n, no translations of UI strings.
- Framework: React 18 + Vite + TailwindCSS.
- Max content width: `max-w-3xl`, centered.
- Responsive: mobile-first. All components must work on 375px width.

## Routes
- `/` — main app (form + result)
- `/share/:id` — loads `GET /notam/{id}` on mount, renders `TranslationResult`

## Components

### App.jsx
State: `result`, `loading`, `error`.
Renders: header, `NotamForm`, `HistoryPanel`, spinner, `TranslationResult`.

### NotamForm
- Mode toggle: "Paste NOTAM" | "ICAO code" (pill buttons)
- Language selector: dropdown, 15 options, shows flag emoji + language name in native script
  ```
  🇬🇧 English, 🇵🇱 Polski, 🇩🇪 Deutsch, 🇫🇷 Français, 🇪🇸 Español,
  🇮🇹 Italiano, 🇵🇹 Português, 🇳🇱 Nederlands, 🇨🇿 Čeština, 🇸🇰 Slovenčina,
  🇭🇺 Magyar, 🇷🇴 Română, 🇺🇦 Українська, 🇷🇺 Русский, 🇹🇷 Türkçe
  ```
- Default language: `navigator.language.slice(0,2)` if in supported list, else `"en"`.
- Textarea (text mode): monospace, 6 rows, resizable vertically.
- ICAO input: 4-char, uppercase forced, monospace, large font.
- `ExamplePicker`: shown in text mode only, below textarea.
- Submit: full-width blue button "Translate".
- Inline error below input.

### ExamplePicker
4 example buttons: "Runway closure", "ILS outage", "Frequency change", "Bird activity".
Click → fills textarea, does NOT auto-submit.

### TranslationResult
Layout top-to-bottom:
1. `ParseMethodWarning` (if `parse_method !== "exact"`)
2. Severity badge + cached badge + `ShareButton`
3. Summary (bold, large)
4. 3-column grid: Affected area | Valid from | Valid to
5. Recommendation box
6. Original NOTAM (monospace, with `AbbreviationTooltip` on known terms)
7. Abbreviations list (chips)

### ParseMethodWarning
```jsx
// fuzzy → amber background, ⚠ icon
// llm   → orange background, 🤖 icon
// exact → renders nothing
```
Message text from `messages.js`.

### AbbreviationTooltip
- Underlined dotted blue term.
- Desktop: hover shows tooltip above.
- Mobile: tap toggles tooltip (click outside to close).

### ShareButton
- "Copy share link" → copies `window.location.origin + "/share/" + share_id`.
- Changes to "Copied!" for 2s, then resets.

### HistoryPanel
See `history.md`.

## Severity Colors (WCAG AA compliant)
| Severity | Card bg | Border | Badge bg | Badge text |
|---|---|---|---|---|
| high | red-50 | red-300 | red-600 | white |
| medium | amber-50 | amber-300 | amber-500 | white |
| low | green-50 | green-300 | green-600 | white |

## API Communication
Base URL: `import.meta.env.VITE_API_URL ?? "http://localhost:8000"`.
All errors display message from `detail` field of error response.
On `X-Translation-Failed: true` header → show subtle inline note: "Translation unavailable — showing English."
