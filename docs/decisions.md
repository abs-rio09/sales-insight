# Decision log v1.1

Updated: 2026-12-08. Owner explicitly approved the recommended Batch 01 security architecture changes and requested local document remediation, with no remote GitHub changes. This is not blanket approval of scope, costs, hosting or implementation/release.

| ID | Decision | Status / next verification |
|---|---|---|
| D01 | Agreed stack: Next.js, TypeScript, Tailwind, shadcn/ui, Recharts, FastAPI, Pandas, Supabase, OpenAI | Established in project instructions |
| D02 | Batch-based workflow, five substantial or up to ten small tasks | Owner requested; PRD synchronized (Q-06) |
| D03 | No GitHub push without owner approval; no remote modifications in this revision | Established and reaffirmed |
| D04 | One workspace/owner, BDT, Asia/Dhaka, English UI/bilingual AI, manual review import, free pilot | Proposed MVP defaults; overall scope approval pending |
| D05 | Private repo initially; branch/PR workflow | Proposed repo settings; access and remote action approval pending |
| D06 | Vercel/Render/Supabase, durable PostgreSQL worker | Proposed hosting; budget, region, role/pool support, worker and backup verification pending |
| D07 | API-only domain access, non-exposed schemas, explicit grants, forced RLS, transaction-local verified identity, dedicated non-owner/non-BYPASSRLS runtime roles and isolated Auth admin | Security design approved (SEC-01/02); exact role SQL and B04 tests pending |
| D08 | Fenced job state machine, canonical idempotency, bounded retries, atomic worst-case reservation and durable deletion lifecycle | Security design approved (SEC-03/04/05); exact functions, limits, reauth and B07/B08 race tests pending |
| D09 | CI read-only default, pinned action SHAs, separate release workflow and owner remote approvals | Security design approved (SEC-07); actual workflow/settings verification pending B03/B09 |
| D10 | Canonical aliases, numeric bounds, normalization, order-level invariant, evaluation split/scoring and bounded all-time chart | Working defaults specified for Q-01–Q-04; confirm in B02/B05/B07; benchmarks/restore Q-05 pending actual provider and tests |
| D11 | Strict bounded CSV parsing, safe output and private normalized PostgreSQL staging instead of raw object storage | Security design approved in principle (SEC-06); concrete storage choice is engineering default introduced in this revision, avoids broad storage credentials; validate DB capacity and cleanup in B04/B05, revisit if unsuitable |
| D12 | Minimized/redacted AI inputs, no tools, validated outputs, block calls until verified provider controls, budget and notice | Security design approved (SEC-08); real endpoint/model, terms, retention, pricing and tests pending B07/B09 |
| D13 | Account/workspace lifecycle guard, status-only receipt, isolated cleanup, conservative accounting and backup deletion reconciliation | Security design approved in principle (SEC-04/05); receipt and separate durable reconciliation mechanism are proposed implementation details; verify reauth, receipt expiry, metadata retention and restore before release |

## Working engineering defaults introduced by this revision

- Private normalized staging in PostgreSQL, no persisted raw file or object storage credential. Trade-off: uses DB capacity, needs bounded staging and sweepers; B04/B05 verify.
- One canonical orders row per workspace/order, preserve source reported date/time; recompute on import deletion. Proposed SKU/name namespaces, NFC/casefold, exact half-up rounding and explicit header aliases. No implicit merging SKU and no-SKU records.
- Proposed caps: 100k sales lines and 20k reviews/business; three active stages/15 MB normalized stage bytes/business; one active AI run/business, two claims/dispatch attempts maximum per run; 366-day daily range with labeled monthly all-time buckets beyond that; recent reauth 5 minutes and deletion receipt expiry 7 days after completion. All exact operational values and global capacity/budget need confirmation/test before enabling.
- Separate 30/70 synthetic development/held-out review split, explicit bilingual evaluation denominators; no live AI without budget approval. These numerical defaults are not separately owner-approved requirements.
- Exact database role/function signatures, provider settings and operational policies must be recorded with evidence at relevant backlog gates. Scope, domain, branding, hosting, pricing, legal notice and production approvals remain pending. No GitHub or cloud actions performed in this revision.

