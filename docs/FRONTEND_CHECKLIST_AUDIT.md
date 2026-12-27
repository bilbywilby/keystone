# Frontend Checklist Audit — Keystone Health App

Date: 2026-12-27  
Scope: `app/index.html`, `app/triage.html`, `app/sankey_delta.js` (local/offline static tool, no backend, no external assets)

This maps the Keystone Health frontend to relevant rules from [frontendchecklist.io](https://frontendchecklist.io/rules) (386-rule checklist). Rules that do not apply to a local, offline, file-based health tool are marked N/A with a reason.

## Summary

| Area | Status | Notes |
|---|---|---|
| HTML head / semantics | Applied | doctype, charset, viewport, lang, title, description, color-scheme, theme-color, robots, referrer |
| Accessibility | Applied (high-value) | labels, skip link, focus-visible, aria-live status, semantic headings/sections, keyboard-operable controls, noscript, lang switch updates `html[lang]` |
| Security / privacy | Applied | strict CSP meta, no external resources, no cookies/storage, no data exfiltration, referrer disabled |
| Performance | Applied / N/A | no external requests, scripts at end of body, tiny footprint; CDN/HTTP2/caching N/A for local file |
| CSS | Applied | visible focus, reduced-motion, print styles, responsive layout, readable sizes, no forced zoom disable |
| JS | Applied | no eval, error handling, no console noise, strict mode in sankey module, safe DOM updates (`textContent`/escaped HTML) |
| Images / media / SEO / i18n | Mostly N/A | no images/video/fonts; noindex is intentional for a local tool; EN/ES toggle in triage |

## Applied rules (evidence)

### HTML
- **Doctype / charset / viewport / lang** (`html/doctype`, `html/charset`, `html/viewport`, `html/lang-attribute`): present on both pages.
- **Meta description** (`seo/meta-description`): added for both pages.
- **Title** (`seo/meta-title`): descriptive, unique per page.
- **Noscript fallback** (`html/noscript-tag`): added; explains JS is required and data stays local.
- **Semantic elements** (`html/html5-semantic-elements`): `header`, `main`, `section`, `footer`, `label`, `button`.
- **Unique IDs** (`html/unique-id`): verified.
- **No broken links** (`seo/broken-links`): local links only (`index.html` <-> `triage.html`).
- **Favicon** (`html/favicons`): inline SVG data-URI favicon (works file:// and offline).
- **Telephone format detection**: disabled auto-detection to avoid accidental phone-linking of IDs/numbers on mobile.

### Accessibility
- **Skip navigation link** (`accessibility/skip-navigation`, `accessibility/skip-link`): added on both pages.
- **Form labels** (`accessibility/form-labels`): file input and textarea have associated `<label>`.
- **Accessible names for buttons** (`accessibility/button-name`): all buttons have visible text; language toggle also has `aria-label`.
- **Keyboard navigation / focus order** (`accessibility/keyboard-navigation`, `accessibility/focus-order`): native controls, no positive tabindex (only `tabindex="-1"` on main target).
- **Visible focus styles** (`css/focus-styles`): `:focus-visible` outline on links/buttons/inputs/textarea/summary.
- **ARIA live regions / notifications** (`accessibility/aria-live-regions`, `accessibility/accessible-notifications`): `role="status" aria-live="polite"` for status messages.
- **Copy/print/download actions** (`javascript/error-handling`): report export uses print, Markdown download, and copy-to-clipboard with fallback and status feedback.
- **Language of page** (`html/lang-attribute`): triage updates `document.documentElement.lang` when toggling EN/ES.
- **Color contrast** (`accessibility/color-contrast`): adjusted status colors (`--ok`, `--warn`) for stronger contrast on light background; dark triage palette uses high-contrast text.
- **Reduced motion** (`accessibility/reduced-motion`): `@media (prefers-reduced-motion: reduce)` disables animation/transition/scroll behavior.
- **Text resizing / reflow** (`accessibility/text-resizing`, `accessibility/zoom-reflow`): responsive layout, no disabled zoom, relative/rem/clamp-friendly sizing.
- **Touch target size** (`accessibility/touch-targets`): buttons/controls use >= 44px min target.
- **No autofocus** (`accessibility/autofocus-avoidance`): no autofocus.
- **Decorative/meaningful images** (`images/alt-text`): no raster images; money-flow SVG has `role="img"` + `aria-label` and `<title>/<desc>`.

### Security & privacy
- **Content Security Policy** (`security/content-security-policy`): restrictive meta CSP (`default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'`). `unsafe-inline` is required for the current single-file inline script/style pattern; no remote code is allowed.
- **No mixed/external content** (`security/mixed-content`, `security/https`): N/A for local offline file; no external URLs.
- **No secrets in frontend** (`security/leaked-secrets`): verified.
- **No third-party cookies/tracking** (`privacy/third-party-cookies`, `privacy/cookie-consent`): none; no storage/cookies/network calls.
- **Referrer policy** (`security/referrer-policy`): `no-referrer`.
- **Data minimization** (`privacy/data-minimisation`): files are processed locally in-browser; UI warns against entering SSN/full DOB/medical record numbers.

### CSS / performance
- **Non-blocking / small CSS** (`css/css-non-blocking`, `performance/css-file-size`): small inline CSS, no external stylesheet.
- **Print stylesheet** (`css/css-print`): `@media print` hides controls, uses high-contrast print layout.
- **No intrusive interstitials / no horizontal scroll** (`css/interstitials`, `css/horizontal-scroll`): simple responsive cards/grid.
- **JS at end of body** (`html/defer-async`): scripts load after content.
- **No console/debug code** (`javascript/console-cleanup`): none.
- **Error handling** (`javascript/error-handling`): JSON parse/file-read errors are caught and shown to user.
- **No eval / unsafe dynamic code** (`javascript/avoid-eval`): none.

### Testing / manual checks performed
- Python `unittest` suite: `python3 -m unittest discover -s tests -p 'test_*.py'` (pass).
- JS syntax check: `node --check app/sankey_delta.js` (pass).
- Static grep audit: confirmed no external `http(s)` URLs, no `target="_blank"`, no `eval`, no console statements in app JS/HTML.

## N/A or follow-up (not applied)

| Rule area | Why N/A / follow-up |
|---|---|
| CDN, HTTP/2, HSTS, server caching/compression | Local static files; applies when hosted. If hosted, serve over HTTPS with HSTS, compression, caching, and response headers. |
| Favicons / web manifest / PWA installability | Not required for local audit tool; add if packaged/distributed as a web app. |
| Analytics/consent/cookie banner | No analytics or cookies by design. |
| External images/fonts/third-party scripts | None used (good for privacy/offline). |
| SEO crawl/indexing/sitemap/structured data | Tool is intentionally `noindex,nofollow`; not a public content site. |
| Automated Lighthouse/axe CI | Not wired in this repo; recommended if this becomes a hosted UI. |
| i18n framework | Triage has EN/ES toggle; full string externalization would be needed for more locales. |
| SRI for scripts | No external scripts; SRI N/A. |
| Service worker/offline fallback page | Files already work offline locally; service worker would add complexity and origin constraints. |

## Hosted strict-CSP build
- `scripts/build_hosted_ui.py` externalizes inline CSS/JS from the file:// single-file sources into `dist/hosted/` (content-addressed assets), copies local script deps (e.g. `sankey_delta.js`), removes the CSP meta (HTTP header governs), and emits `csp-manifest.json` + `headers.caddy`.
- `scripts/smoke_hosted_ui.py` performs static smoke checks: no inline scripts/styles/style attributes/event handlers, no CSP meta in hosted HTML, all referenced assets present, and CSP contains no `'unsafe-inline'`.
- Hosted CSP (header): `default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`.

## Pinned CI/PR gate (subset, not all 386 rules)
- Machine-readable subset: `docs/frontend_checklist_gate.json` (priority/status/evidence/justification).
- Validator: `scripts/check_frontend_checklist_gate.py` (fails on blocking critical/high open/fail, missing justification for N/A, missing evidence for pass).
- Test: `tests/test_frontend_checklist_gate.py`.
- CI: `.github/workflows/hosted-ui-smoke.yml` runs the gate on PR/push.

## Next frontend improvements (safe, high value)
1. Add a tiny automated a11y smoke test (axe/pa11y) in CI for hosted builds.
2. Add a web manifest + icons only if the app is packaged for installable/offline-PWA use.
3. Extend `tests/e2e/hosted_ui.spec.mjs` with file:// parity and axe checks (currently covers hosted strict-CSP smoke: load example, paste JSON, copy/download/print, no CSP/page errors).
4. Add a sample fixture picker (local file list) for common cases to reduce user errors.
5. Add Subresource Integrity (SRI) hashes when hosted assets are versioned/published (build already emits SHA-256 hashes in `csp-manifest.json`).
