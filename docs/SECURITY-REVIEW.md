# Sales Insight — Batch 01 quality and security review

Date: 2026-12-08 | Scope: PRD v1.0 and all six accompanying Markdown documents | Review type: static planning review

## Executive assessment

Good MVP baseline, appropriate stack, and sensible emphasis on exact sales arithmetic, synthetic fixtures, tenant isolation, staged imports, bounded AI and deployment gates. Proceed with reversible design and synthetic-data preparation. Do not approve security-sensitive implementation contracts or production release until the relevant findings are resolved and tested. No application code, SQL migrations, infrastructure or CI workflows exist in the reviewed materials; this is not a penetration test, code audit or production security certification.

Evidence: all seven Markdown entries in the original ZIP passed CRC validation and matched their extracted files byte for byte. Reviewed the full PRD and six other documents. The worked CSV example is correct: 2 × 550 − 50 + 250 = BDT 1,300; 1 order, 3 units, AOV 1,300. No obvious plaintext credentials or real customer records were observed in these documents; a repository-wide secret scan is still required when source exists.

Severity denotes potential impact if implemented without the stated controls, not a demonstrated exploit. High risks are release blockers and must have a resolved specification before the relevant implementation batch. Medium items are contract/quality improvements. Acceptance tests below are proposed, not executed.

## Review of each original document

| File | Assessment | Evidence / gap | Next action |
|---|---|---|---|
| PRD.md | Good draft | Clear F01–F12 scope and formulas; sections 9–13 need concrete authorization, job, deletion and abuse contracts | Approve security decisions and update PRD before related implementation |
| AGENTS.md | Good draft | Protects secrets, exact arithmetic, owner approval; lacks explicit server-owned mutation and CI trust-boundary checks | Add approved security gates; do not weaken tests |
| docs/architecture.md | Needs detail | Correct high-level layers, but diagram does not specify database roles, worker fencing or cleanup | Produce role matrix, job state machine, data lifecycle |
| docs/github-workflow.md | Previously brief draft | Branch and PR basics present; CI event trust, permissions, approval, rollback and actual setup absent | Expanded in this revision; remote setup pending |
| docs/backlog.md | Previously batch-level only | No stable individual work items, dependency or acceptance details | Expanded to 45 work items in this revision |
| docs/decisions.md | Good draft | Scope and hosting decisions tracked; security choices not tracked | Add proposed decisions and preserve pending state |
| docs/STATUS.md | Good draft | Honest evidence and pending approvals; no security findings register | Updated to link this review and distinguish preparation from approval and verification |

## High-priority risk register

