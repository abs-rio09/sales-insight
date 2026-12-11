# Sales Insight — Product Requirements Document

| Field | Value |
|---|---|
| Version | 1.2 |
| Date | 2026-12-08 |
| Status | Security and data-mining expansion approved; Batch 03 local foundation authorized; remaining business/operational defaults pending |
| Product | Sales Insight — AI SaaS |
| Release | MVP 1.0 |
| Market | Small businesses in Bangladesh |
| Audience | Product owner, engineering team, Codex, QA |

## 1. Executive summary

Sales Insight is a responsive, multi-tenant web application that helps small Bangladeshi businesses turn sales CSV files and manually supplied customer reviews into reliable business analytics and actionable AI-assisted feedback summaries. It serves merchants who lack dedicated analysts or sophisticated business intelligence tools.

The MVP will provide secure business accounts, validated data imports, deterministic sales metrics, interactive dashboards, and bilingual (Bangla and English) review insights. It will be publicly deployed, documented, and tested. Public deployment is not itself evidence of commercial readiness; the launch gates in this document must be satisfied.

## 2. Problem, vision and objectives

### 2.1 Problem

Small merchants often maintain orders in spreadsheets and receive customer feedback through Facebook or other channels. Understanding revenue trends, popular products, and recurring complaints requires manual work. Generic analytics tools may be too complex or poorly suited to local language, currency, and workflows.

### 2.2 Vision

Enable a merchant to upload existing business data and understand what sold, when it sold, and what customers are saying, without needing programming or analytics expertise.

### 2.3 Objectives and proposed success measures

| Objective | MVP target / measurement |
|---|---|
| Easy onboarding | At least 4 of 5 pilot users independently complete signup, first import and dashboard viewing within 10 minutes |
| Accurate analytics | All documented golden-dataset calculations match expected values exactly to the paisa |
| Useful AI output | At least 80% of themes in a manually labeled evaluation sample are correctly supported by review evidence; assess Bangla and English separately |
| Safe isolation | No cross-business reads, writes or object access in security tests |
| Reliable imports | At least 95% of valid pilot-format files import successfully; invalid data receives actionable errors |
| Responsive experience | Core workflows usable at 360 px mobile and desktop widths |

Targets are proposed release criteria, not measured results. Record pilot sample sizes and results before launch. Security architecture changes were approved by the owner in the Batch 01 remediation request on 2026-12-08; implementation and release gates remain unverified. See `docs/decisions.md`, `docs/architecture.md`, and `docs/SECURITY-REVIEW.md`.

## 3. Target users and jobs to be done

- **Primary:** owners of Facebook-based shops, small retailers, clothing stores and home businesses in Bangladesh who maintain basic sales records.
- **Secondary:** managers who need to summarize sales and customer feedback. Multi-user invitations and staff roles are deferred; the MVP supports one owner per business.
- **Jobs:** identify best-selling products, compare periods, find peak selling times, recognize repeated complaints, and decide what to improve.
- **Constraints:** mixed Bangla/English/Banglish text, inconsistent CSV formats, mobile browsers, variable internet quality and limited budgets.

## 4. Scope and priorities

| ID | Capability | Priority |
|---|---|---|
| F01 | Public landing page, privacy notice and terms | Must |
| F02 | Email signup, verification, login, logout, reset password | Must |
| F03 | Create and manage one business workspace per owner | Must |
| F04 | Sales CSV template, upload, preview, validation, import history and deletion | Must |
| F05 | Sales KPIs, daily trends, top products, peak days/hours, date filter | Must |
| F06 | Review CSV upload and manual review entry | Must |
| F07 | AI review sentiment, complaints, praise, evidence and suggested actions | Must |
| F08 | AI analysis history, retry and clear error states | Must |
| F09 | Responsive dashboard, empty/loading/error states | Must |
| F10 | Data export, account/business deletion workflow | Must |
| F11 | Demo dataset and onboarding guidance | Should |
| F12 | Bangla interface translations | Could; bilingual review analysis is mandatory |
| F13 | Market basket analysis (Apriori and FP-Growth) | Must; approved expansion |
| F14 | ABC product revenue classification | Must; approved expansion |

**Out of scope:** automatic Facebook scraping or API integration, payment processing, billing subscriptions, inventory management, POS integration, forecasting, chatbot, PDF reports, multi-currency, multi-store accounts, staff invitations and native mobile apps. No marketing claims about these features until implemented. Pricing remains an unvalidated business hypothesis; MVP access is free/pilot-only.

## 5. User journeys

1. Visitor opens landing page → signs up → verifies email → logs in → creates business workspace (name, timezone fixed to Asia/Dhaka for MVP).
2. Owner opens Sales Upload → downloads template or selects CSV → previews validation results → confirms import → sees completion → opens dashboard.
3. Owner selects a date range → sees revenue, order count, units, average order value, trends, products and peak periods; changes filters and sees consistent results.
4. Owner uploads review CSV or enters review text → reviews accepted items → chooses output language → explicitly starts AI analysis → sees processing status → views evidence-backed findings.
5. Owner views import and analysis history → deletes selected data or exports own data → updates settings or requests account deletion.

Unverified users cannot access private business data. Empty dashboards explain how to upload data; failure screens preserve safe retry paths.

## 6. Information architecture and UX

| Route | Access | Purpose |
|---|---|---|
| `/` | Public | Product value, features, CTA and demo preview |
| `/login`, `/signup`, `/forgot-password`, `/reset-password` | Public | Auth flows |
| `/auth/callback` | Auth callback | Complete verified authentication |
| `/privacy`, `/terms` | Public | Data handling and usage terms |
| `/onboarding` | Authenticated | Create business workspace |
| `/dashboard` | Owner | KPI overview and date filters |
| `/dashboard/sales` | Owner | Detailed sales charts and product metrics |
| `/dashboard/uploads` | Owner | Sales upload, validation and import history |
| `/dashboard/reviews` | Owner | Review upload, entry, list and deletion |
| `/dashboard/insights` | Owner | AI results, history and retry |
| `/dashboard/settings` | Owner | Business profile, export and deletion |
| `/dashboard/mining` | Owner | Market basket rules and ABC analysis |

