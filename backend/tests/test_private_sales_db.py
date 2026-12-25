"""Real disposable PostgreSQL integration; no DSN, downloads or test skips."""
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import threading

import pytest

ROOT = Path(__file__).resolve().parents[2]
TABLES = ("account_lifecycle", "businesses", "imports", "orders", "sales")


def uid(number: int) -> str:
    return f"00000000-0000-0000-0000-{number:012d}"


@dataclass(frozen=True)
class Database:
    binaries: Path
    socket: Path

    def sql(self, text: str, *, succeeds: bool = True, user: str = "postgres") -> str:
        env = {key: value for key, value in os.environ.items() if not key.startswith("PG")}
        env["PGCONNECT_TIMEOUT"] = "3"
        result = subprocess.run(
            [str(self.binaries / "psql"), "-X", "-qAt", "-v", "ON_ERROR_STOP=1",
             "-h", str(self.socket), "-U", user, "-d", "postgres"],
            input=text, text=True, capture_output=True, timeout=20, check=False, env=env,
        )
        if succeeds:
            assert result.returncode == 0, result.stderr
            return result.stdout.strip()
        assert result.returncode != 0, "Expected database rejection"
        return result.stderr

    def as_owner(self, text: str, number: int = 1) -> str:
        # Synthetic constants; production identity must come from verified JWT.
        return self.sql(f"BEGIN; SET LOCAL app.user_id='{uid(number)}'; {text}; ROLLBACK;", user="si_api")


@pytest.fixture(scope="module")
def database() -> Iterator[Database]:
    candidates = sorted(Path("/usr/lib/postgresql").glob("*/bin"),
                        key=lambda path: int(path.parent.name), reverse=True)
    if shutil.which("pg_config"):
        found = subprocess.run(["pg_config", "--bindir"], capture_output=True,
                               text=True, check=True, timeout=5).stdout.strip()
        candidates.append(Path(found))
    binaries = next((p for p in candidates if all((p / name).is_file()
                     for name in ("initdb", "pg_ctl", "psql"))), None)
    assert binaries is not None, "PostgreSQL binaries required: integration tests never skip"
    assert os.geteuid() != 0, "Run disposable PostgreSQL as an unprivileged user"
    with tempfile.TemporaryDirectory(prefix="si-pg-") as folder:
        base, cluster = Path(folder), Path(folder) / "cluster"
        subprocess.run([str(binaries / "initdb"), "-D", str(cluster), "-U", "postgres",
                        "--auth-local=trust", "--auth-host=reject", "--encoding=UTF8", "--no-locale"],
                       capture_output=True, text=True, check=True, timeout=30)
        db = Database(binaries, base)
        try:
            subprocess.run([str(binaries / "pg_ctl"), "-D", str(cluster), "-l", str(base / "postgres.log"),
                            "-o", f"-F -c listen_addresses='' -k {base}", "-w", "start"],
                           capture_output=True, text=True, check=True, timeout=30)
            # Provider objects are stubbed ONLY here. LOGIN permits testing each
            # real session_user, not superuser SET ROLE (which can re-escalate).
            db.sql("CREATE ROLE anon LOGIN; CREATE ROLE authenticated LOGIN; CREATE SCHEMA auth; "
                   "CREATE TABLE auth.users (id uuid PRIMARY KEY); "
                   # Like Supabase: the migration role is not a superuser, cannot grant auth
                   # access onwards, and auth.users has RLS enabled without any policy.
                   "ALTER TABLE auth.users ENABLE ROW LEVEL SECURITY; "
                   "CREATE ROLE migrator LOGIN NOSUPERUSER CREATEROLE BYPASSRLS; "
                   "GRANT CREATE ON DATABASE postgres TO migrator; "
                   "GRANT USAGE ON SCHEMA auth TO migrator; GRANT ALL ON auth.users TO migrator;")
            db.sql((ROOT / "supabase/migrations/202612120001_private_sales.sql").read_text(), user="migrator")
            for n in (1, 2):
                db.sql(f"""
                    INSERT INTO auth.users VALUES ('{uid(n)}');
                    INSERT INTO app_private.account_lifecycle (user_id) VALUES ('{uid(n)}');
                    INSERT INTO app_private.businesses (id,owner_id,name) VALUES ('{uid(n+10)}','{uid(n)}','Synthetic');
                    INSERT INTO app_private.imports (id,business_id,kind,content_hash,status,row_count)
                        VALUES ('{uid(n+20)}','{uid(n+10)}','sales','{n:064x}','committed',1);
                    INSERT INTO app_private.orders VALUES ('{uid(n+10)}','001','2026-01-01',NULL);
                    INSERT INTO app_private.sales (business_id,import_id,order_id,line_id,reported_order_date,
                        product_name,product_key,quantity,unit_price,discount_amount)
                        VALUES ('{uid(n+10)}','{uid(n+20)}','001','001','2026-01-01','Synthetic','name:synthetic',2,10.01,0.02);
                    INSERT INTO stage_private.staged_sales SELECT s.*,1,s.created_at+interval '24 hours'
                        FROM app_private.sales s WHERE business_id='{uid(n+10)}';
                """)
            yield db
        finally:
            stopped = subprocess.run([str(binaries / "pg_ctl"), "-D", str(cluster), "-m", "immediate", "-w", "stop"],
                                     capture_output=True, text=True, timeout=15, check=False)
            if stopped.returncode and (cluster / "postmaster.pid").exists():
                pytest.fail("Disposable PostgreSQL did not stop")