| ID | Evidence in original documents | Required mitigation / recommended contract | Acceptance evidence | Gate |
|---|---|---|---|---|
| SEC-01 Direct writes bypass service rules | PRD §9 says FastAPI is boundary; §10 says owners may mutate own rows; architecture mentions RLS but not grants. Row ownership alone does not enforce imports, quotas or run states. | Choose a database access architecture explicitly. Recommended: application tables and staging in non-exposed schemas, no browser Data API grants for domain tables or sensitive RPCs; FastAPI uses narrowly scoped non-owner, non-BYPASSRLS roles with transaction-local verified identity and tested RLS. If user-JWT Data API is retained, expose only operations that enforce the same constraints atomically, not unrestricted table writes. Revoke default function execution privileges and audit security-definer functions/search_path. | Two users and anonymous caller cannot read/write another business; direct Data API or RPC cannot insert sales, alter job results, bypass quotas or access staged objects. Pooled connections do not leak identity between requests. | B04 |
| SEC-02 Privileged credentials | PRD §9, §10, §13 mention isolated privileged operations but not concrete roles or key handling. | Separate API, job worker, migration and account-deletion admin privileges. Never use an owner, postgres or service-role credential for ordinary user-scoped queries. Worker operates via narrow claim/read/publish functions or equivalent least-privilege grants; explicitly authorize every elevated operation. Auth admin key only in isolated deletion path. Separate environments and rotate exposed secrets. | Role grant audit; browser bundle and logs contain no private key; worker cannot mutate ownership or unrelated rows; API authorization negative tests. | B04, B07 |
| SEC-03 Job race and retry billing | PRD §9 and §10 use lease_until and attempts, but no claim token/fencing or recovery transition semantics. | Atomically claim eligible job, issue unique lease token/generation; renew lease or cap request timeout; publish only if token matches, run still eligible and source rows remain valid. Bind idempotency key to canonical input hash; reject reuse with different input. Bound retries with backoff/jitter; do not blindly retry ambiguous billed provider timeouts. Document at-least-once execution and possible duplicate external charges. | Two workers race; expired worker cannot publish; crash recovery, duplicate request and ambiguous timeout tests; usage ledger reconciles. | B07 |
| SEC-04 Deletion and privacy race | PRD §7, §10, §11 require deletion/invalidation but lack durable lifecycle and provider/backup caveats in API contract. | Mark workspace deleting, immediately block access/enqueue, cancel eligible jobs and invalidate results, then perform resumable cleanup of private objects and auth identity with durable status. Recheck deletion under transaction at claim and publish. Track pending cleanup; retry failed steps; document backup expiry and provider retention. Recent authentication for destructive account requests. | Concurrent review/workspace deletion vs worker completion cannot republish results; partial cleanup retries safely; old tokens cannot regain access; cross-tenant deletion denied. | B07, B08 |
| SEC-05 AI cost and resource abuse | PRD §13 quotas are proposed but no atomic reservation, storage or global request cap contract. | Reserve per-run worst-case budget and quota transactionally before job publication; cap retries, concurrent active jobs, input/output tokens, request rates and lifetime storage/total rows per business. Release unused reservation with recorded usage; global kill switch blocks new work and define treatment of queued/running work. Rate limit signups/uploads and expensive query windows. | Concurrent requests cannot oversubscribe quotas; 429 behavior, reset timezone, provider outage, kill switch and exhausted budget tested without live paid calls. | B05, B07 |
| SEC-06 Untrusted CSV and review rendering | PRD §7–8, §13 correctly identifies risks but lacks precise parser and export contracts. | Stream bounded uploads; reject malformed/duplicate headers (including aliases), NULs, invalid encoding, excessive field lengths and rows; bound parsing memory/time and concurrency. Parse money exactly and validate numeric bounds before multiplication. Render all content as text, never raw HTML. Neutralize formula-triggering text cells (including leading whitespace/control characters); quote/escape CSV correctly, preserve original stored data. | Invalid/oversized/duplicate-header fixture tests; hostile text rendered inert; export formulas inert in supported spreadsheet apps; no raw contents in logs or errors. | B05, B08 |
| SEC-07 CI and repository trust | Original docs/github-workflow.md lacks event permissions and secret separation. | CI on pull_request/push to approved branches, read-only token by default, immutable action SHA pins, lockfiles, synthetic data, no paid API keys or production access. No privileged execution of untrusted PR code via pull_request_target. Use separate owner-approved protected deployment workflows and dependency/secret scans. | Inspect actual workflows and repository settings; PR with untrusted changes receives no secrets/write access; required checks pass; no deployment without owner approval. | B03, B09 |
| SEC-08 Untrusted AI input and external processing | PRD §7, §12–13 has redaction, schema and evidence validation but lacks failure policy for sensitive content and provider feature configuration. | Treat review content as data; no tools, actions or secret-bearing context. Reject or redact sensitive data before outbound calls; disclose residual risk, minimize payload and inspect outputs before display/storage. Verify selected endpoint, model, store setting, retention eligibility and third-party processing terms before live use; do not promise zero retention. Validate schema/evidence and semantic claims, count in code; enforce output lengths and safe rendering. | Adversarial multilingual examples; unsupported IDs/claims rejected or flagged; no known fixture PII sent or rendered; provider failure yields clear error; actual retention notice reviewed. | B02, B07, B09 |