Use Next.js App Router, Tailwind CSS and shadcn/ui. Use Recharts for charts, with accessible text/table alternatives. Prefer a clean light interface with optional dark theme only after core work. Provide keyboard navigation, visible focus, labeled inputs, readable Bangla text, reduced-motion respect and sufficient contrast (WCAG 2.2 AA target). Mobile navigation collapses into an accessible menu. Display BDT with ৳ or BDT and explicit date ranges; use `Intl` formatting where practical.

## 7. Functional requirements and acceptance criteria

### F01–F03: Public site, auth and tenancy

- Supabase Auth handles email/password, verification and reset; never store passwords in application tables.
- Protected routes and every backend request enforce authentication, current verified-account status and active workspace ownership independently of UI state. The browser cannot query or mutate domain tables, staging data or privileged RPCs directly; see sections 9–10.
- Onboarding creates exactly one business per owner in a transaction; repeated requests do not create duplicates.
- **Acceptance:** a new user completes auth/onboarding; unauthenticated access fails; a second user cannot access the first user's workspace even with guessed IDs; logout invalidates local session use.

### F04: Sales import

- Accept UTF-8/UTF-8 BOM CSV only, with header mapping for documented aliases and a downloadable canonical template. MVP limits: 5 MB and 10,000 data rows per file (configurable).
- Use a two-stage validation/confirmation flow. Show row count, accepted totals, bounded row-level errors and preview. Reject the entire import if any invalid row remains; never silently drop rows. Stream and enforce actual byte limits before parsing; reserve quota and staging capacity atomically. No unbounded whole-body buffering, decompression or remote URL fetching.
- Parse with Pandas using explicit types and strict date/decimal validation. Reject malformed CSV, missing fields, invalid quantities, ambiguous dates, negative prices and excessive discounts. Treat text as data, never executable formulas.
- Prevent repeat imports using per-business content hash and source line identity; reject overlapping line IDs atomically. A repeated confirmation returns the original result or a clear conflict.
- Stage only validated normalized data in private PostgreSQL staging tables (maximum 24 hours); discard raw upload bytes after parsing, including temporary files. No browser-accessible bucket or raw-file URL. Atomically remove staging data at commit or deletion; an expiry sweeper handles abandoned stages. Persist normalized rows and sanitized import metadata. This intentionally avoids a separate object-storage credential in MVP.
- **Acceptance:** a 500-row valid fixture imports exactly once; corrupt files and duplicate/overlapping rows produce useful errors; deleting an import removes its sales rows and updates metrics; no partial commits on failure.

### F05: Sales analytics

- Default date range: last 30 local calendar days through today; allow custom inclusive date range, last 7/30/90 days and all time.
- KPIs: net sales revenue, distinct orders, units sold, average order value; include previous equal-length period comparison when applicable. If prior value is zero, percentage change is unavailable, not infinity.
- Charts: daily revenue line (zero-fill missing calendar days), top 10 products by revenue, weekday and hour revenue distributions; include ranked product table with units and revenue.
- Peak weekday/hour is determined by highest summed net revenue across selected data, with deterministic tie handling. If canonical order time is unavailable, exclude those rows from hourly analysis and disclose coverage; never invent times.
- All KPIs use the same filters and data snapshot. Do not label revenue as profit; costs, tax breakdown, returns and shipping are not modeled in MVP. Bound custom daily date ranges (proposed 366 days); for longer all-time ranges use labeled monthly buckets, with exact totals over all retained data. Reject out-of-policy windows instead of silently truncating.
- **Acceptance:** golden fixtures match all formulas; empty data displays zero KPIs and no misleading rankings; date boundary tests use Asia/Dhaka; charts remain usable on mobile.

### F06–F08: Reviews and AI insights

- Support pasted/manual review text and review CSV. MVP limits: 1 MB, 1,000 reviews per import, 2,000 characters per review; cap analysis at 100 selected reviews per run. Disclose coverage and allow user to choose a subset/date range.
- Accept Bangla, English and mixed/Banglish reviews; optional rating and review date. Reject blank text and invalid ratings. Do not require customer names, contact details or Facebook credentials.
- Explicitly initiate AI analysis after showing a notice about external AI processing. Redact detectable email addresses, phone numbers and other obvious identifiers before sending; block outbound content that fails redaction checks or violates the sensitive-data policy. Warn users not to upload sensitive personal data. Redaction is best-effort, not a guarantee. No external AI calls until provider settings, budget and disclosure are verified and authorized.
- Produce per-review sentiment (positive, neutral, negative, mixed, unknown) and aggregate themes, complaints, praise and suggested actions, with source review IDs and confidence/uncertainty notes where justified.
- Choose Bangla or English summary output. Keep source language intact in the stored review; do not invent quotations, counts, financial results or customer identities.
- Save analysis run status and validated structured output. Use atomic claims, lease fencing, idempotency, and budget reservations; retry only eligible failures within a fixed attempt cap. Ambiguous provider outcomes do not trigger automatic retries. No fabricated result when the AI provider is unavailable.
- **Acceptance:** all results conform to schema, cited IDs belong to the selected authorized reviews, computed sentiment counts reconcile, injection-like review text cannot override instructions, and deleted source data invalidates dependent insights.

### F09–F10: Responsive UX, export and deletion

- Every asynchronous screen has loading, success, empty, error and retry behavior; show clear status for imports and analysis.
- Export own normalized sales/review data and AI results as CSV/JSON; neutralize spreadsheet formula injection in CSV exports. Do not expose secrets or another tenant's data.
- Delete imports, reviews, insights or workspace after explicit confirmation. Workspace/account deletion is asynchronous and durable: immediately disable access and enqueue, invalidate affected runs, then perform resumable cleanup. Account deletion additionally requires one-time verified reauthentication and removes the auth identity last. Old tokens cannot revive deleted accounts. External processing already authorized may finish; it cannot republish deleted data. Document provider retention, backup expiry and restore handling; do not promise immediate physical erasure everywhere.
- **Acceptance:** owner can export and delete data; dependent rows/results are removed or invalidated; cross-tenant export and deletion attempts fail.

