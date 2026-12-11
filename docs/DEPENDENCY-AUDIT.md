# Batch 03 backend dependency audit

Recorded 2026-12-08 from supplied local verification results.

| Gate | Result |
|---|---|
| B03-R01 / A01, backend dependency security | **Passed locally** |
| B03-03 / A05/A07/A08, local backend foundation | **Passed on the patched runtime** |

## Dependency verification

| Tool or package | Verified version |
|---|---|
| Python | 3.13.12 |
| uv | 0.13.13 |
| FastAPI | 0.165.2 |
| Starlette | 1.10.0 |
| pytest | 9.0.3 (upgraded) |

| Environment | Hash-locked requirements | Vulnerability audit | Installed packages |
|---|---|---|---:|
| Runtime only | [`backend/requirements.txt`](../backend/requirements.txt) generated | Passed | 14 |
| Development | [`backend/requirements-dev.txt`](../backend/requirements-dev.txt) generated | Passed | 22 |

All dependency compatibility checks passed. Starlette 1.10.0 is above the 1.3.1 fix threshold documented for A01 (CVE-2026-54283). These results close the local backend dependency finding and provide evidence for the backend portion of SEC-07. [Earlier backend remediation report](B03-BACKEND-REMEDIATION.md#2-dependency-finding-a01)

The lockfile headers record `uv pip compile` with `--generate-hashes` for both inputs. The verification summary supplies outcomes for the audits, installations, compatibility checks and backend checks. Exact invocations for those checks, the audit tool version and raw output were unavailable for this record. [Verification procedure](codex-backend-verification.md)

## Local backend verification

| Check | Supplied result |
|---|---|
| pytest suite on the patched runtime | 61 passed with one `httpx` deprecation warning |
| `GET /health` | 200 |
| `GET /ready` | 503, expected while service dependencies are absent |
| Response metadata | Security headers and request IDs verified |

Resolved 2026-12-11: the warning was Starlette 1.10's `StarletteDeprecationWarning` from `starlette.testclient` ("Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead"). The dev lock now pins `httpx2==2.18.1` instead of `httpx==0.28.1`; the runtime lock is unchanged, and pytest passes with `-W error::DeprecationWarning`.

## Remaining Batch 03 findings

| Finding | Pending evidence or work |
|---|---|
| A02 / B03-02 | Reviewed frontend lockfile, dependency install and audit, lint, typecheck and production build |
| A03 / B03-04 (SEC-07) | Workflow validation and execution, CI dependency and secret scanning, and repository settings verification |
| A04 / A06 | Mining validation |
| A09 | Remaining regression coverage |
| A10 / B03-05 | Handoff consistency and full-stack browser integration |
| A11 / A12 | Maintainability and demo safeguards |

Batch 04 remains blocked on Batch 03 acceptance. Runtime security controls, provider and restore checks, and owner release authorization remain separate gates. This revision records the supplied evidence in this file and [project status](STATUS.md).
