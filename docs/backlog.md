# Delivery backlog and issue manifest v1.2

Date: 2026-12-08. Planning-only issue manifest, not remotely created. Each batch has five substantial tasks. Dependencies and acceptance gates below are proposed; a task is done only with verified evidence. Batch 01 security design is approved and documented; overall MVP scope, implementation evidence and remote setup remain pending. Do not skip approval or security gates.

## Foundation milestone

| ID | Issue title | Requirements / dependencies | Acceptance gate |
|---|---|---|---|
| B01-01 | Review PRD | F01–F12 | Full PRD inspected; scope and risks recorded |
| B01-02 | Agent development rules | B01-01 | AGENTS contains batch, safety, testing and no-push rules |
| B01-03 | Architecture baseline | B01-01 | Approved security design v1.1 with role matrix, lifecycle and state contracts; verify actual SQL/functions and tests at B04/B07/B08 |
| B01-04 | GitHub workflow and roadmap | B01-01 | Workflow, milestones, task IDs, security checks and release gates prepared; remote execution separate |
| B01-05 | Status and decisions | B01-01 | STATUS and decision log current; review findings linked |
| B02-01 | UX and design system | F01–F10; B01 | Responsive wireframes, states, contrast and keyboard requirements |
| B02-02 | Synthetic sales fixture | F04–F05; Q-02/Q-03 | 500 lines, deterministic expected exact KPIs and invalid fixtures; dates explicit |
| B02-03 | Synthetic review corpus | F06–F08; Q-04 | 100 fictional labeled mixed-language reviews, edge cases, evaluation split |
| B02-04 | AI prompt and schema | SEC-08, Q-04; B02-03 | Schema, IDs, redaction and no-tools/injection policy, evaluation rubric |
| B02-05 | Foundation implementation prompts | B02-01–04 | Codex prompts with ordered tasks, requirements, checks and open decisions |
| B03-01 | Initialize monorepo locally | B02; approved relevant PRD and access | Git initialized or existing repo verified; docs, ignore and env placeholders; no secrets |
| B03-02 | Frontend scaffold | B03-01 | Next.js strict TS, Tailwind, shadcn baseline; lint/type/build pass |
| B03-03 | Backend scaffold | B03-01 | FastAPI /health, /ready and pytest; pinned dependencies; local checks pass |
| B03-04 | CI and approved repository setup | B03-02/03; SEC-07 | Secure workflow, local checks; remote setup/push only after owner approval; record actual CI evidence |
| B03-05 | Developer README and local integration | B03-02–04 | Ubuntu/zsh commands verified; front/back connectivity and documented startup |
| B04-01 | Approve auth and database access contract | B03; SEC-01/02 | Map approved role matrix to concrete SQL/grants, claims, non-exposed schemas and pooling; verify provider support before migration |
| B04-02 | Schema and migrations | B04-01; Q-01 | Constraints, indexes, order consistency, RLS/grants and rollback reviewed |
| B04-03 | Signup/login/reset | F02; B04-01 | Verification, sessions, expired/wrong JWT rejection, protected routes |
| B04-04 | Workspace onboarding and settings | F03; B04-02/03 | One business per owner; repeated creation safe; private settings |
| B04-05 | Tenant isolation tests | B04-02–04; SEC-01/02 | Two users + anonymous across API, DB/RPC and storage; no direct mutation bypass |

## Sales milestone

| ID | Issue title | Requirements / dependencies | Acceptance gate |
|---|---|---|---|
| B05-01 | CSV contract/template | F04; B04; Q-02/03 | Freeze proposed canonical fields, aliases, ID/decimal bounds, order time and date rules using fixtures |
| B05-02 | Bounded parser and staging | B05-01; SEC-05/06 | Strict invalid input rejection, bounded preview, private normalized DB staging, atomic capacity and expiry |
| B05-03 | Atomic import confirmation | B05-02; Q-01 | 500 rows exactly once; concurrent duplicate and order conflict tests pass |
| B05-04 | Import UI/history/delete | B05-03; F04/F09 | Upload errors, confirmation, history, deletion and retry accessible |
| B05-05 | Import integration checks | B05-02–04 | No partial writes, unauthorized access, orphan files or raw-data logs |
| B06-01 | Analytics metric service | B05; F05; Q-02 | Exact golden totals, date/time filters, ties and rounding tested |
| B06-02 | Analytics API and contracts | B06-01 | Consistent snapshot, decimal strings, pagination/bounded date windows and errors |
| B06-03 | KPI and chart components | B06-02 | Revenue, orders, AOV, products and peak period charts match fixtures |
| B06-04 | Filters and responsive dashboard | B06-03; F09 | Loading/empty/error states, 360/768/1440 widths and keyboard access |
| B06-05 | Sales integration/E2E tests | B06-01–04 | Full sales journey and exact dashboard/export contract tested |