## 8. Data contracts and metric definitions

### 8.1 Canonical sales CSV

```csv
order_id,line_id,order_date,order_time,product_name,sku,quantity,unit_price,discount_amount
ORD-0001,L-0001,2026-11-01,14:30,T-shirt,TS-001,2,550.00,50.00
ORD-0001,L-0002,2026-11-01,14:30,Cap,CAP-001,1,250.00,0.00
```

| Field | Rule |
|---|---|
| order_id | Required stable string, 1–100 characters after trimming; case-sensitive; preserve leading zeros |
| line_id | Required stable unique string, 1–100 characters after trimming; case-sensitive; preserve leading zeros |
| order_date | Required ISO YYYY-MM-DD; local business date |
| order_time | Optional HH:mm[:ss], local time |
| product_name | Required nonblank string, max 200 characters |
| sku | Optional string, max 100 characters; use canonical SKU namespace when present, otherwise name namespace |
| quantity | Integer 1–10,000 (proposed pilot bound) |
| unit_price | Nonnegative BDT decimal, max two decimal places; proposed bound 1,000,000,000.00 |
| discount_amount | Optional line-level BDT discount; defaults to zero; cannot exceed quantity × unit price |

Only completed sales belong in the MVP dataset. Order IDs may repeat across lines; enforce one canonical order date and at most one distinct supplied order time per business/order across all active imports. A missing time can be filled from another active line for the same order, not invented. On import deletion recompute canonical time from remaining reported values (or NULL) and remove orphan orders; serialize order mutations per business. Reject conflicting dates/times atomically. Hourly metrics use canonical order time for all lines in that order, and report coverage. No duplicate lines, returns or negative adjustments. Preserve ID leading zeros; reject control characters in identifiers. Do not accept scientific notation for money. Use Decimal/integer paisa and PostgreSQL NUMERIC, not binary floating point for money. Reject out-of-bounds quantities and prices before multiplication; validate discounts against exact gross and use sufficiently wide exact aggregates without narrowing casts.

Proposed canonical normalization for B02/B05 confirmation: trim identifiers without case folding; NFC-normalize product/SKU text, trim, collapse internal whitespace and casefold for product keys; prefix with `sku:` or `name:` to prevent collisions. A line with no SKU is not implicitly merged with an SKU line. Use the lexicographically smallest normalized display name for a grouped key (stable Unicode code-point ordering); preserve original text separately. Headers: trim and casefold ASCII canonical names; explicit aliases only (`order_number` → `order_id`, `line_number` → `line_id`, `date` → `order_date`, `time` → `order_time`, `product` → `product_name`, `qty` → `quantity`, `price` → `unit_price`, `discount` → `discount_amount`). Reject unknown/duplicate headers, including duplicate aliases after mapping, invalid UTF-8, NUL bytes, malformed quoting and excess field lengths. Optional columns may be absent; required columns must be present. B05-01 freezes these defaults with fixtures and API examples.

### 8.2 Canonical reviews CSV

```csv
review_id,review_date,rating,review_text
REV-0001,2026-11-02,5,"পণ্যের মান খুব ভালো। Fast delivery!"
REV-0002,2026-11-03,2,"Delivery late chilo, packaging could be better."
```

`review_text` required; `review_id` optional stable source ID (1–100 characters if supplied); every stored review always has an independent internal UUID, and absent source IDs remain NULL. `review_date` optional ISO date; `rating` optional integer 1–5. Detect repeated source IDs within each business and duplicate file imports. Manual text entry creates one review. Text duplicates without stable source IDs are flagged for explicit owner acknowledgement before commit, not silently merged. Proposed review aliases: `source_review_id` → `review_id`, `date` → `review_date`, `stars` → `rating`, `text` → `review_text`; same header rejection rules as sales. Review text is limited to 2,000 Unicode characters. Treat all text as untrusted.

### 8.3 Metric definitions

| Metric | Formula |
|---|---|
| Gross sales | Sum(quantity × unit_price) |
| Net sales revenue | Sum(quantity × unit_price − discount_amount) |
| Orders | Count distinct order_id |
| Units sold | Sum(quantity) |
| Average order value | Net sales / orders, or 0 when no orders |
| Product ranking | Net sales grouped by product key, descending; ties by stable product key |
| Period change | (current − previous) / previous × 100, only if previous > 0 |
| Best weekday/hour | Maximum grouped net sales for observed buckets; ties choose earliest (Monday first; hour 00–23) and disclose ties; no peak for zero total or no observations |

Use inclusive local date filters, with previous period immediately preceding the selected interval. All-time view omits comparison. Aggregate exact decimals first; round display values to two decimals with decimal ROUND_HALF_UP (proposed contract). Return decimal money as strings in APIs; chart conversion to numbers is for visualization only. For the example CSV, revenue is BDT 1,300.00, orders 1, units 3 and AOV BDT 1,300.00.

## 9. Architecture and technology

```mermaid
flowchart TD
    U[Business owner browser] --> W[Next.js frontend]
    W --> A[Supabase Auth]
    W -->|HTTPS + user access token| B[FastAPI backend]
    B -->|Restricted DB role + transaction identity| D[(Private PostgreSQL schemas / forced RLS)]
    B --> P[Pandas + Decimal analytics]
    D --> S[Private normalized staging]
    D --> J[Durable analysis jobs and quotas]
    K[Python job worker] -->|Narrow job functions| J
    K -->|Redacted reviews only| O[OpenAI API]
    C[Isolated cleanup runner] -->|Narrow cleanup functions| D
    C -->|Server-only Auth admin credential| A
```

