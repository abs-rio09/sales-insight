# Sales Insight — local development foundation (Batch 03)

AI and Data Mining powered analytics for small Bangladeshi businesses. Start with `PRD.md`, `AGENTS.md`, `docs/STATUS.md`, `docs/architecture.md` and `docs/data-mining.md`. This development scaffold uses synthetic data and a local health-only backend. See the [backend dependency audit](docs/DEPENDENCY-AUDIT.md) and [frontend verification report](docs/FRONTEND-VERIFICATION.md) for the current local evidence.

## Ubuntu / zsh local setup

Download and extract the Batch 03 ZIP into a NEW directory, not an existing working repository. The archive excludes Git metadata and build artifacts. Check existing files before copying. Commands below require internet access for package downloads and should be executed from the extracted root. Tested authoring tools: Node 22.16.0, npm 10.9.2, CPython 3.13.5, Git 2.47.3. Use supported patched versions in the same major/minor families after checking advisories. Codex was not available in the authoring environment.

```zsh
node --version
npm --version
python3.13 --version
git --version
codex --version
# In the NEW extracted project root only:
git init -b main
git status --short
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r backend/requirements-dev.txt
python scripts/check_backend_dependencies.py
python -m pip check
python -m pytest -q
python scripts/check_foundation.py
python scripts/smoke_backend.py
```

The runtime and development Python hash locks were generated and audited locally. Use the supplied locks for installation and review and audit any regenerated locks before use. Keep dependencies in the virtual environment. Provider configuration is unnecessary for this batch. The repository-wide secret scan remains a Batch 03 gate.

Run backend in one terminal (project root, active venv):

```zsh
export SI_ALLOWED_ORIGINS='http://localhost:3000,http://127.0.0.1:3000'
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

`curl -i http://127.0.0.1:8000/health` must return 200. `/ready` returns 503 until required services are implemented/configured. This is intentional. Do not expose this scaffold to the internet. Only local origins allowed; no private routes or real auth yet. The API logs safe correlation events through `uvicorn.error.sales_insight`; keep access logs disabled. CORS preflights intentionally use framework protocol text responses, with the same correlation/no-store/nosniff headers.

In a second terminal, from project root:

```zsh
cd frontend
export NEXT_TELEMETRY_DISABLED=1
npm audit --audit-level=low
npm ci
npm run lint
npm run typecheck
export NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
npm run build
npm run start
```

Visit http://127.0.0.1:3000 and click **Check backend** to verify that the local backend is reachable. To use the sales dashboard, follow the local setup in [docs/SI-09-DASHBOARD.md](docs/SI-09-DASHBOARD.md). Visit `/demo/mining` for synthetic results. Use `npm run dev` for development with hot reload. The frontend CI job requires the reviewed npm lockfile.

## Offline designs and fixtures

- Open `prototype/index.html` and `prototype/mining.html` locally. Both are offline design references, not Next.js output. PNG screenshots provided.
- Original `data/sales.csv` (500 lines) and `data/reviews.csv` (100 reviews) remain unchanged. New `data/market_baskets.csv` is a separate synthetic business with 600 orders. Never mix fixtures to compare golden metrics.
- `PYTHONPATH=. python scripts/generate_baskets.py` regenerates the fixture and golden JSON; `python scripts/build_mining_preview.py` regenerates the standalone preview. Copy regenerated expected JSON to `frontend/lib/mining-demo.json` only if fixture is still synthetic; run checks. Actual timing observations are separately recorded.
- Prior Batch 02 validation scripts need pandas, jsonschema and Playwright/Chromium in a separate development environment; see their source and prior validation records.

## GitHub / Codex boundary

Local Git initialization was verified in the authoring environment; no commits, remotes, issues or cloud resources created. The ZIP does not include `.git`. After extracting, inspect `git status`, never overwrite unrelated code or commit secrets. Read `docs/github-workflow.md` and `docs/codex-batch-03-resume.md`. `codex` can resume the remaining network-enabled checks. Do not push or create a remote without owner authorization. Branch protection and CI execution are separate future steps.
