# SI-09: Bangla/English sales dashboard

| Page | Shows |
|---|---|
| `/dashboard` | KPIs, change from the previous period, revenue chart, top 10 products, 7-day estimate |
| `/dashboard/sales` | ABC groups, up to 100 products, busy weekdays and hours |
| `/dashboard/uploads` | Template, file check, row-by-row problems, preview, confirm, history, delete |
| `/onboarding` | Workspace creation, also shown on the dashboard when a new owner first signs in |

All figures come from the authenticated API; no page has built-in sample numbers. Amounts are
formatted from the API's decimal strings without going through a float. Only chart geometry uses
numbers, and every chart has a table with the exact values.

**Session.** The Supabase session stays in memory for the tab, as in SI-05. Moving between pages
keeps it, reloading the page signs the owner out. Only the language choice is stored in the browser.
Keeping people signed in across reloads needs an owner decision about browser storage.

**Run locally.** `bash scripts/local_app.sh` starts local Supabase in Docker, applies the migrations,
and runs the backend and frontend on 127.0.0.1. Ctrl+C stops the app and
`bash scripts/local_app.sh stop` stops Supabase; imported data stays for the next start. It needs
Docker, Node.js 22.16+ and Python 3.13 or 3.12. Upload `data/sales.csv` to try it. The Supabase CLI
prints a notice about 0.0.0.0, but the script's Docker network publishes the ports on 127.0.0.1 only.

Only localhost addresses are accepted, so this is not yet deployable. The privacy and terms pages
are still owner-review drafts.

**Checked.** Unit tests for access, language, empty, error, retry and stale responses, dates and the
upload flow. A Chromium run against local Supabase Auth and PostgreSQL 17 (CLI 3.8.0) covered real
sign-up and sign-in through deletion at 360, 768 and 1440 px without horizontal page overflow. A
hosted Supabase project has not been tried.
