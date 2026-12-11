# Codex handoff — B03 backend and frontend verification

Work in a new extracted copy of the **backend-fixed** cumulative archive, or reconcile changes with the existing local project using Git diff. Do not overwrite local edits. Never create/push/merge a GitHub repository or provision a provider. Keep the application loopback-only. The owner has reported Node 24.21.0, npm 11.19.0, Git 2.53.0, Python 3.14.4 and successful npm ping. Python 3.13 and uv availability are not yet confirmed; use a project-specific CPython 3.13 virtual environment, not system Python. Read PRD.md, AGENTS.md, STATUS and B03-BACKEND-REMEDIATION.md.

## Backend verification gates

1. Verify `python3.13 --version` and `uv --version`. If Python 3.13 is absent, obtain it through a trusted distribution/uv installation (`uv python install 3.13`, then `uv venv --python 3.13 .venv`). Do not remove system Python. Use a trusted and reviewed uv version. If uv is unavailable, arrange installation first.
2. Review the candidate package pins and actual release metadata/advisories; correct any conflicts with minimal changes and record the reason. Do not restore the retired Starlette 0.50.0 locks. Verify FastAPI/Starlette/TestClient compatibility (the new Starlette release may change optional HTTP client requirements). Generate both hash locks; inspect the diffs. Use a vetted pip-audit installation in a separate tool environment to audit both resolved locks before installation (e.g. `pip-audit --require-hashes --disable-pip -r backend/requirements.txt` and the corresponding dev file). Do not skip unresolved vulnerabilities or use `--ignore-vuln` without an approved, documented exception. Record tool versions and audit outputs.

```zsh
# Run from repository root; use a NEW virtual environment.
uv venv --python 3.13 .venv
source .venv/bin/activate
uv pip compile backend/requirements.in --python-version 3.13 --generate-hashes -o backend/requirements.txt
uv pip compile backend/requirements-dev.in --python-version 3.13 --generate-hashes -o backend/requirements-dev.txt
# Review both generated locks and perform the audits above BEFORE install.
uv pip install --python .venv/bin/python --require-hashes -r backend/requirements-dev.txt
python scripts/check_backend_dependencies.py
uv pip check --python .venv/bin/python
python -m pytest -q
python scripts/check_foundation.py
python scripts/smoke_backend.py
```

3. Verify a fresh runtime-only environment separately against `backend/requirements.txt` (hash-checked install, dependency check and smoke test). If a test-client compatibility issue appears with the upgraded libraries, fix the tests or direct dev pin only after checking package metadata; do not downgrade the patched runtime to make old tests green. All tests must pass on the new runtime. Do not claim that absence of known advisories proves security.
4. Run actual backend locally with `python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log`. `/health` = 200; `/ready` = 503 intentionally; accepted and rejected CORS preflight metadata tested. Record dependency and runtime evidence.

## Frontend verification gates

```zsh
cd frontend
node --version
npm --version
npm ping
npm install --package-lock-only --ignore-scripts
# Review package-lock.json and any registry/advisory issues before install.
npm audit --audit-level=high
npm ci
npm run lint
npm run typecheck
cp -n .env.local.example .env.local
NEXT_TELEMETRY_DISABLED=1 npm run build
npm run start
```

With the backend running, open http://localhost:3000, click Check backend, and inspect the actual Next.js site, routes and responsive layout. Verify only local requests, synthetic demo data and fail-closed readiness. Capture build/audit/connection evidence. If a package version is unavailable, resolve a supported compatible patched release and record why; never use `npm audit fix --force` or disable TLS. Keep package-lock.json and both Python hash locks with the project for reproducibility. Do not put secrets in the frontend environment.

## Report back

Return exact changed files, tool versions, dependency resolution, all command exit results, test counts, remaining advisory findings, and blockers. Update STATUS.md only for verified evidence. No remote GitHub changes. A03/A04/A06/A09/A10/A11/A12 and other remaining foundation tasks are not closed by this backend patch; no B04 authentication/database implementation until the foundation gate passes.
