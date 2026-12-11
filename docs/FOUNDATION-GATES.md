# Foundation gates and MVP preparation

## Current baseline

PR #1 is the source-import and CI integration gate. At the time of this draft,
the remote branch lacks the application, PRD, AGENTS and hashed lockfiles.
Local test results are not remote CI evidence. Do not mark missing checks green.

## Dependency order

| Gate | Acceptance evidence |
|---|---|
| Source import | Reviewed diff, synthetic fixtures only, secret scan passes, both audited Python lockfiles present |
| Backend | Audit both locks, fresh runtime sync with hashes, dependency check, all pytest tests, runtime-only HTTP smoke: health 200 and readiness 503 |
| Frontend | Node 24, committed npm lock, npm ci, dependency audit, lint, strict typecheck, real tests, production build |
| Hygiene | Accurate README, contribution and security policies, placeholder environment example, issue and PR templates |
| Backlog | Read imported PRD and AGENTS; map features to issues with acceptance criteria and dependencies |
| MVP | Implement the highest-priority dependency-ready issue with tests; confirm CI before dependent work |

The current workflow already proposes a frontend job. To avoid duplicate checks,
review whether to extract it into a separate PR after the backend gate is green.
Never remove a real test or security gate merely to obtain a green status.

## Proposed backlog taxonomy (not yet PRD-verified)

Labels: backend, frontend, data-mining, docs, ci, good-first-issue,
priority:high, priority:med, priority:low.

MVP milestone: verified foundation, secure workspace/auth and tenant isolation,
validated CSV ingestion, deterministic sales analytics, production mining,
review-analysis interface and safe demonstration. The actual PRD determines scope.

Beta milestone: integration hardening, accessibility/responsiveness, performance,
security regression coverage, operational readiness and portfolio presentation.
No external paid services, live customer data or OpenAI API key assumed.

## Approval and execution

Use a small focused branch and PR, with a How verified section and actual
CI links. No direct main writes, force pushes or deletion of unmerged work.
Leave auth, security, secrets, CI-permission and major dependency changes
for owner review. No required checks skipped or weakened.

After real checks are registered, the repository owner can configure free public
repository main protection under Settings > Branches (or Rules > Rulesets):
require a pull request and the applicable successful checks, block force pushes
and deletion, and do not require impossible self-approval for a solo maintainer.

This document is a preparation checklist, not implementation evidence.
