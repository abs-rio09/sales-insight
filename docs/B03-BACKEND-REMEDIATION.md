# Sales Insight — B03 backend remediation report

Date: 2026-12-08 | Source baseline: original `sales-insight-batch-03.zip` | Scope: backend foundation only | PRD v1.2 unchanged.

**Verdict: backend source hardening implemented and regression-tested against the original installed runtime; patched-runtime verification blocked. Not production ready.** No remote GitHub changes, cloud resources, paid calls, production routes, real credentials, or real customer data were introduced. The original archive remains unchanged.

## 1. Five-task outcome

| Task | Result | Evidence |
|---|---|---|
| 1. Inspect source and dependencies | Complete | Reviewed FastAPI main/config, requirements, tests, API contracts and CI against audit A01/A05/A07/A08 |
| 2. Resolve vulnerable dependencies | Partial / blocked | Candidate direct pins updated; vulnerable lockfiles removed; hash-lock resolution attempted but DNS failed; install/audit remain open |
| 3. Fix exception handling, CORS and logging | Source fixed | New pure ASGI boundaries, explicit origin validation, sanitized protocol-specific errors and correlation events |
| 4. Add regression tests | Complete on original runtime | 23 new cases, covering headers, preflights, validation, logging and direct settings |
| 5. Run verification and update handoff | Partial / blocked | 61 pytest passes, 8 static checks, live HTTP smoke passed on original runtime; updated docs and clean cumulative archive; candidate dependency gate correctly fails |

## 2. Dependency finding A01

