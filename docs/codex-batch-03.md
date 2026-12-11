# Codex handoff — Batch 03 foundation (five tasks)

Owner must confirm MVP defaults, local environment and repository path before B03. Remote actions, paid services, deployments and real data are out of scope. The Batch 02 ZIP is a planning/data reference, not an application repository. Do not overwrite an existing repository; inspect first. Record tool versions and actual checks. Use AGENTS.md, PRD.md, docs/architecture.md, docs/decisions.md, docs/backlog.md, docs/design-system.md and docs/SECURITY-REVIEW.md as contracts. Design prototype is reference only; preserve synthetic fixtures. Stop affected work on failed security or acceptance gates.

## Local Ubuntu/zsh preflight (commands for owner; not executed on user's machine)

```zsh
pwd
node --version
npm --version
python3 --version
git --version
codex --version
```

If a command is missing, report it and verify current official installation instructions separately; do not install blindly or copy credentials. Choose compatible supported versions, record versions and lockfiles. In a new local directory only, unpack the approved package, then start Codex from the package root. Existing repo: inspect `git status --short`, `git remote -v` locally (redact URLs with credentials) and compare before copying. Do not share token-bearing URLs. No git push.

## Prompt 1 — B03-01 local monorepo

Read AGENTS.md and the full PRD and architecture. Inspect the working directory and git status. If this is a new authorized directory, initialize git locally and prepare frontend/, backend/, docs/, data/, prompts/; retain the approved artifacts, add `.gitignore` for env files, credentials, local databases/caches, build products, raw customer data and local logs. `.env.example` contains placeholders only. Do not create a remote, push, commit without approval, or provision services. Verify existing files are preserved and update STATUS with evidence. Stop on conflicting repository identity or sensitive data.

## Prompt 2 — B03-02 frontend scaffold

Implement Next.js App Router strict TypeScript + Tailwind + shadcn/ui foundation in frontend/ with pinned compatible dependencies and committed lockfile (if local commits approved). Use the design-system and offline HTML prototype as visual reference; do not treat them as production code. Create accessible layout and honest placeholder routes; no fake authentication or backend success. Configure lint/typecheck/build scripts. Recharts reserved for B06. Verify npm install/build/lint/typecheck using actual outputs; no remote or provider calls.

## Prompt 3 — B03-03 backend scaffold

Implement FastAPI foundation in backend/ with Python compatible pinned dependencies, Pydantic and pytest, `/health` and `/ready` with documented semantics (readiness distinguishes unconfigured dependencies from available), safe sanitized error shape, no credentials or actual DB connections required for local scaffold. Add tests for endpoints and safe configuration. Run pytest; document commands, environment and actual results. No production domain endpoints, migrations or AI calls yet.

## Prompt 4 — B03-04 secure CI preparation

Create local GitHub Actions workflow from docs/github-workflow.md: least-privilege read-only permissions, verified external action SHA pins, lockfile installs, frontend build/lint/type and backend tests, secret/dependency scan plan, no privileged untrusted PR context, no real keys. Verify actual action metadata and workflow syntax before selecting versions. No remote workflow run, repository creation, push, merge or branch protection changes without separate authorization. If actual CI requires remote access, mark that evidence pending.

## Prompt 5 — B03-05 local integration and README

Write developer README for Ubuntu/zsh, prerequisites, env placeholders, startup commands, health/readiness and local tests. Verify frontend/backend connectivity locally using explicitly bounded CORS and no private data. Update STATUS with each task's files/commands/results, known limitations and blockers. Run relevant checks and inspect diff; do not mark runtime gates passed without evidence. Produce concise batch report and stop before B04. B04 concrete grants/roles, provider support and auth must pass approved architecture gates.

## Completion gate

All 5 task IDs recorded; actual build/lint/type/pytest evidence; secure local workflow and docs; no real data, secret leakage or unauthorized remote actions. Repository and remote CI are separate approvals. Report blockers instead of claiming success.
