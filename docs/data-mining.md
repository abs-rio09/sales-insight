# Data Mining module — approved preparation and production contract

Owner approved scope expansion and a local offline preparation batch on 2026-12-08. The product becomes AI and Data Mining powered business intelligence. Existing SEC-01–08 controls and release gates remain mandatory. This is a bounded engineering proof of concept (PoC), not a production mining service.

## Scope and acceptance

| Capability | Scope | Acceptance |
|---|---|---|
| F13 Market basket analysis | MVP expansion | Apriori and FP-Growth count the same frequent sets on golden and independent fixtures; UI shows directed rules, thresholds, date range, eligible order count and evidence counts; authenticated owner only |
| F14 ABC product revenue classification | MVP expansion; reference preview | Exact Decimal revenue, deterministic ordering and threshold crossover policy; zero-total empty state; golden and independent tests at integration |
| RFM, K-means, anomalies and forecasting | Deferred | No customer ID in current canonical CSV; future privacy/scope approval and independent evaluation required |

## Metric and dataset contracts

One eligible committed order is one transaction. Include single-item orders in the denominator. Filter by the canonical order date using a consistent tenant-scoped snapshot. Deduplicate product keys within each order regardless of line quantity. Use existing SKU/name namespace and normalization from PRD section 8; fixture uses explicit SKU only. Orders without any valid item are rejected at validation, not silently omitted. Do not combine tenants, deleted imports, staged rows or different date snapshots. No customer identifier added.

For disjoint nonempty A and B, support = count(A union B)/N; confidence = count(A union B)/count(A); lift = confidence/(count(B)/N). Compute thresholds against exact counts/rational numbers; round only for display. A lift over one means positive association under the independence baseline, not proof of causation. Default preparation thresholds: 5% support AND at least 30 orders, 40% confidence, 1.2 lift, itemset size at most 3. For the 600-order fixture the absolute threshold is 30. Keep all supported itemset counts before filtering rules. Rules are directed; A→B and B→A may have different confidence. Sort by descending lift, then descending evidence count, then canonical keys. Empty, insufficient and failed computations have distinct states. Do not invent rules when no threshold is met.

`data/market_baskets.csv` is a separate synthetic test business and must not be appended to the original 500-line fixture for golden analytics. Seed 20261208. Three deliberately planted bundles plus random background purchases; not observational data. `data/market_basket_expected.json` records counts, rules and ABC reference rows. The existing sales and reviews fixtures remain unchanged. ABC is a revenue, not profit or inventory, classification. Sort descending by exact revenue and then key. Class A includes the item that crosses 80% cumulative revenue; B includes the item that crosses 95%; C covers remaining. If total revenue is zero, no classes; zero-revenue items must not be labeled high-value. Final policy and edge cases tested in production integration.

## Architecture and resource control

Validated committed data → tenant-authorized, repeatable snapshot and canonical order baskets → bounded CPU job → deterministic itemset/rule results → authenticated dashboard. Never use AI to calculate counts or metrics. Optional bilingual interpretation later consumes only verified aggregate results under the existing AI cost/redaction policy. Do not send raw baskets or customer identifiers to OpenAI.

Prototype limit: 5,000 orders, 40 distinct products, 20 distinct products per basket, at most 3-item patterns. The standalone fixture loader is only for local synthetic files; it is not a hardened upload parser. Production must validate and cap rows, products, basket size, date window, candidate count, CPU, memory, execution time, output size, requests and concurrency before enabling; fail closed, never silently truncate input. Use queued/cancellable jobs or a bounded worker; no synchronous expensive mining on a request event loop. Key caches/results by business ID, source revision, date range, algorithm version and exact thresholds. Recheck active owner/workspace and source revision before publication/read; import or account deletion invalidates results, cancels queued runs and suppresses stale results. Reuse approved least-privilege roles, tenant FKs, forced RLS, fencing and deletion/restore guards. No new public DB/RPC grants or unbounded aggregate export. No new live AI calls.

## Proposed production API (not implemented)

Versioned `/api/v1` route prefix follows PRD. Owner identity is derived from verified session; no arbitrary tenant argument. Finalize request/response schemas and route naming with API contract before integration.

- POST `/api/v1/mining/runs`: date range, algorithm enum (apriori/fp_growth), min support in basis points, min confidence in basis points, min lift in integer hundredths, max itemset size. Validate bounded ranges, snapshot and atomic quota; idempotency key; return 202 run ID.
- GET `/api/v1/mining/runs/{id}`: queued/running/succeeded/failed/cancelled, source revision, sanitized error, timestamps; no inaccessible-run disclosure.
- GET `/api/v1/mining/runs/{id}/rules`: paginated, deterministic order; eligible orders, counts, support/confidence/lift, algorithm/threshold metadata; no raw order IDs. Use same PRD error envelope, no-store and 401/404/409/422/429/503 as applicable.
- GET `/api/v1/mining/abc`: consistent bounded date snapshot, exact decimal revenue strings and cumulative shares. Zero-total empty state.

Production storage and job contracts are deferred until authenticated database/CSV foundations pass B04/B05/B06. Add schema migration and role tests then. No new tables or routes were provisioned during preparation.

## UX design

`prototype/mining.html` is a standalone responsive offline preview; `frontend/app/demo/mining/page.tsx` is its Next.js scaffold counterpart. Add **Data Mining** to the signed-in dashboard navigation after integration. Market basket tab: source/date/threshold metadata, orders/multi-item orders/rule count, directed rules table with count/support/confidence/lift and plain-language explanations. ABC tab: ranked products and cumulative revenue share. Include keyboard-accessible tables, focus states, responsive horizontal table scrolling, contrast, no-data, insufficient sample, busy, cancelled and error states. Demo must be labeled synthetic. `/dashboard/mining` remains a placeholder until auth/data integration. Production charts use Recharts with text alternatives. Do not label associations as recommendations guaranteed to increase sales.

## Implementation choice

Pure Python Apriori candidate pruning and FP-tree/conditional-pattern implementation were used to enable offline verification without adding unavailable dependencies. The exhaustive containment oracle independently checks counts. Compare against pinned audited mlxtend Apriori/FP-Growth in production; benchmark repeated runs and realistic scale before choosing default algorithm. Single-run local timings are not a performance claim. Existing libraries and security contracts unchanged. No K-means or RFM in this release scope.