@pytest.mark.parametrize("table", [f"app_private.{t}" for t in TABLES] + ["stage_private.staged_sales"])
def test_cross_tenant_reads(database: Database, table: str) -> None:
    assert database.as_owner(f"SELECT count(*) FROM {table}") == "1"
    assert database.as_owner(f"SELECT count(*) FROM {table}", 2) == "1"
    assert database.as_owner(f"SELECT count(*) FROM {table}", 999) == "0"
    assert database.sql(f"SELECT count(*) FROM {table}", user="si_api") == "0"


@pytest.mark.parametrize("role", ["anon", "authenticated"])
def test_browser_cannot_access_domain_even_with_identity(database: Database, role: str) -> None:
    error = database.sql(f"SET app.user_id='{uid(1)}'; SELECT * FROM app_private.sales", succeeds=False, user=role)
    assert "permission denied" in error


def test_guessed_tenant_and_lifecycle_denied(database: Database) -> None:
    assert database.as_owner(f"SELECT count(*) FROM app_private.sales WHERE business_id='{uid(12)}'") == "0"
    for table, field, key in (("account_lifecycle", "state", f"user_id='{uid(1)}'"),
                              ("businesses", "status", f"id='{uid(11)}'")):
        assert database.sql(f"BEGIN; UPDATE app_private.{table} SET {field}='deleting' WHERE {key}; "
                            f"SET LOCAL ROLE si_api; SET LOCAL app.user_id='{uid(1)}'; "
                            "SELECT count(*) FROM app_private.sales; ROLLBACK") == "0"


def test_transaction_identity_commit_rollback_and_invalid(database: Database) -> None:
    result = database.sql(f"""
        BEGIN; SELECT set_config('app.user_id','{uid(1)}',true); SELECT count(*) FROM app_private.sales; COMMIT;
        SELECT count(*) FROM app_private.sales;
        BEGIN; SELECT set_config('app.user_id','{uid(2)}',true); SELECT count(*) FROM app_private.sales; ROLLBACK;
        SELECT count(*) FROM app_private.sales;
        BEGIN; SET LOCAL app.user_id='not-a-uuid'; SELECT count(*) FROM app_private.sales; ROLLBACK;
    """, user="si_api").splitlines()
    assert result == [uid(1), "1", "0", uid(2), "1", "0", "0"]


@pytest.mark.parametrize("statement", [
    "UPDATE app_private.businesses SET owner_id='00000000-0000-0000-0000-000000000002'",
    "DELETE FROM app_private.sales", "TRUNCATE app_private.sales",
    "INSERT INTO app_private.account_lifecycle (user_id) VALUES ('00000000-0000-0000-0000-000000000003')",
    "SET ROLE si_owner",
])
def test_runtime_cannot_mutate_or_escalate(database: Database, statement: str) -> None:
    assert "permission denied" in database.sql(statement, succeeds=False, user="si_api")


def test_owner_forced_rls_and_runtime_role(database: Database) -> None:
    assert database.sql("SET ROLE si_owner; SELECT count(*) FROM app_private.businesses") == "0"
    assert database.sql("SELECT rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb FROM pg_roles WHERE rolname='si_api'") == "f"
    assert database.sql("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                        "WHERE n.nspname IN ('app_private','stage_private') AND c.relkind='r' "
                        "AND c.relrowsecurity AND c.relforcerowsecurity") == "6"


def test_cross_tenant_foreign_key_and_exact_money(database: Database) -> None:
    assert "foreign key constraint" in database.sql(
        f"UPDATE app_private.sales SET import_id='{uid(22)}' WHERE business_id='{uid(11)}'", succeeds=False)
    for price in ("-1", "0.001", "1000000001", "'NaN'", "'Infinity'"):
        assert "check constraint" in database.sql(f"UPDATE app_private.sales SET unit_price={price}", succeeds=False)
    assert "check constraint" in database.sql("UPDATE app_private.sales SET discount_amount=100", succeeds=False)
    assert database.as_owner("SELECT sum(quantity*unit_price-discount_amount) FROM app_private.sales") == "20.00"


def test_duplicate_workspace_race(database: Database) -> None:
    database.sql(f"INSERT INTO auth.users VALUES ('{uid(3)}')")
    barrier = threading.Barrier(2)

    def insert(number: int) -> str:
        barrier.wait(timeout=5)
        return database.sql(f"INSERT INTO app_private.businesses (id,owner_id,name) VALUES "
                            f"('{uid(number)}','{uid(3)}','Race') ON CONFLICT (owner_id) DO NOTHING RETURNING id")

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(insert, (13, 14)))
    assert sum(bool(value) for value in results) == 1
    assert database.sql(f"SELECT count(*) FROM app_private.businesses WHERE owner_id='{uid(3)}'") == "1"


def test_future_objects_not_public(database: Database) -> None:
    result = database.sql("""BEGIN; SET LOCAL ROLE si_owner;
        CREATE TABLE app_private.future_private (value integer);
        CREATE FUNCTION app_private.future_private_fn() RETURNS integer LANGUAGE sql AS 'SELECT 1';
        SELECT has_table_privilege('anon','app_private.future_private','SELECT'),
               has_function_privilege('authenticated','app_private.future_private_fn()','EXECUTE');
        ROLLBACK;""")
    assert result == "f|f"


def test_expired_stage_hidden(database: Database) -> None:
    result = database.sql(f"BEGIN; UPDATE stage_private.staged_sales SET "
                          "created_at=now()-interval '2 days', expires_at=now()-interval '1 day'; "
                          f"SET LOCAL ROLE si_api; SET LOCAL app.user_id='{uid(1)}'; "
                          "SELECT count(*) FROM stage_private.staged_sales; ROLLBACK")
    assert result == "0"