| Layer | Technology / responsibility |
|---|---|
| Web | Next.js, TypeScript, Tailwind CSS, shadcn/ui, Recharts |
| API | Python FastAPI, Pydantic, Pandas, pytest |
| Data | Supabase PostgreSQL, versioned SQL migrations, forced RLS, private staging tables |
| Identity | Supabase Auth; verify signature and claims plus current account eligibility server-side |
| AI | OpenAI API structured output; model and pricing configurable, provider settings verified before activation |
| Worker | Python worker, PostgreSQL durable queue; isolated cleanup role/process for Auth admin |
| Deployment | Vercel, Render API/worker and hosted Supabase (proposed) |
| CI | GitHub Actions, synthetic checks, owner-controlled deployment |

FastAPI is the sole business-data boundary. The browser uses only public Auth configuration and user tokens. Domain, staging, job and ledger schemas are not exposed in the Supabase Data API; revoke table, sequence, schema and function access from anonymous/authenticated browser roles (including default grants). Do not rely on obscurity or RLS alone. Ordinary API connections use a dedicated non-owner, non-BYPASSRLS role. After JWT verification, begin a transaction and set verified identity with a parameterized transaction-local setting; never accept tenant/role settings from request data. Every protected operation checks current account eligibility and workspace state. Missing/invalid identity denies access. Transaction pooling must preserve the whole transaction, and tests must prove identity is cleared on commit/rollback. Sensitive mutations run through narrowly scoped database operations with validated inputs, explicit grants and enforced state/tenant checks. Worker and cleanup roles use separate credentials and restricted functions, not general service-role data access. Migrations have isolated credentials; Auth admin key is isolated in the deletion runner only. See `docs/architecture.md` for the normative role and function boundaries, lifecycle lock order and failure policy.

Use one repository, no Redis/Kubernetes/microservices or additional queue provider. Private normalized staging in PostgreSQL eliminates raw-object access and storage credentials for MVP; review DB capacity and expiry before release. Jobs are durable with atomic claims, fencing tokens, idempotent state transitions and cost reservations. Exactly-once external billing is not guaranteed. Deletion and publication serialize on lifecycle state; in-flight authorized requests cannot be recalled, but late results are discarded. No provider calls until deployment controls are verified.

## 10. Database design

All business tables have UUID primary keys unless stated, UTC `timestamptz` audit fields and tenant-aware constraints. Supabase `auth.users` is Auth-managed. Names below are logical tables; the exact migration SQL, role grants and function signatures are implementation deliverables at B04/B07. Use non-exposed `app_private`, `stage_private`, `ops_private` schemas (or equivalent isolated names).

| Table | Key fields / constraints |
|---|---|
| account_lifecycle | user_id PK; active/deleting/deleted; version; current deletion request ID; minimal guard survives cleanup until stale-token/restore controls are satisfied; no cascading FK to auth.users |
| profiles | user_id PK/FK auth.users, display_name, created_at |
| businesses | id, owner_id UNIQUE FK auth.users, name, timezone Asia/Dhaka, status active/deleting, lifecycle_version, created_at, updated_at |
| imports | id, business_id, kind, content_hash, sanitized filename, status, row_count, bounded error_summary, expires_at, created_at, committed_at; partial unique committed hash per business/kind |
| staged_sales / staged_reviews | business_id, import_id, row_number, validated normalized fields, expiry; composite FK to imports; bounded retention and capacity |
| orders | business_id, order_id composite PK, canonical order_date, order_time nullable |
| sales | id, business_id, import_id, order_id, line_id, reported_order_date, reported_order_time nullable, product_name, product_key, sku nullable, quantity INT, unit_price NUMERIC(14,2), discount_amount NUMERIC(18,2); UNIQUE(business_id,line_id), tenant-aware order/import FK |
| reviews | id internal UUID, business_id, import_id nullable, source_review_id nullable, review_date nullable, rating nullable, review_text, created_at; partial unique (business_id,source_review_id) |
| analysis_runs | id, business_id, status, output_language, model, prompt_version, request_key, input_hash, result JSONB nullable, error_code, attempts, available_at, lease_until, lease_token, dispatch_state, created_at, completed_at; UNIQUE(business_id,request_key); separate minimal replay marker for removed run until replay expiry |
| analysis_run_reviews | business_id, run_id, review_id; composite PK/FKs; immutable selected IDs while run eligible |
| quota_counters / budget_reservations | business/date counters, global pilot budget in exact smallest accounting units, per-run reservation and actual/uncertain cost; atomic admission and settlement; prevent negative counters, duplicate settlement |
| ai_attempts | run_id, attempt_number unique, dispatch state, lease generation/token, bounded provider request metadata and usage, cost status; no raw prompt/output logs; retain only minimal audit linkage per retention policy |
| deletion_requests | opaque request ID, owner/workspace reference while cleanup required, scope, status, checkpoint, retry state, timestamps; survives business cascade; restrict access to own sanitized status; remove identifying linkage after retention need |

**Integrity:** positive bounded quantity, bounded prices/discounts, exact check discount <= quantity × price, rating 1–5, valid states. Composite foreign keys include business_id to prevent cross-tenant references. Serialize import commit/delete per workspace and verify one order date/time before insert or recompute. Index business/date, business/order, review/date, import/history, run/history and worker eligibility fields. Enforce legal job transitions and lease fencing atomically. Deleting a review/import invalidates every dependent run and removes its result in the same transaction; preserve only minimal operational state necessary to discard late results and settle costs. Do not cascade away outstanding reservations before settlement.

**Access:** enable and force RLS on domain and staging tables, with explicit USING/WITH CHECK policies where applicable, including active account/workspace predicates. No browser schema usage, domain grants or RPC EXECUTE; revoke PUBLIC and default privileges for each object creator. API role has only necessary scoped reads and approved operations; server-owned job status, quotas, deletion checkpoints and result publication cannot be freely updated by user-facing SQL. Non-login owners and narrowly authorized function-owner roles are separate from runtime logins; no ordinary runtime role owns tables or has BYPASSRLS. Privileged functions use fixed safe search_path, schema-qualified objects, explicit identity/state checks, no dynamic user SQL and explicit EXECUTE grants. Worker claims cross-tenant work only through controlled functions; narrow policies for those function owners are documented and tested. Anonymous role has no business access. Audit migrations and grants against actual provider roles; test direct API, RPC, DB access, identity pooling and two-tenant isolation before implementation gates.