## AI milestone

| ID | Issue title | Requirements / dependencies | Acceptance gate |
|---|---|---|---|
| B07-01 | Review CSV/manual entry | B04/B05; F06 | Valid review import, duplicate flags, bounded lists and safe rendering |
| B07-02 | Finalize durable job and quota implementation contract | B02-04; SEC-02–05/08 | Map approved fencing, idempotency, deletion, reservation and provider policy to exact functions, config and tests; confirm budget before live use |
| B07-03 | AI worker and validated publication | B07-02 | Mock provider, strict schema, lease races, deletion and cost gates pass |
| B07-04 | Review insights and run history UI | B07-01/03; F07–F09 | Bilingual evidence, coverage, retry, limitations, no fabricated fallback |
| B07-05 | AI evaluation and abuse checks | B07-03/04 | Held-out metrics, redaction/injection/quotas and provider failure tests; live smoke only with budget approval |

## Release milestone

| ID | Issue title | Requirements / dependencies | Acceptance gate |
|---|---|---|---|
| B08-01 | Export and deletion lifecycle | B05/B07; F10; SEC-04/06 | Safe CSV/JSON; durable deletion, receipt, verified reauth, concurrent cleanup and stale-token tests |
| B08-02 | Landing, privacy and terms | F01; SEC-08 | Honest features and accurate processing/retention notice; legal review gate tracked |
| B08-03 | Accessibility and security hardening | B06/B07/B08-01 | Critical flows keyboard usable; SEC findings verified, dependency/secret scans |
| B08-04 | E2E and load tests | B08-01–03; Q-05 | Two-user full flow, max-size tests, 20-user load and actual results documented |
| B08-05 | Release candidate and test report | B08-01–04 | All Must features verified; no open high-risk findings; limitations documented |
| B09-01 | Approve hosting and provision staging | B08; Q-05 | Budget, provider settings, regions, credentials and retention approved |
| B09-02 | Staging migrations and deployments | B09-01 | Isolated env, smoke tests, auth redirects, CORS and worker verified |
| B09-03 | Monitoring, backup and rollback drill | B09-02 | Actual alert, restore with deletion reconciliation, kill switch and rollback evidence |
| B09-04 | Owner-approved public release | B09-01–03 | All release gates and approvals; production URL and synthetic demo verified |
| B09-05 | Handover and release notes | B09-04 | README, runbook, issue mappings, known limitations and portfolio demo complete |

Suggested labels and milestone mapping: see github-workflow.md. Assign actual issue numbers only after authorized creation. No estimates imply a deadline guarantee.


## Approved Data Mining preparation (local artifacts)
| ID | Issue title | Requirements / dependencies | Acceptance gate |
|---|---|---|---|
| DM-01 | Expand PRD and architecture | F13/F14; owner approval | Metrics, scope, isolation and limits documented |
| DM-02 | Generate basket fixture | DM-01 | Separate deterministic multi-order dataset and golden counts |
| DM-03 | Offline mining PoC | DM-02 | Apriori and FP-Growth parity with exhaustive oracle; edge tests |
| DM-04 | Mining UX design | DM-03 | Synthetic rules and ABC preview, responsive table, clear evidence and caveats |
| DM-05 | Backlog/status and review | DM-01–04 | Record evidence, remaining gaps and no remote modifications |

## Production mining milestone (after B06, before release)
| ID | Issue title | Requirements / dependencies | Acceptance gate |
|---|---|---|---|
| M01 | Freeze production mining contracts and quotas | B04–B06, DM-01 | Auth scope, snapshots, job limits, schemas and deletion races specified |
| M02 | Implement bounded mining worker | M01, DM-03 | Audited mlxtend/reference parity, timeout/cancellation, benchmark and memory tests |
| M03 | ABC service and mining API | M01–02 | Exact money, zero/tie/crossover cases, auth, idempotency, pagination and quota tests |
| M04 | Owner dashboard mining module | M03 | Responsive accessible rules/ABC screens, no fabricated output, filter consistency |
| M05 | End-to-end mining security checks | M01–04 | Two-tenant access, stale result/deletion/restore, resource abuse, load and algorithm parity tests |

B08-03–05 also depend on M05. Original 45 IDs retained; ten new IDs added. All GitHub issue/milestone creation remains subject to owner approval.
