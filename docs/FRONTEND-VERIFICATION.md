# Batch 03 frontend verification

2026-12-08 to 2026-12-09 (Asia/Dhaka) | Linux x86_64 | Node 24.21.0 | npm 11.19.0

**B03-02 / A02 passed locally.** The final lockfile audited with zero known vulnerabilities. Clean installation, lint, strict TypeScript and the production build passed. The B03-05 local integration smoke test passed in HTTP and Chrome against fresh loopback servers.

| Task | State | Evidence |
|---|---|---|
| 1 / B03-02, A02 | Done | Sandboxed registry ping returned PONG in 326 ms. npm resolved the exact direct pins and generated a version 3 lockfile |
| 2 / B03-02, A02, SEC-07 | Done locally | Updated PostCSS from 8.5.6 to 8.5.34. Final audit reported zero vulnerabilities. `npm ci` installed 364 packages and `npm ls --all --json` found no dependency tree problems |
| 3 / B03-02 | Done | Fixed one lint warning in the PostCSS config export. Lint, strict TypeScript and the Next.js 16.5.0 production build exited 0 |
| 4 / B03-05, A10 | Local integration done | HTTP and browser checked all 16 application routes. Browser navigation, the synthetic mining demo and the real FastAPI connectivity check passed |
| 5 / B03-02 and B03-05 | Done | Updated this report, [project status](STATUS.md) and the [local setup instructions](../README.md) |

## Dependency and build results

The npm commands ran in `frontend/`, except the initial registry ping, which ran in the workspace root. The npm network commands used `--cache=/tmp/sales-insight-npm-cache --fetch-retries=0 --fetch-timeout=15000` with the public npm registry. The registry was reachable inside the terminal sandbox. The preceding run's `EAI_AGAIN` and offline cache miss did not recur.

| Command | Actual result |
|---|---|
| `npm ping --registry=https://registry.npmjs.org` | Exit 0, PONG 326 ms |
| `npm install --package-lock-only --ignore-scripts --no-audit` | Exit 0, resolved the original dependency manifest |
| `npm audit --json --audit-level=low` | Exit 1, one affected package at high severity. PostCSS 8.5.6 matched two high and two moderate advisories |
| `npm view postcss@8.5.34 version engines dependencies --json` | Exit 0, confirmed the patched version and its Node compatibility |
| `npm install --save-dev --save-exact postcss@8.5.34 --package-lock-only --ignore-scripts --no-audit` | Exit 0, updated the direct pin and lockfile |
| `npm audit --audit-level=low` | Exit 0, zero known vulnerabilities across all severities |
| `npm ci` | Exit 0, 364 packages installed, 365 audited, zero vulnerabilities. npm warned the existing ESLint 9.39.1 pin is unsupported |
| `npm ls --all --json` | Exit 0, no missing or invalid dependencies reported |
| `npm run lint` | First run exited 1 with one `import/no-anonymous-default-export` warning. Named the existing PostCSS config object and reran with the existing zero-warning limit. Exit 0 |
| `npm run typecheck` | Exit 0 |
| `NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000 npm run build` | Exit 0, all 18 static generation targets completed |
| `NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_API_BASE_URL=http://localhost:8000 npm run build` | Exit 0, all 18 static generation targets completed with the browser test's loopback API URL |
| `python3 scripts/check_foundation.py` | Exit 0, eight static checks passed |

The initial PostCSS audit linked four advisories. [GHSA-qx2v-qp2m-jg93](https://github.com/advisories/GHSA-qx2v-qp2m-jg93), [GHSA-6g55-p6wh-862q](https://github.com/advisories/GHSA-6g55-p6wh-862q), [GHSA-fxqj-rqcc-2cmp](https://github.com/advisories/GHSA-fxqj-rqcc-2cmp), [GHSA-r28c-9q8g-f849](https://github.com/advisories/GHSA-r28c-9q8g-f849)

The lockfile contains 448 npm registry archives with SHA-512 integrity and six dependencies bundled in a verified parent archive. All direct manifest pins match the lockfile and installed tree. The lockfile hash stayed stable across `npm ci` and build. The targeted credential-pattern check found no matches in the npm manifest or lockfile. Repository-wide secret and CI scanning remain part of A03 (SEC-07).

## Production smoke test

The passing run used `next start --hostname 127.0.0.1 --port 33003` and `SI_ALLOWED_ORIGINS=http://127.0.0.1:33003 .venv/bin/python -m uvicorn backend.app.main:app --host ::1 --port 8000 --no-access-log`. The standard backend IPv4 port was already occupied, so the test used the documented `http://localhost:8000` API setting and a separate IPv6 loopback listener. The temporary HTTP and Playwright harnesses exited 0. Chrome 158.0.8127.107 ran with its sandbox enabled after approval to launch outside the terminal sandbox. The first browser run reached all pages but timed out during navigation. The full run passed after both test servers were restarted for the same build.

- HTTP 200 for all 16 application routes, the generated stylesheet loaded, and an unknown route returned 404. Responses included `nosniff`, `no-referrer` and `DENY` headers. The `X-Powered-By` header was absent.
- Main navigation worked at 360, 768 and 1440 px with no horizontal document overflow. The synthetic demo rendered six association rules and ten ABC rows.
- Clicking **Check backend** reached the local FastAPI service. The validated response was HTTP 200 with `status: ok`, the explicit allowed origin, `Cache-Control: no-store` and a request ID. The HTTP check also verified that a different origin received no CORS allow-origin header.
- Readiness returned the expected HTTP 503. A simulated refused connection showed the backend-unavailable state and restored the button. The normal browser run reported no external requests or unexpected console or page errors.

## Changes and remaining gates

Changed [frontend/package.json](../frontend/package.json), [frontend/package-lock.json](../frontend/package-lock.json), [frontend/postcss.config.mjs](../frontend/postcss.config.mjs), [README.md](../README.md), [STATUS.md](STATUS.md) and this report. Before and after hashes matched for all 10 backend source, test and dependency files. `git status --short --branch` exited 128 because this workspace lacks usable Git metadata.

B03-04 / A03 remains pending for workflow validation and execution, CI dependency and secret scanning, and repository settings verification. Overall handoff acceptance remains pending on B03-04. The ESLint support warning remains a maintenance item. The existing `uploads/` ignore rule covers the frontend's `/dashboard/uploads` placeholder source, so its inclusion in a future Git handoff needs verification. The next batch is the remaining Batch 03 foundation verification. Batch 04 remains gated on Batch 03 acceptance. The owner authorized local verification. Remote work and release require separate approval.
