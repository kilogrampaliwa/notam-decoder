# Translation History — localStorage

## Storage
- Key: `notam_history`
- Format: JSON array, max 20 entries, newest first.

### Entry Schema
```json
{
  "share_id":     "string (8 chars)",
  "snippet":      "string (first 60 chars of original_notam, trimmed)",
  "severity":     "low | medium | high",
  "language":     "string (e.g. 'pl')",
  "timestamp":    "ISO 8601",
  "parse_method": "exact | fuzzy | llm"
}
```

## Write Rules
- Add entry after every successful translation (not on share link loads).
- If entry with same `share_id` already exists → move to top, update `timestamp`.
- After adding, cap array at 20 — remove the oldest entries beyond the limit.
- Write to `localStorage` synchronously after each translation.

## HistoryPanel Component
- Collapsible section below the form.
- Header: "History (N)" where N = number of entries.
- Collapsed by default on first visit; remember open/closed state in `localStorage` key `notam_history_open`.

### Entry Row
- Severity dot (red / amber / green, 8px)
- Snippet text (truncated with ellipsis at 60 chars)
- Language flag emoji
- Parse method indicator: nothing for `exact`, ⚠ for `fuzzy`, 🤖 for `llm`
- Time ago (e.g. "2h ago", "just now") — recalculate on render, not stored

### Interactions
- Click entry → call `GET /notam/{share_id}` and render result in `TranslationResult`.
- On 404 → show inline error "This translation has expired." and remove entry from history.
- "Clear history" button at bottom → confirm with browser `confirm()` → clear array → update UI.

### Empty State
"No translations yet." — shown when array is empty.
