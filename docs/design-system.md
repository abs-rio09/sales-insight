# Sales Insight — UI/UX specification v0.1

Status: Batch 02 design proposal; not deployed or owner-approved final branding. English UI, Bangla/English review outputs. Prototype at `prototype/index.html` is offline HTML/CSS/JS, not the production stack. Reimplement with Next.js App Router, Tailwind, shadcn/ui and Recharts; do not copy inline HTML event/state code into production. No real credentials or uploads in preview.

## Design direction

Quiet, accessible business dashboard with deep evergreen navigation, soft neutral background, white analytic surfaces, clear BDT totals and explicit sample/AI state labels. Branding direction: wordmark Sales Insight, upward arrow mark, no claim of registered brand. Typography system sans, 14–16 px primary body, 12–13 px supplementary, 24–36 px page titles and 20–30 px KPI values; choose tested Bangla fallback in production (no externally fetched fonts in prototype). Use tabular digits and decimal display. Color not sole carrier of status; target WCAG 2.2 AA, not certified.

| Token | Value / role |
|---|---|
| Canvas | #F4F7F4 |
| Surface | #FFFFFF |
| Ink | #162C2B |
| Secondary ink | #536563 |
| Sidebar | #173A33 |
| Primary CTA | #166B54 |
| Chart | #16856C |
| Border | #DDE5E0 |
| Success background | #E4F4EB |
| Warning | #805112 on #FFF4DC |
| Radius | 14 px cards, 9 px controls |
| Spacing | 4 px base; 12/16/24/32 px groups |

## Pages and state mapping

| PRD route | Prototype hash | Primary interaction / production acceptance |
|---|---|---|
| / | #home | Landing CTA, honest feature copy, demo preview |
| /login, /signup | #login, #signup | Validated auth forms; verified email, failure, pending and retry |
| /forgot-password, /reset-password | #forgot, #reset | Supabase reset flow; generic safe messages; no password in logs |
| /auth/callback | Not simulated | Server validates callback, redirects only approved destinations |
| /privacy, /terms | #privacy, #terms | Placeholder only; approved legal/provider notice required |
| /onboarding | #onboarding | One workspace, transaction-safe repeat, verified session |
| /dashboard | #overview | Date filters, exact KPI cards, daily line, top products, peaks, empty/loading/error |
| /dashboard/sales | #sales | Top ten and full ranked table, accessible daily/weekday/hour tables, coverage |
| /dashboard/uploads | #uploads | Template, bounded validation, row errors, confirm, history, expiry, cancel/delete |
| /dashboard/reviews | #reviews | Sample list; production CSV/manual review entry, duplicates, selection/deletion |
| /dashboard/insights | #insights | Label-only preview; language preference, processing/failure/completion state, evidence |
| /dashboard/settings | #settings | Profile, export, explicit deletion confirmation, reauth and sanitized receipt |

## Layout and components

Desktop: 238 px sidebar, 68 px header, 32 px content padding, 4 KPI cards, 2-column chart region and peak/insights panels. Tablet: 205 px sidebar, 2 KPI columns, stacked chart panels. Mobile 360 px: collapse navigation to menu, 2 compact KPI columns (allow single column on very narrow screens), stacked cards, horizontal scroll only inside tables. Use responsive charts with readable axes, not giant fixed canvas. Keep all controls at least 42–44 px where practical; production menu needs focus trap, Escape, focus restore and outside inert handling. Semantic main/nav/heading/labels, accessible chart data tables, visible focus, live announcements, reduced motion, keyboard navigation. Test actual fonts and contrast, assistive tech, and 200% zoom before release.

Production state matrix: skeleton + aria-busy for fetch, empty with import CTA, success with count/coverage, validation error bounded and sanitized, network failure with safe retry, disabled submission while pending, rate limit with safe retry timing, session expiry with no stale private data, deletion pending with status-only UI. Never present prior or mock AI output as a failed run's result. On dashboard, all displayed metrics use the same date filter and snapshot. Demo has precomputed date ranges as of 30 Nov 2026; production uses local today and custom/all-time ranges per PRD.

## Preview limitations and QA

Prototype simulates valid/invalid import, confirm, empty state, language selection and AI states. Auth forms, actual file inputs, custom date picker, manual review entry, historical CRUD, export/deletion, provider calls and real translations are intentionally not wired. The synthetic label panel is independent of simulated job status and explicitly labeled as such. Review IDs displayed are sample references, not live links. No persisted state. Browser tests injected HTML in an isolated Chromium page because this environment blocks file:// and loopback navigation; 360/768/1440 viewport checks are smoke tests, not end-to-end or full accessibility verification. Screenshots are provided. Owner may review design before B03; adjust branding after feedback.

## Data Mining module

See `data-mining.md` and `prototype/mining.html`. Reuse evergreen design tokens; expose evidence counts and threshold metadata. Synthetic public demo separate from future protected dashboard. No AI-generated metrics or guaranteed promotion outcomes.
