# Keystone Health Easy App (Local)

A simple local browser app for Peepaw & Meemaw. No internet needed. Your file stays on your device.

## Open it
- Option 1: Open `app/index.html` in a browser.
- Option 2 (Termux/local server):
  ```sh
  cd app
  python3 -m http.server 8080
  ```
  Then open `http://localhost:8080` in your browser.

## What it does
- **Easy Bill Checker** (`index.html`): pick a claim JSON file (or paste JSON), see a plain-English summary, print it, or download a Markdown report.
- **Top 3 Triage** (`triage.html`): paste unknowns-ledger / variance JSON or JSONL and see the top blockers and variances (EN/ES toggle).
- Shows a local money-flow chart when claim totals are present (integer cents, no external libraries).
- Includes a built-in example.

## Privacy and safety
- Works offline. No network requests, no analytics, no cookies.
- Files you load are read in the browser only; they are not uploaded.
- Do not load files containing real SSN/full DOB/medical record numbers into shared environments.
- This is not legal or medical advice.

## Files
- `index.html` — Easy Bill Checker (load/paste JSON, summary, money-flow chart, print/download/copy).
- `triage.html` — Top 3 Blockers/Variances (JSON/JSONL, EN/ES toggle).
- `sankey_delta.js` — local integer-cent money-flow SVG renderer (no dependencies).
- `404.html` — simple not-found page for hosted deployments.
- `favicon.svg` / `robots.txt` — static assets.

## Frontend quality notes
- Semantic HTML with labels, skip link, visible focus, and live status updates.
- `noscript` fallback, print styles, reduced-motion support, and strong color contrast.
- Restrictive CSP meta (`default-src 'none'`) appropriate for a local file-based tool.
- Clipboard copy uses secure-context `navigator.clipboard` when available and a safe fallback with status feedback.
- See `docs/FRONTEND_CHECKLIST_AUDIT.md` for the rule-by-rule mapping.

## Hosted build (strict CSP, no `unsafe-inline`)
The single-file `app/index.html` / `app/triage.html` remain the file:// source of truth. For hosted deployments, generate an externalized bundle:

```sh
python3 scripts/build_hosted_ui.py --app-dir app --out-dir dist/hosted
python3 scripts/smoke_hosted_ui.py --dist dist/hosted
```

Serve `dist/hosted/` with the CSP header from `dist/hosted/headers.caddy` (or equivalent). The hosted build removes inline scripts/styles and the CSP meta so HTTP headers govern.
