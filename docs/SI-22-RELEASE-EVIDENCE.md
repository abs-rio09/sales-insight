# SI-22: Beta release evidence and operational gate

Updated 2026-12-29 | SI-22 (#37) | Intended milestone: Beta

## Disposition

**Blocked; not a release approval or production-readiness claim.** SI-19 (#34) is
still open. This checkout has local implementation and test evidence, but no
hosted deployment, verified zero-cost operating plan, backup/restore drill,
deletion reconciliation, production monitoring, or rollback drill. The owner
has not authorized deployment. Do not use real customer data or live AI.

Issue #37 is closed for this documentation task, but its checked acceptance
item for measured reliability/performance, backup/restore, and deletion
reconciliation is not supported by the evidence here. Those release gates
remain unmet; issue closure does not establish that they passed.

The synthetic `/demo/mining` page is an offline-capable application route backed
by `frontend/lib/mining-demo.json`, which marks its dataset as synthetic. The
site itself is not publicly deployed. Any future public demo must remain
synthetic-only.

## PRD feature traceability

“Local evidence” below is not evidence of hosted operation, complete release
gates, or real-world performance. SI-06–SI-12 are represented in merged PR #67;
its description says the merged branch bundled PRs #62–66. The named PRs are
traceability references, not separate approvals for release.

| PRD feature | Current state and test evidence | PR/remaining limit |
|---|---|---|
| F01 — landing, privacy, terms | Local pages and guidance exist; `frontend/tests/preview-guidance.test.tsx`. Privacy/terms remain drafts for owner review. | [PR #46](https://github.com/abs-rio09/sales-insight/pull/46); not legal approval or a public site. |
| F02–F03 — auth and workspace | Local Supabase auth and workspace flow; `backend/tests/test_verified_auth.py`, `backend/tests/test_workspace_onboarding.py`, `frontend/tests/local-auth-form.test.tsx`. | [PR #43](https://github.com/abs-rio09/sales-insight/pull/43), [#48](https://github.com/abs-rio09/sales-insight/pull/48), [#51](https://github.com/abs-rio09/sales-insight/pull/51), [#53](https://github.com/abs-rio09/sales-insight/pull/53). Hosted Supabase and account deletion remain unverified. |
| F04 — sales import | Header/cleaning, bounded upload, private staging and import lifecycle tests: `backend/tests/test_sales_headers.py`, `test_sales_cleaning.py`, `test_sales_import.py`, `test_import_api.py`, `test_private_sales_db.py`. | Included in the [PR #67](https://github.com/abs-rio09/sales-insight/pull/67) merged sales-workflow bundle. Disposable/local PostgreSQL only. |
| F05 — sales analytics and product insights | `backend/tests/test_sales_kpis.py`, `test_sales_report.py`, `test_analytics_api.py`, `test_product_insights.py`. | [PR #44](https://github.com/abs-rio09/sales-insight/pull/44), [#45](https://github.com/abs-rio09/sales-insight/pull/45), and [#67](https://github.com/abs-rio09/sales-insight/pull/67). No hosted or concurrent benchmark. |
| F06 — review import/entry | Not implemented in the current integrated workflow; no production review-import test. | SI-15 (#30) remains a prerequisite; see `docs/FOUNDATION-GATES.md`. |
| F07 — AI review analysis | Live AI is deferred; prompt/schema and synthetic evaluation artifacts are drafts, not model-quality evidence. No paid provider call or key was added for SI-22. | SI-16 (#31) remains pending. No bilingual hold-out evaluation has passed. |
| F08 — AI history/retry | Durable AI jobs and history are not implemented. | SI-17 (#32) remains pending. |
| F09 — dashboard | Local bilingual dashboard tests in `frontend/tests/dashboard.test.tsx`; the SI-09 record documents Chromium checks at 360/768/1440 px. | Included in [PR #67](https://github.com/abs-rio09/sales-insight/pull/67). This is not a hosted accessibility or screen-reader audit. |
| F10 — exports and deletion | CSV/JSON export and import deletion have tests in `backend/tests/test_export_api.py` and `backend/tests/test_import_api.py`. Account/workspace deletion and restored-data reconciliation are not implemented/verified. | [PR #67](https://github.com/abs-rio09/sales-insight/pull/67); SI-18 (#33) remains open. |
| F11 — demo/onboarding | Synthetic preview guidance is tested in `frontend/tests/preview-guidance.test.tsx`; mining demo data is explicitly marked synthetic. | [PR #46](https://github.com/abs-rio09/sales-insight/pull/46) and [#67](https://github.com/abs-rio09/sales-insight/pull/67). No public deployment. |
| F12 — Bangla interface | Bangla/English dashboard scope is promoted from the original “Could” priority; dashboard tests and the SI-09 local browser record provide local evidence. | Scope change recorded in `docs/FOUNDATION-GATES.md`; included in the [PR #67](https://github.com/abs-rio09/sales-insight/pull/67) bundle. Not a complete bilingual product or AI evaluation. |
| F13 — market-basket analysis | Offline synthetic-data algorithms only; `tests/test_baskets.py` checks deterministic algorithm/reference behavior. | Production authenticated worker/API is not implemented; SI-20 (#35) and mining integration gates remain. |
| F14 — ABC classification | Exact product ABC calculations have tests in `backend/tests/test_product_insights.py`. | [PR #44](https://github.com/abs-rio09/sales-insight/pull/44); production data mining remains separate. |

Two current scope deltas must remain visible: the simple moving-average forecast
was promoted from deferred scope and has a bounded local test (`backend/tests/test_sales_forecast.py`,
[PR #49](https://github.com/abs-rio09/sales-insight/pull/49)); Bangla UI was
promoted as described above. Live AI remains deferred and disabled. Neither
change closes SI-19 or grants permission to deploy.

## Checks and measured local evidence

Executed in this checkout on 2026-12-29:

| Command | Result |
|---|---|
| `.venv/bin/python -m pytest -q` | **425 passed** in 22.32 s. |
| `cd frontend && npm ci && npm test` | **39 passed** across 6 files. Install emitted existing ESLint peer-dependency warnings; it reported 0 vulnerabilities. |
| `cd frontend && npm run lint` | Passed. |
| `cd frontend && npm run typecheck` | Passed. |
| `cd frontend && npm run build` | Passed; 18 static routes generated. Local build only. |
| `cd frontend && npm audit --audit-level=low` | Passed; 0 vulnerabilities reported. |

PR #71 also changes `frontend/package-lock.json` to remediate the vulnerable
`minimatch` 11.0.13 dependency reported by CI, updating it to 11.0.31 and
refreshing its transitive lockfile entries. This is a development-dependency
lockfile change, not an application-code or migration change; the local
`npm ci`, audit, lint, typecheck, test, and build results above are its
verification scope.

The merged [PR #67](https://github.com/abs-rio09/sales-insight/pull/67)
records a local Chromium journey against Supabase Auth and PostgreSQL 17,
including signup through export/delete, with synthetic data. That report is
prior local evidence, not a hosted or isolated-tenant release gate. The
sanitized HTTP boundary is covered by `backend/tests/test_http_boundary.py`;
it checks request IDs, no-store responses, and that exception/request secrets
are absent from responses and structured logs.

`docs/SI-08-ANALYTICS.md` records one local 100,000-line measurement: all-time
2.6 s, 90-day 0.4 s, and 30-day 0.15 s. Hardware, repeat count and hosted
conditions are not recorded there. These are single-run observations, not
10k-row p95, 20-user load, uptime, or reliability measurements. Those SI-19
benchmarks remain open. Proposed RPO/RTO values are targets only, not achieved.

## Zero-budget feasibility

**Not verified; no hosting provider is proposed.** This task did not verify a
complete, currently available zero-cost combination for the frontend, persistent
API, durable worker, PostgreSQL/Auth, scheduled cleanup, backups/restore,
monitoring, email, domain, and required data retention. A free frontend or
database quota alone would not establish that the full operating model costs
nothing or meets the security and recovery requirements.

Before proposing any host, record dated evidence for each required component:
official pricing/terms, resource and inactivity limits, worker/scheduler
availability, backup and restore capability, data region/retention, egress,
email/domain costs, quota behavior, and the total worst-case recurring cost.
Confirm capacity and deletion/restore controls against PRD §17 and SEC-01–08.
If any mandatory component or backup/recovery requirement is paid, uncertain,
or unavailable at zero cost, record the plan as infeasible at zero budget and
wait for owner direction. Do not provision services, start trials, add
`OPENAI_API_KEY`, or make paid calls.

## Operational procedures and evidence status

The procedures below are **preparation only**. No production host, alert route,
on-call contact, kill switch, backup job, or rollback target has been verified.
Do not represent these steps as an operational capability until exercised in an
authorized staging environment.

### Incident response

1. Record UTC start time, affected release/migration identifiers, sanitized
   request IDs, observed symptoms, and the operator. Never copy tokens, CSVs,
   reviews, prompts, provider output, or deletion receipts into incident notes.
2. For suspected authorization/privacy exposure, unexpected spend, or corrupt
   results, stop public access and new imports/jobs using a tested control. If
   the control is unavailable, keep the service offline and escalate to the
   owner; do not improvise a production change.
3. Preserve only sanitized diagnostics. Determine affected tenants and data
   classes without exposing their contents. The owner must decide notification,
   legal/privacy escalation, and whether to resume.
4. Resume only after the cause is contained, negative access checks pass, and
   the owner approves. Document actions and unresolved risks.

### Rollback and recovery

1. Before an authorized deployment, identify the last known-good frontend,
   backend, and migration versions and verify backward compatibility. No such
   deployed rollback target currently exists.
2. On a release regression, stop new writes and AI dispatch using verified
   controls, then return application components to the known-good compatible
   versions. Do not run destructive down-migrations or treat restoring a
   backup as an application rollback.
3. Restore a backup only into an isolated environment. Reconcile deletion
   requests/tombstones created after that backup from a separately protected,
   durable source; cancel stale work and suppress deleted results before any
   traffic is allowed. If the source is unavailable or reconciliation fails,
   keep the environment offline and escalate.
4. Verify migrations, health/readiness, tenant isolation, stale-token denial,
   deletion status, and synthetic end-to-end checks; retain sanitized evidence
   and obtain owner approval before reopening service.

**Release gates still open:** SI-19 (#34); review/AI scope (SI-15–17); account
and workspace deletion (SI-18); hosted-provider and zero-cost verification;
measured load/reliability; scheduled stage cleanup; backup/restore and deletion
reconciliation; production observability, incident and rollback drills; privacy
and terms approval; Claude coordination for README/SECURITY/CI/repository
settings. Those protected files/settings were not changed for SI-22.
