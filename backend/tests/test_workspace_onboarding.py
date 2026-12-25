"""Real PostgreSQL onboarding tests; Auth columns are a synthetic provider stub."""
from concurrent.futures import ThreadPoolExecutor
import threading

import pytest

from backend.tests.test_private_sales_db import Database, ROOT, database, uid


@pytest.fixture(scope="module")
def onboard_db(database: Database) -> Database:
    database.sql("""ALTER TABLE auth.users
        ADD COLUMN email_confirmed_at timestamptz,
        ADD COLUMN banned_until timestamptz,
        ADD COLUMN deleted_at timestamptz,
        ADD COLUMN is_anonymous boolean NOT NULL DEFAULT false;
        UPDATE auth.users SET email_confirmed_at=now();""")
    database.sql((ROOT / "supabase/migrations/202612130001_workspace_onboarding.sql").read_text(), user="migrator")
    return database


def add_user(db: Database, number: int, confirmed: bool = True) -> None:
    # All SQL values here are fixed synthetic test constants, never request data.
    confirmation = "now()" if confirmed else "NULL"
    db.sql(f"INSERT INTO auth.users (id,email_confirmed_at) VALUES ('{uid(number)}',{confirmation})")


def onboard(db: Database, number: int, *, succeeds: bool = True) -> str:
    return db.sql(f"BEGIN; SET LOCAL app.user_id='{uid(number)}'; "
                  "SELECT ops_private.onboard_workspace(' Synthetic shop '); COMMIT;",
                  user="si_api", succeeds=succeeds)


def test_onboarding_is_idempotent_and_owner_scoped(onboard_db: Database) -> None:
    add_user(onboard_db, 101)
    first = onboard(onboard_db, 101)
    assert onboard(onboard_db, 101) == first
    assert onboard_db.as_owner("SELECT id FROM app_private.businesses", 101) == first
    assert onboard_db.as_owner("SELECT name FROM app_private.businesses", 101) == "Synthetic shop"
    assert onboard_db.as_owner(f"SELECT count(*) FROM app_private.businesses WHERE id='{first}'", 2) == "0"
    assert onboard_db.sql(f"SELECT count(*) FROM app_private.account_lifecycle WHERE user_id='{uid(101)}'") == "1"


def test_concurrent_onboarding_returns_same_workspace(onboard_db: Database) -> None:
    add_user(onboard_db, 102)
    barrier = threading.Barrier(2)

    def run(_: int) -> str:
        barrier.wait(timeout=5)
        return onboard(onboard_db, 102)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, range(2)))
    assert results[0] == results[1]
    assert onboard_db.sql(f"SELECT count(*) FROM app_private.businesses WHERE owner_id='{uid(102)}'") == "1"


@pytest.mark.parametrize("identity", ["", "not-a-uuid"])
def test_missing_or_malformed_context_denied(onboard_db: Database, identity: str) -> None:
    error = onboard_db.sql(f"BEGIN; SET LOCAL app.user_id='{identity}'; "
                           "SELECT ops_private.onboard_workspace('Synthetic'); COMMIT;",
                           user="si_api", succeeds=False)
    assert "ACCOUNT_UNAVAILABLE" in error


@pytest.mark.parametrize("number,mutation", [
    (103, "email_confirmed_at=NULL"),
    (104, "deleted_at=now()"),
    (105, "banned_until=now()+interval '1 day'"),
    (106, "is_anonymous=true"),
])
def test_ineligible_provider_account_denied(onboard_db: Database, number: int, mutation: str) -> None:
    add_user(onboard_db, number)
    onboard_db.sql(f"UPDATE auth.users SET {mutation} WHERE id='{uid(number)}'")
    assert "ACCOUNT_UNAVAILABLE" in onboard(onboard_db, number, succeeds=False)
    assert onboard_db.sql(f"SELECT count(*) FROM app_private.account_lifecycle WHERE user_id='{uid(number)}'") == "0"