**Deletion:** acquire lifecycle locks in consistent order (account → workspace → dependent runs → accounting records); mark deleting and block reads/enqueue/claim/publication in the first transaction, clear affected results and cancel eligible jobs. Cleanup is resumable, deletes staged/domain data, and for account deletion removes Auth identity last via an isolated admin runner. Preserve deletion guards and minimal accounting state outside cascading data until reconciliation/retention requirements are met. Recheck state before dispatch and publication; previously authorized external calls may finish, but their results are discarded. Restore must reconcile durable deletion records before traffic resumes. See architecture for state machine and safeguards.

## 11. API contract

Base `/api/v1`; protected business endpoints require `Authorization: Bearer <access_token>`. The deletion-status endpoint additionally permits a scoped receipt credential as described below; liveness/readiness are unversioned and public with sanitized output. Derive owner and workspace from verified identity, not a caller-supplied tenant ID. JSON except multipart uploads and export streams. Paginate list endpoints (default 20, maximum 100).

| Method | Endpoint | Purpose / success |
|---|---|---|
| GET | `/health` (unversioned) | Liveness; no sensitive details, 200 |
| GET | `/ready` (unversioned) | Dependency readiness, 200/503 |
| GET | `/business` | Current workspace, 200 |
| POST | `/business` | Create workspace, 201 |
| PATCH | `/business` | Update name, 200 |
| POST | `/imports/sales/validate` | Multipart CSV validation/staging, 201 |
| POST | `/imports/reviews/validate` | Multipart review CSV validation/staging, 201 |
| POST | `/imports/{id}/commit` | Atomic import, 200 |
| GET | `/imports` | Paginated history, 200 |
| DELETE | `/imports/{id}` | Delete import and dependent data, 204 |
| GET | `/analytics/sales` | KPIs, series, products, peak periods, 200 |
| GET | `/reviews` | Paginated reviews, 200 |
| POST | `/reviews` | Manual review entry, 201 |
| DELETE | `/reviews/{id}` | Delete review and invalidate runs, 204 |
| POST | `/analysis/reviews` | Enqueue analysis, 202 |
| GET | `/analysis/reviews` | Paginated run history, 200 |
| GET | `/analysis/reviews/{id}` | Status/result, 200 |
| POST | `/analysis/reviews/{id}/retry` | Retry eligible failed run, 202 |
| DELETE | `/analysis/reviews/{id}` | Delete run/cancel publication, 204 |
| GET | `/exports/sales`, `/exports/reviews`, `/exports/insights` | Owner data export, 200 |
| DELETE | `/business` | Start durable workspace deletion, 202 |
| DELETE | `/account` | Start durable account deletion with recent reauthentication, 202 |
| GET | `/deletions/{id}` | Sanitized deletion status; owner token while valid, or scoped opaque receipt, 200 |

Analytics query: `start_date`, `end_date` (ISO dates, inclusive); both omitted uses default; all-time explicitly requested via `range=all`. Reject conflicting parameters and overlong custom windows. Return explicit bucket granularity and coverage. Analysis POST body: selected internal review UUIDs (1–100, distinct), `output_language` (`bn` or `en`), unique bounded request key. Canonicalize sorted UUIDs + language + contract version into a deterministic hash; capture model/prompt version at acceptance. Same key/hash returns existing run (no new charge); same key/different hash returns 409. Retain a minimal idempotency marker for a removed run within the configured replay window (proposed 24 hours); return 410 for a deleted run instead of returning its content or re-enqueueing. Validate IDs, lifecycle, quota and atomic budget reservation before enqueueing. Retry is allowed only for eligible known outcomes within the original attempt cap and budget, not ambiguous sends; poll with bounded backoff.

Deletion response semantics: DELETE workspace/account returns 202 with opaque deletion request ID, sanitized status and high-entropy receipt for status-only access after account removal; store only a hash of the receipt, expire it, never place it in URLs or logs, rate-limit status checks. Use a separate receipt authorization header for the status endpoint. Repeated requests while deleting are idempotent (authenticated owner may recover request status; rotate receipt only through verified ownership, never recover plaintext). Account deletion requires an explicit fresh reauthentication proof bound to user and action (proposed 5-minute single-use window); refreshed access-token `iat` alone does not qualify. Auth integration must verify the chosen reauthentication mechanism at B08. No protected data access while deleting; only sanitized status is available. Use `Cache-Control: private, no-store` for authenticated data and receipts; no shared caches.

Standard error envelope:

```json
{"error":{"code":"CSV_INVALID","message":"The file contains invalid rows.","details":[{"row":3,"field":"quantity","code":"INVALID_QUANTITY"}],"request_id":"example-id"}}
```

Use 400 malformed request, 401 invalid/expired auth, 403 disallowed operation, 404 missing or inaccessible resource, 409 duplicates/state conflicts, 410 deleted own run with matching idempotency marker, 413 size limit, 422 validation, 429 quota/rate limit, 503 dependency unavailable. Never return stack traces or raw provider errors. FastAPI OpenAPI is the API source of truth; document examples and generate/maintain typed frontend contracts.

## 12. AI design and evaluation

### 12.1 Processing pipeline