## Medium-priority correctness and delivery findings

| ID | Evidence | Recommended resolution and test | Gate |
|---|---|---|---|
| Q-01 | PRD §8.1 order dates/times must agree, but §10 has no order-level invariant across concurrent imports. | Enforce consistent metadata per business/order (transactionally locked lookup or separate orders table). Specify how missing time can be filled and conflicts rejected; test overlapping imports. | B04/B05 |
| Q-02 | PRD §8.1/8.3 permits optional SKU and ambiguous tie/rounding rules. | Define canonical normalization, namespace SKU vs name, deterministic ties, decimal half-up or agreed rounding, max ID/SKU length, quantity and aggregate bounds. Test mixed SKU presence, Unicode, leading zero IDs, all-zero revenue and previous period. | B02/B05/B06 |
| Q-03 | PRD §4/§8/§11 says stable IDs required, aliases documented, review text duplicate flag, and selected review IDs; no exact API bodies or alias map. | Specify supported aliases and duplicate conflict behavior, request/response models and state transitions before implementation. Ensure generated review IDs and source IDs are distinct. Golden fixture generation deterministic and dates fixed; include invalid fixtures. | B02/B05 |
| Q-04 | PRD §2/§12 defines accuracy and theme precision targets but not exact scoring or evaluation partitions. | Define five sentiment labels, multi-label theme taxonomy/matching, per-language counts, macro-F1 and evidence precision denominators; use held-out labels not in prompt examples, manual bilingual audit of a sample, track unsupported claims separately. Synthetic-only success does not prove real-world performance. | B02/B07 |
| Q-05 | PRD §14/§17 describes performance, recovery and hosting targets but tier/budget unknown. | Test representative max-size data, storage cleanup, 20 concurrent sessions, p95 latency, monitoring and restore in chosen tier. Validate worker durability, region, backup/RPO/RTO, pricing and legal notice before public release. Define production rollback and incident contacts. | B08/B09 |
| Q-06 | PRD §22 says one bounded task at a time while AGENTS and backlog specify batch execution; AGENTS and detailed contracts already exist in draft. | Treat a batch as up to five substantial or ten small tasks, sequentially executed with gates; do not mark unchecked work complete. Update PRD next-step section after approval. | B03 |

## Security test matrix (planned, not executed)

- Identity: invalid signature, wrong issuer/audience, expired token, unverified email, revoked/deleting account, session refresh/logout behavior.
- Authorization: two tenants plus anonymous access across all API objects, direct Data API, functions, views, storage and export; cross-tenant composite foreign keys; pooled identity isolation.
- Import: UTF-8 BOM, bad encoding, quoted newlines, duplicate/aliased headers, row and byte limits, precise decimals, order metadata conflicts, duplicate concurrent confirmation, expiry cleanup.
- AI: schema/evidence mismatch, multilingual injection, quota races, malformed/refused/truncated result, stale lease, deletion during inference, timeout ambiguity, provider disabled, PII checks.
- Web/CI: stored XSS, cookie CSRF where applicable, origin policy, private/no-store responses, dependency/secret scans, PR trust boundary, responsive keyboard and screen-reader flows.
- Operations: staging smoke test, actual configured backup restore, kill switch, rollback, monitoring and deletion/retention verification.

## External references consulted

- Supabase, Securing your API: https://supabase.com/docs/guides/api/securing-your-api
- Supabase, API keys: https://supabase.com/docs/guides/getting-started/api-keys
- Supabase, Row Level Security: https://supabase.com/docs/guides/database/postgres/row-level-security
- GitHub, Securely using pull_request_target: https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target
- OpenAI, Data controls: https://developers.openai.com/api/docs/guides/your-data

