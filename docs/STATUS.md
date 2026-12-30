# Project status — sales workflow (SI-06 to SI-12)
Updated 2026-12-30 | Works locally end to end. Not deployed and not approved for real customer data.

**SI-22 / Beta release gate: blocked, not release-ready.** SI-19 (#34) remains
open. There is no verified zero-cost deployment plan, hosted operations,
backup/restore drill, deletion reconciliation, or production rollback evidence.
See [SI-22 release evidence](SI-22-RELEASE-EVIDENCE.md) for feature traceability,
local checks, scope changes, and the operational gates. The `/demo/mining` route
uses synthetic data; no public deployment is authorized.

| Work | Current status |
|---|---|
| SI-06 upload, SI-07 lifecycle | Implemented and tested on disposable PostgreSQL. See [SI-06](SI-06-SALES-IMPORT.md), [SI-07](SI-07-IMPORT-LIFECYCLE.md) |
| SI-08 analytics, SI-10 products, SI-11 estimate | API and dashboard implemented; results match the golden fixture. See [SI-08](SI-08-ANALYTICS.md) |
| SI-09 dashboard | Bangla/English screens implemented; checked in Chromium with local Supabase Auth. See [SI-09](SI-09-DASHBOARD.md) |
| SI-12 export | CSV and JSON implemented. See [SI-12](SI-12-EXPORT.md) |
| Frontend CI audit | Fixed GHSA-p9q2-3w37-w9wr by updating the lockfile's `minimatch` to 11.0.31. Local `npm audit --audit-level=low`, `npm ci`, lint, typecheck, 39 tests and production build passed |
| Open before real use | SI-19 release gates, hosted Supabase check, scheduled expiry sweep, non-localhost configuration, `/ready` checks, account and workspace deletion (SI-18), backups/restore with deletion reconciliation, approved privacy and terms, zero-cost feasibility |

## CI dependency audit follow-up — 2026-12-30

Backend CI run `52786368603`, frontend job `163388364029`, failed at `npm audit --audit-level=low`. The audit identified transitive `minimatch` 11.0.13, affected by GHSA-p9q2-3w37-w9wr (`>=11.0.0 <11.0.25`). Updated `frontend/package-lock.json` to resolve `minimatch` 11.0.31 and its compatible transitive dependencies. Local verification passed: `npm ci`, `npm audit --audit-level=low` (0 vulnerabilities), `npm run lint`, `npm run typecheck`, `npm test` (39 tests), and `NEXT_TELEMETRY_DISABLED=1 npm run build`. npm continues to warn about the existing ESLint 10 peer range mismatch. A diagnostic retry also failed at the audit step on the original PR head; the merged head has not been evaluated.

The older entries below are history and no longer describe the current state.

---

# Project status — Batch 03 local verification
Updated 2026-12-09 | PRD v1.2 | Frontend and backend foundation checks passed locally, including browser integration. CI and repository verification remain open.

This section supersedes the historical entries below. The latest frontend commands and smoke results are in the [frontend verification report](FRONTEND-VERIFICATION.md). The [backend dependency audit](DEPENDENCY-AUDIT.md) records supplied results, and the [backend remediation report](B03-BACKEND-REMEDIATION.md) describes the source fixes and baseline checks.

| Work | Current status |
|---|---|
| B01/B02/DM | Prior planning, fixtures and offline proofs retained; production gates remain open |
| B03-01 | Local monorepo prepared; owner repository/remote not confirmed |
| B03-02 / A02 | **Passed locally.** Sandboxed npm ping succeeded. Generated and reviewed the frontend lockfile, updated PostCSS from 8.5.6 to 8.5.34, and audited zero known vulnerabilities. `npm ci`, lint, strict typecheck and the production build passed. npm reported an unsupported ESLint pin. [Frontend verification](FRONTEND-VERIFICATION.md) |
| B03-03 / A05/A07/A08 | **Passed locally on the patched runtime.** 61 pytest tests passed with one `httpx` deprecation warning. `GET /health` returned 200, `GET /ready` returned the expected 503, and response security headers and request IDs were verified |
| B03-R01 / A01 | **Backend dependency security passed locally.** Both hash locks generated, both vulnerability audits passed, development and runtime-only installations succeeded (22 and 14 packages), and all dependency compatibility checks passed |
| B03-04 / A03 (SEC-07) | Pending. Run 52615118527 failed at `npm audit --audit-level=low` because the lockfile used vulnerable `minimatch` 11.0.13 (GHSA-p9q2-3w37-w9wr). The lockfile now uses 11.0.31; local `npm ci`, audit, lint, typecheck, 39 tests and build passed. A fresh hosted run, CI secret scanning and repository settings verification remain open |
| B03-05 / A10 | **Local integration passed.** Production HTTP and Chrome smoke covered all 16 routes, navigation at three widths, synthetic mining, health 200, readiness 503 and a simulated backend failure. README updated. Overall handoff acceptance still depends on B03-04 |
| Other B03-R findings | A04/A06 mining validation, A09 regression coverage and A11/A12 maintainability and demo safeguards remain open |
| B04 onward | Blocked until the remaining Batch 03 foundation gates pass |

The supplied backend run used Python 3.13.12, uv 0.13.13, FastAPI 0.165.2, Starlette 1.10.0 and pytest 9.0.3. The `httpx` warning remains open. The frontend verification used Node 24.21.0 and npm 11.19.0. The next Batch 03 work is A03 workflow and repository verification. This checkout lacks usable Git metadata. Owner approval covers the local scaffold and verification. Remote work and release require separate authorization.

---

## Historical Batch 03 foundation status (superseded)

# Project status — current
Updated: 2026-12-08 | PRD v1.2 | Data Mining preparation complete; Batch 03 local foundation partially verified

This section supersedes older status entries below. No production readiness implied.

| Batch | State |
|---|---|
| B01 Planning/security | Done (planning); runtime gates open |
| B02 Design and fixtures | Done (planning/prototype) |
| DM-01–05 Data Mining prep | Done (design, fixtures, offline algorithms, UI preview and tracking) |
| B03-01 Local Git/monorepo | Done (authoring environment; no remote/commits) |
| B03-02 Frontend scaffold | Source prepared; BLOCKED by npm DNS/lockfile timeout; build/lint/typecheck not run |
| B03-03 FastAPI scaffold | Done (local runtime); fresh install/audit pending |
| B03-04 CI/GitHub | Local config prepared; workflow execution, scans and remote approval pending |
| B03-05 README/integration | Handoff ready; full-stack connectivity blocked by frontend |
| B04 Authentication/database | Pending; do not begin until B03 gates pass |
| B05–B06 Sales processing/dashboard | Pending |
| M01–M05 Production Data Mining | Pending; after B06, before release gates |
| B07–B09 AI, hardening, deployment | Pending |

**Evidence:** 38 pytest passed (20 mining + 18 backend), 8 static foundation checks, actual Uvicorn loopback health 200 / ready 503 and CORS verified, mining preview 3 viewport checks. New fixture: 600 orders, 1113 lines, 392 multi-product orders, 13 itemsets, 6 rules. Prior original sales/reviews unchanged. No real customer data, remote GitHub modification or paid AI call. See `BATCH-03-REVIEW.md`, `data-mining.md` and `codex-batch-03-resume.md`.

**Blocking gate:** npm registry DNS failure; lockfile generation timed out. Need network-enabled reviewed dependency install, actual build/lint/typecheck and full-stack smoke test. Fresh Python install, dependency/secret scans and real CI pending. GitHub repo identity/access unconfirmed (no matching installed repo found); user Ubuntu/Codex environment unverified. Owner approved mining expansion and local foundation, not remote writes/deployment or all remaining commercial defaults. All SEC-01–08 implementation gates remain open. Do not start B04 prematurely.

---

## Historical Batch 01 and 02 records

# Project status
Updated: 2026-12-08 | Batch 02 design and data preparation | PRD v1.1

Status labels: Done (planning) = artifact prepared and statically verified; Approved (design) = owner approved design direction; Pending = not started/not verified; Blocked = dependency missing. None implies code, production or test completion.

## Batch 01 — planning foundation
| ID | Task | Status | Evidence |
|---|---|---|---|
| B01-01 | Review and revise PRD | Done (planning) | PRD v1.1, all SEC-01–08 controls and Q gates linked; overall product scope remains pending |
| B01-02 | Agent rules | Done (planning) | AGENTS v1.1 security/test gates and no-remote rule |
| B01-03 | Architecture baseline | Approved (design); done (planning) | Architecture v1.1: role matrix, staging, lease state machine, budget, deletion/restore; concrete SQL and provider verification pending |
| B01-04 | GitHub workflow and roadmap | Done (planning) | GitHub workflow v1.1 preserved; backlog v1.2 retains 45 stable task IDs and updated acceptance criteria; remote setup not performed |
| B01-05 | Status and decisions | Done (planning) | Decision log v1.1, updated review disposition, this status |

## Security remediation
Owner approved recommended security architecture changes on 2026-12-08 and requested local document updates without GitHub changes. Eight high-priority findings (SEC-01–08) have documented design mitigations; all eight still require implementation and runtime verification at relevant gates. Six medium-priority findings (Q-01–06) have working contracts or explicit later gates; exact taxonomy/API models, numerical defaults and measured operating targets remain open where noted. See `SECURITY-REVIEW.md` remediation appendix and `architecture.md`. Do not mark high risks closed in software until actual evidence exists. No application code, SQL migrations, deployment, live AI or runtime tests performed.

## Approval and dependency register
| Item | State |
|---|---|
| Recommended security architecture | Approved by owner; detailed design documented |
| Overall PRD MVP business defaults | Pending owner confirmation (D04); not blocking reversible B02 preparation |
| Numerical/data/evaluation defaults | Proposed working contracts (D10/D11/D13); freeze at B02/B05/B07 and verify actual limits |
| Repository identity and access | Not confirmed; earlier read-only search found no matching installed repo; no remote changes authorized or made in this revision |
| Ubuntu/zsh, Codex, local repo | Not verified; B03 prerequisite |
| Supabase roles, reauthentication, pooling and actual CI | Pending implementation and verification B03/B04/B08 |
| OpenAI model, endpoint, price, retention, global budget | Pending verification and owner authorization; live AI disabled until approved controls exist |
| Hosting tier, capacity, restore/retention, legal notice, release | Pending B08/B09 and owner approval |

## Next batch — design and test data
B02-01 UX; B02-02 deterministic 500-row sales fixture plus golden KPIs; B02-03 100 fictional labeled reviews and evaluation split; B02-04 prompt/schema/taxonomy; B02-05 Codex implementation prompts and acceptance checks. Reversible design and synthetic-data work can proceed, incorporating approved security contracts. No paid service or real data. Before B03 confirm overall MVP scope and tooling; before B04/B07 freeze concrete SQL, functions and relevant operational values. Public release blocked until all runtime/security/operational gates pass and owner authorizes deployment.

## Local document validation
26 static checks passed on the revised package: expected files, UTF-8 and balanced code fences, 22 PRD sections, 12 feature IDs, stack/roadmap/example preservation, all 45 original backlog IDs, all eight SEC controls and six Q dispositions, decision IDs, cross-document contract markers, deletion API status, approval boundaries, unchanged GitHub workflow, requested-file changes, Markdown table columns, parseable JSON examples and limited credential-pattern scan. This is document-level validation, not SQL execution, source-code review, penetration testing, a comprehensive secret scan or provider verification. ZIP packaging is verified separately against the final file bytes.

## Batch 02 — design and data preparation (completed as planning artifacts)

| ID | Task | Status | Evidence |
|---|---|---|---|
| B02-01 | UX and design system | Done (prototype) | prototype/index.html, screenshots, docs/design-system.md; Chromium smoke checks at 360/768/1440; owner design review pending |
| B02-02 | Sales fixture | Done (fixture) | data/sales.csv, golden JSON, template, 10 negative CSVs and formula text; independently verified Pandas/Decimal metrics |
| B02-03 | Review corpus | Done (fixture) | 100 unique texts, 35 bn/35 en/30 mixed, 30/70 split, authored labels; independent bilingual audit pending |
| B02-04 | Prompt and schema | Done (draft) | prompts/reviews.md, reviews.schema.json, review_output_example.json, evaluation.md; offline schema checks only |
| B02-05 | Codex implementation handoff | Done (planning) | docs/codex-batch-03.md; 5 ordered foundation tasks and acceptance gates, preflight not run on owner's machine |

Actual validation: 34 fixture/schema checks and 74 isolated Chromium smoke checks passed; no real production parser, authentication, database, AI, external navigation or full accessibility tests. The environment blocks direct file/loopback browser navigation, so browser tests used set_content on an isolated page. No network requests in preview checks. No remote GitHub changes. All 45 backlog IDs remain unchanged. Design decisions D14–16 are reversible proposals, not independent owner approvals.

Next: B03 local foundation after confirmation of MVP scope, local tool versions and repository identity/path. Remote actions still require explicit approval. All eight security design risks remain open at implementation/runtime level. AI and public deployment blocked by earlier gates.