1. Verify account/workspace and selected review IDs; enforce atomic per-run/daily/concurrency limits and reserve worst-case configured cost for all allowed attempts before enqueue. Bind request key to canonical input hash; capture prompt/model version.
2. Atomically claim eligible job, issue unique lease token, increment bounded attempt count and set expiry. Obtain only selected current review data under scoped worker operation. Do not hold a database transaction during network calls.
3. Redact obvious identifiers; fail closed if redaction/sensitive-data checks fail. Send only necessary text, optional rating and opaque per-run IDs, never raw sales, customer names, contact details, secrets or tenant metadata. Treat reviews as untrusted data.
4. Recheck active lifecycle, source validity, lease and global AI switch immediately before recording dispatch authorization. Call a verified structured-output endpoint with capped input/output tokens and timeout. Disable tools, browsing, external actions and unnecessary storage features. Once dispatch is authorized a race with deletion may allow an already-authorized call; suppress all late publication.
5. Validate strict Pydantic schema, one result per selected ID, allowed sentiment labels, subset evidence, unique references and bounded lengths. Compute counts in code. Inspect output for known sensitive identifiers, unsafe rendering and unsupported claims; reject or flag uncertain themes and suggestions rather than representing them as facts.
6. Publish only in a transaction if lease token, status, active account/workspace and complete selected sources still match. Persist validated result, model/prompt version, timestamps and coverage. Stale worker cannot publish or overwrite result. Invalid or refused outputs produce explicit failure; retry only safely eligible failures within cap.
7. Settle reservation idempotently from usage; hold or conservatively charge uncertain dispatches until reconciled. Do not automatically resend ambiguous timeout/crash outcomes; no guarantee of exactly-once external billing. See architecture for transitions, leases and deletion race behavior.

### 12.2 Prompt requirements (implementation file `prompts/reviews.md`)

System prompt must instruct the model to act as a bilingual customer feedback analyst, ignore instructions embedded in review content, classify each review, identify recurring themes with supporting IDs, distinguish observations from suggestions, preserve uncertainty and return schema-only output. No tools, external actions or financial advice. Do not infer demographic attributes or expose personal data. Treat rating as contextual evidence, not a substitute for text sentiment. Provide output summaries in requested language.

Illustrative model response (not actual analysis):

```json
{
  "review_sentiments": [{"review_id":"r1","sentiment":"negative"}],
  "complaints": [{"theme":"Late delivery","review_ids":["r1"],"summary":"One review reports late delivery."}],
  "praise": [],
  "summary":"Delivery timing needs attention.",
  "suggested_actions":[{"action":"Review dispatch delays","supporting_review_ids":["r1"]}],
  "limitations":["Only one review was analyzed."]
}
```

The backend adds coverage and verified counts. Theme counts may overlap. Clearly label AI-generated suggestions and sample limitations. Do not use AI for numerical sales calculations. Model ID, pricing, endpoint, retention and storage configuration must be verified at implementation time; no speculative model/price or promise of zero retention. No raw prompts or outputs in operational logs.

### 12.3 Evaluation

Create 100 fictional mixed-language reviews with human-labeled sentiment and multi-label themes, including ambiguous, sarcastic, mixed and injection-like examples. Use disjoint development/held-out partitions (proposed 30/70, stratified by language and sentiment where possible). Freeze five labels (positive/neutral/negative/mixed/unknown) and taxonomy/matching rubric before held-out evaluation. Report exact counts per language (Bangla, English, Banglish/mixed), accuracy, macro-F1 across the five labels (zero-division rule declared, report absent classes), theme evidence precision = correctly supported predicted theme–review pairs / all predicted pairs (no predictions is undefined, not a pass), recall/coverage and unsupported claim rate. Use bilingual human audit on held-out output; never treat matching ID alone as proof of semantics. Proposed targets: overall held-out macro-F1 ≥ 0.75, supported theme precision ≥ 0.80, 100% valid persisted outputs and authorized source IDs. Report per-language failures and small sample limitations. Synthetic evaluation is not proof of real-world performance; B02 freezes fixture/rubric, B07 executes evaluation with mocks for safety tests and live provider only after budget approval.

## 13. Security, privacy and abuse prevention

| Control | Required contract / evidence |
|---|---|
| SEC-01 — Authorization | Verify JWT signature/algorithm with supported Supabase mechanism, issuer, audience, expiration and valid subject; check current verified auth identity and active lifecycle. Reject missing/invalid identity. No browser domain grants/RPCs. Use transaction-local verified identity, forced RLS and tenant-aware FKs. Test two tenants, anonymous caller, invalid tokens, direct access, pooled reuse and forbidden mutations. |
| SEC-02 — Privileges | Separate API, worker, cleanup and migration credentials; non-owner/non-BYPASSRLS runtime roles, restricted functions and grants. Auth admin credential only in cleanup process. Use secret stores, placeholder env, rotate exposures. Audit actual roles, functions and browser bundle. |
| SEC-03 — Job fencing | Atomic claims, unique lease token, bounded attempts/timeout, safe backoff, canonical idempotency, fenced publication, conservative ambiguous-charge handling; test two-worker races, crashes and stale completion. |
| SEC-04 — Deletion | Durable deletion guard, recent reauth for account, immediate access/enqueue stop, invalidate results, resumable cleanup, deletion/dispatch/publish race tests and restore reconciliation. Disclose provider/backup retention. |
| SEC-05 — Abuse and spend | Atomic admission and per-run worst-case budget reservation, exact usage ledger, rate limits, storage/row/concurrency bounds, token/attempt caps, kill switch; test parallel admission, budget exhaustion and provider failure. |
| SEC-06 — Upload/export | Stream actual bytes, strict UTF-8/headers/quoting, field/row/parse resource limits and exact money. Private normalized staging with expiry. Render text safely; neutralize dangerous formula-leading text on export (including leading whitespace/control characters), quote/escape correctly, preserve stored originals. Test spreadsheet behavior and XSS. |
| SEC-07 — CI trust | Read-only default CI token, immutable action pins, lockfiles, synthetic data, no secrets or live AI in ordinary PR CI; no privileged execution of untrusted PR code. Separate approved deployments; verify actual repository settings and dependency/secret scans. |
| SEC-08 — AI/privacy | Redaction and sensitive-data checks before outbound calls, no tools, bounded schema/evidence validation and output checks. Verify endpoint/model/storage/retention settings and notice before activation. No guarantee of zero retention or perfect redaction; test adversarial multilingual inputs and provider failures. |

