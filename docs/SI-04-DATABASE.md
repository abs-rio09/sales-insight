# SI-04: private sales schema, local verification

This migration is a local-only schema/isolation slice of #19, not a hosted deployment
or completed authentication feature. Apply once through a migration administrator.
It requires provider-owned `auth.users(id)`, `anon` and `authenticated` to exist.
It deliberately fails on existing role/schema names rather than assuming they are safe.
No database password, API key, real record or external endpoint is introduced.

`si_owner` is non-login; `si_api` is a non-owner/non-BYPASSRLS login without a
provisioned password. Runtime receives tenant-filtered SELECT only. Browser roles
receive no private schema/table access. FORCE RLS applies even to the table owner;
default privileges are revoked for objects created as `si_owner`. Every future
migration must create private objects as that role (or explicitly audit its creator).

Identity settings are trusted API context, NOT credentials: SI-05 must verify the
JWT/current eligible Auth account and set canonical UUID identity transaction-locally.
A compromised API SQL role could choose another setting; RLS does not authenticate
an arbitrary database client. This migration exposes no HTTP route or browser RPC.

Pytest creates a new socket-only PostgreSQL cluster under a private temporary folder,
uses installed binaries (Ubuntu GitHub runner), applies the real migration, and runs
negative tenant/role/write tests, transaction reuse, precision/FK and unique-owner
race tests. No Docker, downloads, sudo or new Python dependency. Missing binaries
fail the test rather than skip. The provider-owned Auth table is a test-only stub;
this is PostgreSQL isolation evidence, not Supabase Auth/PostgREST integration.

Remaining #19/#20/#21 gates: narrow verified onboarding/import mutation functions,
current Auth eligibility lookup, live provider grant inspection, quota admission,
canonical-order commit checks, stage expiry sweeper, and real pool/HTTP integration.
No worker, cleanup or migration credentials are activated. Runtime writes remain
denied until those independently reviewed operations exist. Monetary domains reject
overprecision rather than rounding silently; the row parser remains responsible for
full Unicode, ISO-text and alias validation. No SQL execution occurs in production.
