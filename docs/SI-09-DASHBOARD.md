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

**Run locally.** Apply every file in `supabase/migrations` to a local Supabase project, give the
`si_api` role a local password, then set:

- backend: `SI_AUTH_ISSUER=http://127.0.0.1:54321/auth/v1` and `SI_DATABASE_DSN`
- frontend: the values in `frontend/.env.local.example`

Only localhost addresses are accepted, so this is not yet deployable. The privacy and terms pages
are still owner-review drafts.

**Checked.** Unit tests for access, language, empty, error, retry and stale responses, dates and the
upload flow. A Chromium run against the real API and PostgreSQL, with a stand-in Auth server that
signs real ES256 tokens, covered sign-in to deletion at 360, 768 and 1440 px without horizontal
page overflow. It has not been run against a real Supabase Auth instance.