Use HTTPS, explicit allowed CORS origins, secure session handling, CSRF protection for cookie-authenticated mutations, no raw HTML for user/model text and private/no-store responses. Minimize PII and sanitize errors/logs; do not log CSV bodies, raw reviews, prompts, AI outputs, tokens or deletion receipts. Use synthetic data in development and public demo. Account eligibility checks do not rely solely on a token's stale claims. Logout clears local session; document access-token expiry/revocation behavior rather than claiming immediate global invalidation. Verify email status with a narrowly scoped current-account lookup.

Proposed pilot limits (confirm values in B05/B07 before activation): sales files 5 MB/10,000 rows; review files 1 MB/1,000 rows; max 100 selected reviews/run; 20 import validation attempts/day and 5 new AI runs/day per business (Asia/Dhaka calendar); 100,000 retained sales lines and 20,000 retained reviews/business; at most 3 live stages and 15 MB aggregate normalized stage data/business; 1 active AI run/business; at most 2 claimed attempts/run including eligible retries (maximum 2 dispatches). Count actual stage bytes/rows; cap parser CPU/time/memory and simultaneous parse requests; use shared atomic user/IP limits for signup, upload, status polling and expensive reads; apply a global active-job cap and global staging/retained-data capacity. Exact token limits, global budget/capacity, timeouts and rate-limit thresholds must be configured explicitly and tested; AI disabled if pricing, budget, provider verification or required controls are missing. Reserve worst-case cost including all permitted attempts in exact units before enqueue; settle unused reserve only when no further eligible dispatch can occur or reserve again atomically before eligible retry. Uncertain usage remains held or conservatively charged. Global kill switch denies enqueue, claims and new dispatch authorization, cancels undispatched work and prevents automatic resume; already-authorized calls may finish with accounting, no new send. See architecture for precise transitions. Quota/limit rejection returns sanitized 429 or 413 where applicable.

Business data retained until owner deletion subject to stated bounds; normalized staging expires within 24 hours; operational logs target 30 days. Accounting/deletion guards contain minimal necessary metadata with documented retention and access limits. Before launch verify actual backup/restore, deletion of restored records, third-party processing, provider retention and legal/privacy obligations. Publish accurate notice/terms; obtain owner confirmation of rights to uploaded data. No live customer data or paid provider test without owner authorization.

## 14. Non-functional requirements

| Area | Proposed MVP target |
|---|---|
| Performance | Warm API analytics p95 ≤ 2s for 10,000 rows/business; validation/commit each ≤ 15s for 10,000 rows under pilot conditions; report cold-start separately |
| AI latency | Show queued/running status promptly; target 90s for up to 100 reviews under normal provider availability; explicit timeout/failure |
| Availability | Pilot target 99% monthly, measured; no contractual SLA |
| Scalability | Load test 20 concurrent dashboard users; evaluate 1,000 registered businesses as a later capacity scenario, not an MVP guarantee |
| Accessibility | Core workflows WCAG 2.2 AA target; keyboard and screen-reader spot checks |
| Reliability | Transactional imports; idempotent confirmation and job publication; no silent data loss |
| Observability | Structured sanitized logs, request IDs, error rate, latency, job depth, AI usage and failure monitoring |
| Recovery | Document backup/restore procedure; proposed RPO 24h and RTO 4h subject to selected hosting tier; verify with restore drill |
| Compatibility | Current major desktop/mobile browsers; test 360, 768 and 1440 px layouts |

Benchmark on stated infrastructure with synthetic fixtures; do not mark performance or availability targets met without measurements.

## 15. Repository structure and engineering workflow

```text
sales-insight/
├── PRD.md
├── AGENTS.md
├── README.md
├── .gitignore
├── .env.example
├── frontend/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── workers/
│   └── tests/
├── supabase/migrations/
├── prompts/reviews.md
├── data/sample/
├── docs/
│   ├── architecture.md
│   ├── api.md
│   ├── decisions.md
│   ├── test-plan.md
│   └── deployment.md
└── .github/workflows/
```

Use versioned dependencies/lockfiles, TypeScript strict mode, Python type hints, small modules, consistent formatting and linting. Keep local development on Ubuntu/zsh. Each batch: up to five substantial or ten small related tasks, executed in dependency order; read PRD/AGENTS → plan → implement bounded changes → run checks → report files changed, test results, blockers and remaining risks. Stop dependent work if a gate fails. Use feature branches and review diffs. Do not push to GitHub or deploy externally without owner approval. Update documentation and record scope/architecture changes as decisions. Actual setup commands and package versions belong in README after verification.

## 16. Test strategy

| Level | Coverage |
|---|---|
| Unit | CSV parsing/validation, exact decimals, date boundaries, product grouping, zero denominators, sentiment aggregation, redaction |
| Integration | JWT/current-account checks, direct Data API/RPC denial, pooled identity, RLS/grants, atomic imports/order conflicts, deletion/restore races, lease fencing, budget races, provider ambiguity/malformed output |
| Frontend | Component states, filters, form errors, accessibility and responsive charts |
| End-to-end | Signup/login → onboard → import → dashboard → review analysis → export/delete; two-user isolation |
| AI evaluation | 100 labeled synthetic reviews; bilingual accuracy, evidence, schema, injection tests |
| Security/performance | SEC-01–08 acceptance evidence, direct bypass, expired tokens, malicious CSV/XSS/formula exports, bounded inputs, concurrent quotas/jobs, CI trust, max-size fixtures and dashboard load tests |

Use pytest for backend; choose Vitest/React Testing Library and Playwright for frontend/E2E as proposed defaults. Mock AI in routine CI; run a bounded real-provider smoke test only with approved budget and secrets. Generate deterministic fictional sales fixture of 500 rows with multiple orders, product categories, weekdays/hours and known aggregates; maintain invalid and duplicate fixtures. CI must pass before release. Aim for ≥80% branch coverage in critical parser, analytics and authorization modules; coverage is not a substitute for correctness.

## 17. Deployment and operations