These references support the security controls, not any claim that the project has implemented them. OpenAI API data is not used for training by default unless opted in; default abuse-monitoring retention can be up to 30 days with exceptions. Confirm endpoint-specific settings and current policy for the selected deployment.

## Disposition and next steps

1. B01-04 workflow/roadmap planning deliverables are now prepared; repository creation/configuration is not performed and remains subject to owner approval/access.
2. Approve the PRD scope and the proposed security/data decisions; update affected PRD, architecture and AGENTS contracts before the respective implementation gates. Original PRD, AGENTS and architecture documents are preserved unchanged in this review package.
3. B02 may proceed with reversible UI wireframes, synthetic fixtures, AI contract drafts and local implementation planning; no live data, paid AI requests, or remote modifications.
4. Before B03/B04 implementation, require approved relevant contracts and verify repo access and local tooling. Before release, require actual test evidence, no unresolved high-risk findings, verified provider configuration and owner approval.

## 2026-12-08 — Approved design remediation (v1.1)

Historical findings above describe the original v1.0 package. The owner subsequently approved the recommended security architecture changes and authorized local document updates only. The current normative design is PRD v1.1 and architecture v1.1; this appendix supersedes the earlier disposition that security design approval and document updates were pending. It does not mark runtime risks as closed.

| ID | Planning disposition / location | Remaining implementation evidence |
|---|---|---|
| SEC-01 | Addressed in PRD §§9–10/13 and architecture §2: non-exposed schemas, explicit grants, forced RLS, verified transaction identity | B04 direct API/RPC, pooling and two-tenant tests |
| SEC-02 | Addressed in role matrix and AGENTS: separate credentials and scoped operations; isolated Auth admin | B04/B07 actual role audit and worker permission tests |
| SEC-03 | Addressed in PRD §§10–12 and architecture §4: fenced leases, canonical key/hash, bounded attempts, uncertain cost policy | B07 races/crashes/timeout and settlement tests |
| SEC-04 | Addressed in PRD §§7/10–11 and architecture §5: durable lifecycle, receipt, reauth, cleanup and restore reconciliation | B07/B08/B09 deletion races, auth integration, restore and retention evidence |
| SEC-05 | Addressed in PRD §13 and architecture §§3–4: atomic capacity/quotas/budget, switch and failure policy | B05/B07 actual limits, concurrency, budget and switch tests |
| SEC-06 | Addressed in PRD §§7–8/13 and architecture §3: bounded strict parser, normalized private staging, escaped display and export | B05/B08 parser/capacity/formula/XSS tests |
| SEC-07 | Addressed in existing GitHub workflow plus PRD/AGENTS gates | B03/B09 actual workflow and repository settings |
| SEC-08 | Addressed in PRD §§12–13 and architecture §4: minimization/block policy, no tools, validation and provider gate | B02/B07/B09 prompt/fixture, evaluation, provider settings and notice |
| Q-01 | Order-level metadata/invariant, recompute on deletion specified | B04/B05 SQL and overlapping import tests |
| Q-02 | Working normalization, bounds, rounding and ties specified | Confirm B02/B05; golden KPI tests B06 |
| Q-03 | Working alias map, source/internal IDs, duplicate policy and idempotency specified | B02/B05 API models, examples and parser fixtures |
| Q-04 | Five labels, held-out split, denominators and bilingual audit specified | B02 freeze taxonomy and B07 execute evaluation |
| Q-05 | Capacity/operational test gates and restore reconciliation specified | B08/B09 actual load, budget/tier, retention and restore evidence |
| Q-06 | Batch workflow aligned across PRD and AGENTS | Enforce on every implementation batch |

All eight high-priority findings have an approved design mitigation documented; none has been verified in running software. Six medium-priority findings now have a working contract or explicit later acceptance gate; concrete data/evaluation defaults and operational measurements remain pending as stated above. No application code, SQL migration, live AI, cloud or GitHub modification was made. See `docs/decisions.md` for proposed engineering defaults introduced during remediation.