## Batch 02 working defaults (design proposal; approval pending)

- D14: Light analytics design with evergreen sidebar, proposed wordmark, English navigation and responsive 360/768/1440 widths. Prototype is static offline design reference; production must implement Next.js/shadcn/Recharts and auth/API contracts.
- D15: Fictional apparel shop, fixed fixture as-of 2026-11-30, 500 lines/400 orders. Use exact Decimal expected metrics and canonical headers from PRD. No change to real default date behavior. B05 freezes parser details.
- D16: Seven named review themes plus other, 30/70 stratified synthetic split and five sentiment labels; authored labels provisional, independent bilingual audit and new external holdout required before real-world claims. Prompt/schema draft verified locally, provider compatibility and actual performance not tested.
- Owner authorized design/data preparation, not remote write, paid services, production deployment or final MVP scope. No application or provider changes.


## Data Mining and B03 decisions
- D17 (owner-approved scope): F13 Apriori/FP-Growth market basket and F14 ABC analysis; defer RFM/K-means/forecasting/anomalies. No customer_id added. Separate synthetic fixture and integration milestone after B06.
- D18 (engineering default): 600 fictional orders, max itemset 3, thresholds 5%/30 orders, 40% confidence, lift 1.2, rational count comparisons. Pure Python offline implementation; production mlxtend verification and resource limits pending. ABC cutoff-crossing item remains in preceding class. Confirm limits before enabling real data.
- D19 (engineering default): local CPython 3.13 and Node 22 foundation; exact candidate package pins, official action commit pins, health-only backend and fail-closed readiness. User's machine and dependency fresh install remain unverified. No real provider credentials or domain endpoint.
- D20 (owner boundary): local Git initialization authorized for this batch; no remote creation, push, issue creation, merges or deployment. No commit created. No matched accessible remote found on read-only search. Frontend registry DNS blocked, lockfile/build and integrated app gates remain pending.


## Backend remediation decisions (2026-12-08)

- Use pure ASGI metadata and error boundaries; CORS framework preflights retain protocol text but share security/correlation headers. Allow only controlled status-specific protocol headers. Structured correlation events exclude raw request/exception data.
- Retire affected old dependency snapshots; require reviewed hash locks before CI installation. FastAPI 0.165.2 / Starlette 1.10.0 are candidate pins, not an installed or audited release. Patched-runtime tests and full scanning remain open.
- Preserve the health-only local topology; defer auth CORS topology, streaming failure policies, provider access and all remote actions.

## Sales workflow defaults (2026-12-25, for owner review)

- Tokenize CSV with Python's strict reader, then use Pandas for the cross-row checks. This follows the architecture's tokenizer-before-Pandas order.
- Keep the merged `/v1` prefix instead of the PRD's `/api/v1`.
- Forecast history counts a day without sales as zero only inside a committed import's date range.
- Keep sign-in in memory only, so a page reload signs the owner out. Persisting sessions in browser storage needs an owner decision.
- Dashboard language defaults to Bangla; only that preference is stored in the browser.

## Migrations under Supabase's non-superuser role (2026-12-25)

The first run on local Supabase showed that the merged SI-04 migration could not apply there, so SI-04
and SI-05 were edited in place. A later migration cannot repair one that fails. The migration role joins
the owner roles it creates, adds the `auth.users` foreign key itself, and owns the single
`provider_account_ok(uuid)` lookup, because Supabase gives `auth.users` RLS without policies. Runtime
roles gain nothing: `si_owner` and `si_onboard` lost their direct grants on `auth`. Tests now apply
migrations as a non-superuser. A database that already has the old versions must be recreated.
