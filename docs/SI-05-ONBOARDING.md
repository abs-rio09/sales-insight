# SI-05 onboarding database slice

The private `ops_private.onboard_workspace(name)` function is a narrow operation
for the trusted API role. It takes no user or tenant ID argument. The non-login,
non-BYPASSRLS function owner receives only required column grants, and the
existing FORCE RLS remains enabled. Public/browser roles cannot execute it.
It verifies current email confirmation, ban, anonymous and deletion status,
then serializes on the account lifecycle row before creating/reusing a workspace.
A deleted account or deleting workspace is not reactivated.

**Not an HTTP authentication implementation.** Before this function is reachable,
FastAPI must verify signature, fixed algorithm, issuer, audience, expiry and subject
using an audited JWT library and provider configuration, and derive identity from
that verification and current-account lookup. Use parameterized
`SELECT set_config('app.user_id', %s, true)` (SET LOCAL semantics) inside a
dedicated API transaction; never accept identity from headers/body or set it
session-wide. Roll back on exceptions. A compromised API SQL role is not
contained by the context variable.

Tests apply both migrations to a disposable PostgreSQL cluster with synthetic
provider Auth columns. They check denial, narrow grants, concurrent onboarding,
cross-tenant access and reuse of one physical connection across commit/rollback.
Actual Supabase Auth/PostgREST configuration, real JWT failures, pooled driver
integration, UI, business update, and provider-side lifecycle race behavior remain
unverified. The API still has no domain endpoints. Do not enable real data.
No provider deployment or dependency changes in this slice.
