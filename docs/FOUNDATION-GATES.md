# Foundation gates and PRD implementation map

## Verified baseline and ownership

PR #1 is merged. Main `13b08f151cba5a1fc1262f787581ca2065c85673` passed
[Backend CI run 48849200568](https://github.com/abs-rio09/sales-insight/actions/runs/48849200568):
audit, runtime-verify, tests, smoke, frontend and status all succeeded.
This supersedes this document's former source-import blocker, not every historical
security finding or application release gate. Auth/database/import APIs are not yet implemented.

PR #3 was synchronized by a two-parent merge commit `b0d8f70d99d4de94e89ad9410970582924e9e6a7`:
old docs head `90a1721` plus main `13b08f1`. No rebase, force push or PR merge.
The docs file did not conflict. The merge preserved main's source and protected files.

Claude owns CI and repository hygiene. Do not edit `.github/workflows/backend-ci.yml`,
`.gitattributes`, `.gitignore`, `backend/requirements*.txt` or existing `data/*.csv`.
No main pushes, self-merges, paid services, API keys or real/private datasets.
Dependency or workflow defects must be handed to Claude, not bypassed.

## Current scope decisions

Owner's current order: CSV upload/validation -> cleaning -> KPI API -> bilingual
BDT dashboard -> product insights -> simple forecast -> report export.
Bangla UI is promoted from PRD F12/Could; simple forecast is promoted from deferred
in PRD sections 4/23. These are explicit owner changes, not claims about the old PRD.
Reports start with CSV/JSON (F10); PDF was not newly approved. Review intelligence
is scheduled after the sales MVP, with disabled/mock providers only. Live OpenAI
work remains deferred under zero budget; mock evaluation is not live-model quality.
Security prerequisites for real data remain mandatory, regardless of feature order.

## Issue map

Every linked issue contains acceptance criteria, dependency IDs and applied labels.
The milestone column is the intended grouping; remote milestone creation/assignment
still needs the authenticated CLI metadata step in [Codex handoff](CODEX-MVP.md).
The connector used for issue creation has no milestone-create action.

| ID / issue | Deliverable | Intended milestone | Dependencies |
|---|---|---|---|
| [SI-01 #16](https://github.com/abs-rio09/sales-insight/issues/16) | CSV header contract (F04, 8.1) | MVP | Foundation |
| [SI-02 #17](https://github.com/abs-rio09/sales-insight/issues/17) | Identifier/product cleaning (F04/F05) | MVP | Foundation |
| [SI-03 #18](https://github.com/abs-rio09/sales-insight/issues/18) | Exact KPI kernel (F05, 8.3) | MVP | Foundation |
| [SI-04 #19](https://github.com/abs-rio09/sales-insight/issues/19) | Private schema, tenant isolation (F02/F03) | MVP | Foundation, security review |
| [SI-05 #20](https://github.com/abs-rio09/sales-insight/issues/20) | Auth/workspace onboarding (F02/F03) | MVP | SI-04; SI-14 for UI |
| [SI-06 #21](https://github.com/abs-rio09/sales-insight/issues/21) | Bounded upload/row validation (F04) | MVP | SI-01/02/04/05 |
| [SI-07 #22](https://github.com/abs-rio09/sales-insight/issues/22) | Cleaning preview, commit/history/delete (F04/F10) | MVP | SI-02/06 |
| [SI-08 #23](https://github.com/abs-rio09/sales-insight/issues/23) | Tenant KPI/time-series API (F05) | MVP | SI-03/07 |
| [SI-09 #24](https://github.com/abs-rio09/sales-insight/issues/24) | Bangla/English BDT dashboard (F05/F09/F12) | MVP | SI-08/14 |
| [SI-10 #25](https://github.com/abs-rio09/sales-insight/issues/25) | Rankings/contribution/ABC (F05/F14) | MVP | SI-02/08/09 |
| [SI-11 #26](https://github.com/abs-rio09/sales-insight/issues/26) | Simple forecast (owner scope delta) | MVP | SI-08/09/10 |
| [SI-12 #27](https://github.com/abs-rio09/sales-insight/issues/27) | Safe report export (F10) | MVP | SI-07/08/10/11 |
| [SI-13 #28](https://github.com/abs-rio09/sales-insight/issues/28) | Landing/privacy/terms/guidance (F01/F11) | MVP | SI-05/09 integration |
| [SI-14 #29](https://github.com/abs-rio09/sales-insight/issues/29) | Real frontend test script (F09, 16) | MVP | Foundation |
| [SI-15 #30](https://github.com/abs-rio09/sales-insight/issues/30) | Review import/management (F06) | Beta | SI-04/05/07 |
| [SI-16 #31](https://github.com/abs-rio09/sales-insight/issues/31) | Mock insight contracts/evaluation (F07) | Beta | SI-15 |
| [SI-17 #32](https://github.com/abs-rio09/sales-insight/issues/32) | Durable jobs/history/retries (F08) | Beta | SI-04/15/16 |
| [SI-18 #33](https://github.com/abs-rio09/sales-insight/issues/33) | Workspace/account deletion (F03/F10) | MVP | SI-04/05/07 |
| [SI-19 #34](https://github.com/abs-rio09/sales-insight/issues/34) | E2E/security/performance (13-16/20) | Beta | Sales chain, SI-14/18 |
| [SI-20 #35](https://github.com/abs-rio09/sales-insight/issues/35) | Production basket mining (F13) | MVP | SI-07/10 |
| [SI-21 #36](https://github.com/abs-rio09/sales-insight/issues/36) | Synthetic demo/guidance (F11) | MVP | SI-06/09/13 |
| [SI-22 #37](https://github.com/abs-rio09/sales-insight/issues/37) | Zero-budget release/ops (17/20) | Beta | SI-19, required scope |

Applied labels: backend, frontend, data-mining, docs, ci, good-first-issue,
priority:high, priority:med, priority:low. Beta grouping does not defer security
invariants of an MVP feature. Unapproved subscriptions, integrations, RFM/K-means,
advanced forecasting and live providers remain deferred rather than invented MVP work.

## Independent first slices and verification

SI-01, SI-02 and SI-03 are independent pure Python modules, one small PR each:
[#38](https://github.com/abs-rio09/sales-insight/pull/38),
[#39](https://github.com/abs-rio09/sales-insight/pull/39),
[#40](https://github.com/abs-rio09/sales-insight/pull/40).
They do not expose customer endpoints or claim complete upload/KPI API delivery.
Each uses in-memory synthetic tests and standard library only. API integration
must enforce tenant/lifecycle boundaries and canonical snapshots separately.

Local authoring: 38 + 39 + 43 new tests, and 161 tests with the existing backend.
The authoring runtime differs from audited pins, so actual locked CI evidence
must be checked on each PR head; test counts are not a dependency audit.
The existing frontend job runs `npm test --if-present` but package.json currently
has no test script. Lint/typecheck/build success is not frontend unit coverage;
SI-14 tracks that gap without changing Claude's workflow.

Review current PR runs before approval. Keep all PRs open for owner review;
never self-merge. Dependency-ready work does not authorize skipping auth/RLS,
weakening tests or editing another agent's protected files.