@pytest.mark.parametrize("state,number", [("deleted", 107), ("deleting", 108)])
def test_lifecycle_tombstone_never_revived(onboard_db: Database, state: str, number: int) -> None:
    add_user(onboard_db, number)
    onboard_db.sql(f"INSERT INTO app_private.account_lifecycle (user_id,state) VALUES ('{uid(number)}','{state}')")
    assert "ACCOUNT_UNAVAILABLE" in onboard(onboard_db, number, succeeds=False)
    assert onboard_db.sql(f"SELECT state FROM app_private.account_lifecycle WHERE user_id='{uid(number)}'") == state


def test_missing_provider_account_denied(onboard_db: Database) -> None:
    assert "ACCOUNT_UNAVAILABLE" in onboard(onboard_db, 999, succeeds=False)


def test_deleting_workspace_not_recreated(onboard_db: Database) -> None:
    add_user(onboard_db, 109)
    first = onboard(onboard_db, 109)
    onboard_db.sql(f"UPDATE app_private.businesses SET status='deleting' WHERE id='{first}'")
    assert "WORKSPACE_UNAVAILABLE" in onboard(onboard_db, 109, succeeds=False)
    assert onboard_db.sql(f"SELECT status FROM app_private.businesses WHERE id='{first}'") == "deleting"


@pytest.mark.parametrize("role", ["anon", "authenticated"])
def test_browser_cannot_invoke_function(onboard_db: Database, role: str) -> None:
    error = onboard_db.sql(f"BEGIN; SET LOCAL app.user_id='{uid(1)}'; "
                           "SELECT ops_private.onboard_workspace('Synthetic');",
                           user=role, succeeds=False)
    assert "permission denied" in error


@pytest.mark.parametrize("statement", [
    "SET ROLE si_onboard",
    "SELECT id FROM auth.users",
    "SELECT ops_private.provider_account_ok('00000000-0000-0000-0000-000000000001')",
    "UPDATE app_private.account_lifecycle SET state='active'",
    "INSERT INTO app_private.businesses (owner_id,name) VALUES ('00000000-0000-0000-0000-000000000001','x')",
])
def test_runtime_has_no_direct_privileges(onboard_db: Database, statement: str) -> None:
    assert "permission denied" in onboard_db.sql(statement, user="si_api", succeeds=False)


@pytest.mark.parametrize("name", ["NULL", "''", "'   '", "repeat('x',201)", "chr(10)"])
def test_invalid_name_denied(onboard_db: Database, name: str) -> None:
    error = onboard_db.sql(
        f"BEGIN; SET LOCAL app.user_id='{uid(1)}'; SELECT ops_private.onboard_workspace({name});",
        user="si_api", succeeds=False)
    assert "INVALID_WORKSPACE_NAME" in error


def test_reused_physical_session_clears_identity(onboard_db: Database) -> None:
    # One psql process, one physical DB connection, successive request transactions.
    result = onboard_db.sql(f"""
        BEGIN; SET LOCAL app.user_id='{uid(1)}';
        SELECT ops_private.onboard_workspace('Ignored'); COMMIT;
        SELECT count(*) FROM app_private.businesses;
        DO $$ BEGIN
            PERFORM ops_private.onboard_workspace('No identity');
            RAISE EXCEPTION 'Unexpected authorization';
        EXCEPTION WHEN insufficient_privilege THEN NULL; END $$;
        BEGIN; SET LOCAL app.user_id='{uid(2)}';
        SELECT ops_private.onboard_workspace('Ignored'); ROLLBACK;
        SELECT count(*) FROM app_private.businesses;
        DO $$ BEGIN
            PERFORM ops_private.onboard_workspace('No identity');
            RAISE EXCEPTION 'Unexpected authorization';
        EXCEPTION WHEN insufficient_privilege THEN NULL; END $$;
    """, user="si_api").splitlines()
    assert result == [uid(11), "0", uid(12), "0"]