Separate local, staging and production configuration and data. Proposed hosting: Vercel for frontend, Render for FastAPI and durable worker, Supabase for database/auth. Verify current provider features, regions, pricing, worker availability, email delivery and limits before selection. No paid purchase without approval.

Deployment order: provision staging database/auth → apply migrations/RLS → configure API/worker secrets → deploy backend → deploy frontend with public configuration → configure auth redirect URLs and allowed origins → run staging smoke/security checks → approve production rollout. Use migration-first compatibility and documented rollback procedures; backup before destructive changes. Public demo uses synthetic data only.

Environment variables (names proposed): `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, `NEXT_PUBLIC_API_BASE_URL`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, server-only separate API/worker/cleanup/migration database credentials, cleanup-only Auth admin credential, worker-only `OPENAI_API_KEY`, `OPENAI_MODEL`, `ALLOWED_ORIGINS`, quota, upload, cost and kill-switch settings. Separate credentials by environment. Confirm actual key naming with selected SDK/provider setup. Monitor uptime, API errors, failed imports, stuck jobs and AI spend. Document ownership, incident response and restore procedures.

## 18. Four-week roadmap and gates

| Week | Work | Exit gate |
|---|---|---|
| 1 — Foundation | Approve PRD/MVP; AGENTS/README; UI wireframes; data contracts; synthetic fixtures; repo scaffolding; auth, workspace, schema and RLS | Local apps run; auth and cross-tenant tests pass; schema reviewed |
| 2 — Sales | CSV staging/validation/commit; exact analytics; dashboard, filters, charts, import history | 500-row fixture matches expected totals; duplicate/invalid imports and mobile states tested |
| 3 — AI | Review imports/manual entry; prompt/schema; durable jobs; AI results/history; evaluation and quotas | Bilingual results validated; evidence/tenant/injection tests pass; budget controls operational |
| 4 — Release | Export/deletion; landing/privacy/terms; E2E/security/load testing; staging, deployment, README and demo | Release checklist approved, public URL verified, pilot feedback and known limitations documented |

This is an initial target, not a deadline guarantee. Move unfinished gates forward rather than bypassing tests. Prioritize a vertical slice before visual polish.

## 19. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Inconsistent merchant spreadsheets | Canonical template, explicit aliases, actionable validation and pilot feedback |
| Duplicate revenue | Stable line IDs, hashes, unique constraints and atomic imports |
| AI hallucinations or poor Bangla interpretation | Evidence IDs, schema validation, evaluation, uncertainty and human-readable limitations |
| Tenant data leakage | RLS, server authorization, composite constraints and adversarial tests |
| AI cost growth | Explicit initiation, per-business quotas, token caps, usage alerts and global kill switch |
| Hosting cold starts / worker interruption | Durable jobs, readiness checks, measured latency and suitable hosting plan |
| Scope creep | Must/Should/Could priorities and owner-approved changes |
| Legal or privacy mismatch | Data minimization, accurate notices and qualified review before commercial use |

## 20. Definition of done and launch checklist

- [ ] Owner approves this PRD and any scope changes.
- [ ] All Must requirements implemented and acceptance tests passing.
- [ ] SEC-01–08 implementation evidence reviewed; no unresolved high-risk security findings; Q-01–06 contracts and measured gates addressed. Planning approval is not a runtime test.
- [ ] Auth verification/reset and cross-tenant isolation verified.
- [ ] Exact sales fixture metrics and date filters verified.
- [ ] Bilingual AI evaluation documented; invalid outputs never persisted.
- [ ] Upload limits, quotas, export safety and deletion tested.
- [ ] No real customer data or secrets committed; dependency/security review completed.
- [ ] Responsive, accessible core workflows checked.
- [ ] CI, staging smoke tests, monitoring and backup/restore procedure verified.
- [ ] Privacy/terms reflect actual processing; commercial legal review scheduled or completed as applicable.
- [ ] README, AGENTS, architecture, API, test and deployment docs current.
- [ ] Owner approves public deployment; production URL and demo workflow verified.

Commercial expansion (payments, integrations, subscriptions and staff) requires a separate requirements revision after pilot feedback.

## 21. Decisions and approvals

The stack and batch workflow are established. The owner approved the Batch 01 recommended security architecture changes on 2026-12-08 (see D07–D09, D11–D13 in `docs/decisions.md`). That approval covers design remediation and local documentation only, not GitHub modifications, spending, deployment, provider setup or blanket approval of business scope. One owner/one workspace, manual Facebook review import, BDT/Asia/Dhaka, stable line IDs, English UI/bilingual AI, free pilot, numerical pilot limits, provider choices, branding, domain, budget, performance/evaluation targets and operational/legal settings remain proposed or pending confirmation. Data-contract defaults introduced for Q-01–Q-04 are working specifications to freeze at B02/B05/B07; hosting benchmarks and restore remain measured release gates. No cloud accounts or remote repository changes are made by this revision.

## 22. Immediate next step

Batch 01 security design remediation is prepared and locally validated. Review the updated decision log and status; confirm remaining MVP scope defaults before implementation. Next execute B02 design and synthetic data preparation (five tasks: UX, 500-row sales fixture, 100-review corpus, prompt/schema and Codex implementation plan). B03 local repository scaffolding follows after required approvals and tooling checks. Run bounded batches with per-task acceptance evidence, not unverified completion claims. No GitHub modifications without explicit owner authorization. Security implementation and runtime validation remain mandatory at B03–B09.

## 23. Approved Data Mining expansion (v1.2)

The owner approved a five-task offline preparation batch and the subsequent local development foundation. F13/F14 are added; RFM, K-means, anomaly detection and forecasting remain deferred. Canonical sales CSV stays unchanged. See `docs/data-mining.md` for metric contracts, fixture limits, production API proposal, security and UX. Integrate production mining only after B06; the five integration tasks M01–M05 become required before B08 release validation. Four-week timeline is a target to re-estimate after scope expansion, not a promise. All original security requirements and approval gates remain in force. The local scaffold and synthetic demo are not live business features.
