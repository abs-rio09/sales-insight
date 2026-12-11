# GitHub management — operational plan v1.1

Prepared 2026-12-08 | Planning deliverable B01-04 complete | Remote implementation not started

## Repository and approvals

Proposed repository: `sales-insight`, private initially, default branch `main`. One monorepo, no separate long-lived development branch needed. Confirm owner/account, repository access, visibility and any hosting costs before remote setup. Do not create or modify remote resources, push, merge or deploy without explicit owner approval for the relevant action. Check for an existing repo first; a search returning no matches is not proof none exists. Do not change other projects. Use feature branches and preserve unrelated edits.

## Work item lifecycle

- Source of truth: approved PRD and decision log; `docs/backlog.md` is the initial issue manifest. When remote issue creation is approved, create four milestones and issues in dependency order, one issue per task ID, map returned issue numbers to backlog, and avoid duplicates by matching stable ID.
- Milestones: Foundation (B01–B04), Sales (B05–B06), AI (B07), Release (B08–B09).
- Labels: `frontend`, `backend`, `database`, `ai`, `security`, `testing`, `docs`, `devops`, `blocked`; priority `P0`, `P1`, `P2`; status tracked by open/closed issue and optional project board To do / In progress / Review / Blocked / Done. Do not require paid project-board features.
- Issue title: `[B04-02] Create tenant-safe schema`. Body: goal, PRD requirement/SEC IDs, dependencies, out of scope, implementation steps, acceptance tests, evidence and blockers. Close only after accepted work and actual verification; use `Closes #N` only for the correct remote issue.
- One batch at a time: up to five substantial or ten small tasks, ordered by dependencies. Update STATUS after each batch with files, executed tests/results, unresolved findings and pending approval. If a gate fails, stop dependent work; do not claim completion.

## Branch and pull request convention

Use `feat/B04-02-tenant-schema`, `fix/B05-03-duplicate-import`, or `docs/B01-04-github-workflow` (or one cohesive `feat/batch-03-foundation` branch). Use clear commits such as `feat(api): validate sales CSV (B05-02)`; no history rewrite on shared branches. Local commits when requested by the approved batch; no push without approval. Start from current main and inspect git status, diff and tests before committing. Keep a reviewable PR per coherent feature/batch; split if the change becomes difficult to review. PR body: linked IDs/issues, summary, screenshots when UI, actual test commands/results, schema migration/rollback, security checklist, known gaps, deployment implications. A passing CI run is necessary but not sufficient for acceptance.

## Main protection (configure after approval)

Where supported by selected plan, require PRs and successful relevant checks, block force pushes and branch deletion, require resolved conversations, restrict bypass and require an independent review when an eligible reviewer exists. For solo ownership, never falsely report independent approval: record owner review and any plan limitation, retain a PR/checks workflow. Protect production environments with owner-controlled approvals where supported; otherwise require manual owner-approved deployment. Do not enable automatic production deploy on push. Record actual settings and verify against a test PR; do not assume provider capabilities.

## CI security and checks

- B03: `.github/workflows/ci.yml` should run on `pull_request` and authorized push events; default `permissions: contents: read`. Use hosted ephemeral runners, pin third-party actions to full commit SHAs, use checked-in lockfiles and pinned runtimes. Treat PR titles/branches and all external input as untrusted. Never execute untrusted PR code with elevated `pull_request_target` privileges.
- Required jobs after implementation: `frontend-checks` (install from lockfile, lint, TypeScript, unit tests, build), `backend-checks` (locked install, lint, pytest), `security-checks` (secret scanning, dependency audit), `database-checks` (migration and RLS/authorization tests against disposable local DB), `e2e-checks` (synthetic local services). Initially require only existing jobs; add new required checks when operational, and document any exemptions. Do not report placeholders as meaningful coverage.
- No production keys, real customer data or live OpenAI requests in ordinary CI. Scope job permissions, isolate artifacts/logs, do not cache secrets. Validate production environment secrets and deployment separately; never paste them into issues or chat. Review dependency updates and migration diffs before merge. Investigate critical/high vulnerabilities; do not suppress without documented mitigation and owner decision.
- Deployment job separate from PR CI; staging and production credentials separate, prefer short-lived credentials where supported. Manual approvals for production; migration plan and rollback/restore runbook, smoke tests, monitoring and stop conditions. See SEC-07 in SECURITY-REVIEW.md.

## Release gates

1. Foundation: local build/test, approved DB/access design, auth and two-user isolation.
2. Sales: exact fixture metrics, invalid/duplicate import tests, responsive dashboard.
3. AI: bilingual held-out evaluation, job fencing, quota/budget, deletion and injection tests.
4. Release: all Must features and security gates verified, no unresolved high-risk findings, staging smoke and restore, legal/privacy/provider settings reviewed, owner approval. Tag release `v1.0.0` only after deployment verification and approval; attach release notes, limitations and rollback instructions.

## First remote setup checklist (not executed)

1. Confirm account/repo with read-only lookup. Obtain explicit approval to create private repository if missing.
2. Prepare local repository in B03, review `git status`, `.gitignore`, `.env.example`, lockfiles and secret scan; no real credentials. Owner approves initial push separately.
3. After approved push, configure verified branch rules and CI check names, then create milestones/issues from backlog with stable IDs. Owner approval required for remote changes. Record repository URL and issue mappings in STATUS.
4. Verify settings with a small PR and test evidence; record unavailable controls and compensating measures. Never claim remote setup complete before verification.

References: docs/SECURITY-REVIEW.md; https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target