The original pins were FastAPI 0.128.2 and Starlette 0.50.0. GHSA-82w8-qh3p-5jfq (CVE-2026-54283) identifies Starlette versions before 1.3.1 as affected by URL-encoded form parsing limits not being enforced. The current health-only routes do not parse forms, but the affected dependency must not be carried into upload/auth work. Published fix: 1.3.1. The proposed candidate pair is FastAPI 0.165.2 and Starlette 1.10.0 (published packages; FastAPI's published dependency metadata allows Starlette >=1.6.0). This is a candidate, not proof of successful resolution, lack of other advisories, or runtime compatibility. Remaining existing direct pins are unchanged. Starlette's newer test-client integration may need adjustments; verify in the resolved environment.

References (public package/advisory information checked 2026-12-08):
- https://github.com/advisories/GHSA-82w8-qh3p-5jfq
- https://pypi.org/project/fastapi/0.165.2/
- https://pypi.org/project/starlette/1.10.0/
- https://pyoven.org/package/fastapi (dependency metadata cross-check)

Changes: `backend/requirements.in`, `backend/requirements-dev.in`. Removed `backend/requirements.txt` and `backend/requirements-dev.txt` because the old snapshots pin an affected version. They must be regenerated as reviewed hash locks in an isolated Python 3.13 environment. Dev compilation constrains shared packages to the runtime lock. CI fails if either lock is absent; installs the dev lock with `--require-hashes` and verifies direct installed pins. `scripts/check_backend_dependencies.py` is a version gate, not a vulnerability scanner. No unverified lock is presented as resolved.

Attempted `uv pip compile backend/requirements.in --python-version 3.13 --generate-hashes --output-file backend/requirements.txt`. It exited 2 because DNS lookup of pypi.org failed. The installed version check exited 1 as expected (old FastAPI and Starlette are still installed in the authoring environment). See `backend-dependency-resolution.txt` and `backend-dependency-gate.txt`. No package replacement was performed in the shared environment. Do not install the old requirements from the original archive. A01 stays open until clean resolution, hash-checked installs, advisory audit, and the complete regression suite pass on patched dependencies.

## 3. Confirmed source changes

### A05 — protocol headers

`backend/app/http_boundary.py`: define stable status-specific API error codes, preserve only WWW-Authenticate for 401, Allow for 405 and Retry-After for 429/503 (case-insensitive). Reject CR/LF-bearing values; drop arbitrary exception headers including Set-Cookie, Content-Length and Content-Type. Route authors must supply only controlled header values. Standard PRD JSON error shape and sanitized messages remain; request ID equals response header. Bodyless statuses do not receive a JSON body. No auth/rate-limit routes have been implemented.

### A07 — CORS and metadata

`backend/app/main.py` and `http_boundary.py`: pure ASGI request metadata is outermost within the FastAPI user middleware stack, then explicit CORS, then the error boundary. Normal responses, rejected/accepted CORS preflights and sanitized application errors get no-store, nosniff and server-generated correlation IDs. Allowed origins can read X-Request-ID; credentials remain disabled. GET only; Authorization preflight intentionally rejected until an authentication topology is approved. CORS middleware-generated preflight responses are intentionally protocol-level text, not the JSON API error envelope. No wildcard, public origin, or production access added. `config.py` validates both directly constructed Settings and environment-loaded settings, including nonzero ports. CORS is not an authorization mechanism.

### A08 — safe diagnostics

Use `uvicorn.error.sales_insight` logger with JSON events containing only event code, request ID, status and duration in milliseconds. Unexpected pre-response exceptions are sanitized and logged as an internal error event; no exception message, raw URLs, query strings, bodies, headers, tokens or customer data. Server-generated correlation ID ignores client input. Local Uvicorn command uses `--no-access-log`; do not expose raw URL access logs. No full observability stack, centralized retention, or incident monitoring is implemented. Responses already started cannot be replaced; future streaming/background endpoints need separate failure handling. ASGI server/infrastructure logs outside the boundary must be reviewed before production. Liveness remains 200 and readiness remains 503 until actual dependencies are implemented.

## 4. Tests and actual evidence

Authoring runtime: Python 3.13.5; FastAPI 0.128.2; Starlette 0.50.0; Pydantic 2.13.5; httpx 0.28.1. These tests do not certify patched candidate versions.

| Check | Result |
|---|---|
| `python -m pytest -q` | PASS 61 (41 backend, 20 mining; 23 new regression cases) |
| `python scripts/check_foundation.py` | PASS 8 |
| `python scripts/smoke_backend.py` | PASS actual loopback /health 200, explicit CORS, /ready 503 |
| Candidate hash-lock generation | BLOCKED PyPI DNS |
| Installed candidate dependency check | Expected failure on old runtime |
| Isolated patched install, pip check, pip-audit | NOT RUN |
| Frontend package lock, build, lint, typecheck | NOT RUN; npm registry DNS blocked in authoring environment |
| Owner Ubuntu npm connectivity | User reported PONG 301ms; Node 24.21.0, npm 11.19.0, Git 2.53.0, Python 3.14.4 |
| Full-stack actual Next.js browser integration | NOT RUN |
| Remote GitHub Actions, repository writes | NOT RUN / none |

Regression tests cover mixed-case protocol headers, stripping unrelated headers, mapped status codes, accepted and rejected CORS preflights, Authorization denial, correlation exposure, redacted internal errors and query/validation values, safe structured success/error logs, and invalid direct origin configuration. Tests use temporary routes on fresh app instances only. Old tests and mining code remain. The eight foundation checks are limited static checks, not full CI/security scanners. Evidence files are in `docs/`.

## 5. Remaining audit issues and acceptance

A05/A07/A08 source fixes are verified against the baseline installed runtime; re-run after dependency migration before closing. A01 and A02 (frontend) remain blocked pending local network-enabled verification. A03 (CI security), A04/A06 (mining validation), A09 (regression coverage), A10 (overall handoff consistency), A11/A12 (maintainability/demo safeguards) remain open; this scoped patch is not the full B03-R batch. New CI lock gating is a limited improvement, not a complete dependency/secret scanning solution. Auth, tenant isolation, database roles, job quotas, upload security, provider privacy, deployment and release gates remain unimplemented. Do not advance to B04 or production on the strength of these baseline tests alone.

## 6. Next action

Use `docs/codex-backend-verification.md` with the revised archive. The owner's working npm connectivity removes a likely local obstacle, but does not prove the candidate versions resolve or that frontend builds. Run isolated dependency generation/audit, tests against patched runtime, frontend build/lint/typecheck and local integration. Report results rather than bypassing failed gates. No remote actions without approval.
