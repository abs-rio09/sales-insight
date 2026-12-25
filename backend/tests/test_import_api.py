"""Upload API over real JWT verification, one pooled connection and real PostgreSQL."""
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
import itertools
import tempfile

from httpx2 import Response
import pytest

from backend.app import import_api
from backend.app.sales_import import MAX_FILE_BYTES
from backend.tests.test_private_sales_db import Database, ROOT, database, uid
from backend.tests.test_verified_auth import Scenario, scenario
from backend.tests.test_workspace_onboarding import add_user, onboard_db

DATA = ROOT / "data"
HEADER = "order_id,line_id,order_date,order_time,product_name,sku,quantity,unit_price,discount_amount\n"
_numbers = itertools.count(1000)


@pytest.fixture(scope="module")
def api(scenario: Scenario, onboard_db: Database) -> Iterator[Scenario]:
    for name in ("202612250001_sales_import_staging.sql", "202612250002_sales_import_lifecycle.sql"):
        onboard_db.sql((ROOT / "supabase/migrations" / name).read_text(), user="migrator")
    yield scenario


@pytest.fixture
def owner(api: Scenario, onboard_db: Database) -> int:
    """A fresh onboarded owner, so quotas and data never leak between tests."""
    number = next(_numbers)
    add_user(onboard_db, number)
    assert api.client.post("/v1/workspace/onboard", headers=api.headers(number),
                           json={"name": "Synthetic"}).status_code == 200
    return number


def csv(*rows: str) -> bytes:
    return (HEADER + "\n".join(rows) + "\n").encode()


def line(order: str = "O1", item: str = "L1", day: str = "2026-11-01", clock: str = "", price: str = "10.50") -> str:
    return f"{order},{item},{day},{clock},Cap,,2,{price},1.00"


def upload(api: Scenario, number: int, data: bytes, name: str = "sales.csv") -> Response:
    return api.client.post("/v1/imports/sales/validate", headers=api.headers(number),
                           files={"file": (name, data, "text/csv")})


def code(response: Response) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]


def test_fixture_is_staged_with_preview_and_nothing_committed(api: Scenario, owner: int, onboard_db: Database) -> None:
    response = upload(api, owner, (DATA / "sales.csv").read_bytes(), "C:\\shop\\নভেম্বর.csv")
    assert response.status_code == 201, response.text
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert (body["status"], body["row_count"], body["net_revenue_bdt"]) == ("validated", 500, "526180.00")
    assert (body["filename"], body["first_date"], body["last_date"]) == ("নভেম্বর.csv", "2026-10-01", "2026-11-30")
    assert len(body["preview"]) == import_api.PREVIEW_ROWS and body["preview"][0]["row"] == 2
    assert body["transformations"]["lines_without_time"] > 0
    assert onboard_db.as_owner("SELECT count(*) FROM app_private.sales", owner) == "0"
    assert onboard_db.as_owner("SELECT count(*) FROM stage_private.staged_sales", owner) == "500"
    again = api.client.get("/v1/imports/" + body["import_id"], headers=api.headers(owner)).json()
    assert again["preview"] == body["preview"]
    # Same content reuses the live stage instead of duplicating it.
    assert upload(api, owner, (DATA / "sales.csv").read_bytes()).json()["import_id"] == body["import_id"]


def test_invalid_rows_reject_whole_file_without_persisting(api: Scenario, owner: int, onboard_db: Database) -> None:
    response = upload(api, owner, csv(line(), line(item="PRIVATE", day="bad")))
    assert code(response) == (422, "CSV_INVALID")
    assert response.json()["error"]["details"] == [{"row": 3, "field": "order_date", "code": "INVALID_DATE"}]
    assert "PRIVATE" not in response.text
    assert onboard_db.as_owner("SELECT count(*) FROM app_private.imports", owner) == "0"


def test_tenants_cannot_see_each_other(api: Scenario, owner: int, onboard_db: Database) -> None:
    body = upload(api, owner, csv(line())).json()
    path = "/v1/imports/" + body["import_id"]
    assert api.client.get(path, headers=api.headers(1)).status_code == 404
    assert api.client.get(path).status_code == 401
    assert onboard_db.as_owner(f"SELECT count(*) FROM stage_private.staged_sales WHERE import_id='{body['import_id']}'", 2) == "0"
    assert upload(api, 999, csv(line())).status_code == 403


def test_no_workspace_is_denied(api: Scenario, onboard_db: Database) -> None:
    number = next(_numbers)
    add_user(onboard_db, number)
    assert upload(api, number, csv(line())).status_code == 403


@pytest.mark.parametrize("kwargs", [
    {"content": b"x", "headers": {"Content-Type": "text/csv"}},
    {"files": {"other": ("a.csv", b"x")}},
    {"files": [("file", ("a.csv", b"x")), ("file", ("b.csv", b"x"))]},
    {"files": {"file": ("a.csv", b"x")}, "data": {"business_id": uid(11)}},
    {"content": b"garbage", "headers": {"Content-Type": "multipart/form-data"}},
    {"content": b"garbage", "headers": {"Content-Type": "multipart/form-data; boundary=x", "Content-Encoding": "gzip"}},
])
def test_malformed_requests(api: Scenario, owner: int, kwargs: dict[str, object]) -> None:
    headers = {**api.headers(owner), **kwargs.pop("headers", {})}
    assert code(api.client.post("/v1/imports/sales/validate", headers=headers, **kwargs)) == (400, "INVALID_UPLOAD")


def test_size_limit_declared_and_streamed(api: Scenario, owner: int) -> None:
    assert code(upload(api, owner, b"x" * (MAX_FILE_BYTES + 1))) == (413, "PAYLOAD_TOO_LARGE")
    prefix = b'--x\r\nContent-Disposition: form-data; name="file"; filename="a.csv"\r\n\r\n'
    sent = 0

    def endless() -> Iterator[bytes]:  # chunked: no Content-Length to trust
        nonlocal sent
        yield prefix
        while sent < 4 * MAX_FILE_BYTES:
            sent += 1 << 16
            yield b"x" * (1 << 16)

    response = api.client.post("/v1/imports/sales/validate", content=endless(), headers={
        **api.headers(owner), "Content-Type": "multipart/form-data; boundary=x"})
    assert code(response) == (413, "PAYLOAD_TOO_LARGE")


def test_upload_bytes_never_reach_disk(api: Scenario, owner: int, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(_: object) -> None:
        raise AssertionError("upload spilled to a temporary file")
    monkeypatch.setattr(tempfile.SpooledTemporaryFile, "rollover", fail)
    assert upload(api, owner, csv(*[line(f"O{n}", f"L{n}") for n in range(10_000)]) + b"\n" * 2_000_000).status_code == 422
    assert upload(api, owner, csv(*[line(f"O{n}", f"L{n}") for n in range(10_000)])).status_code == 201


def test_daily_quota_counts_failed_attempts_and_is_atomic(api: Scenario, owner: int, onboard_db: Database) -> None:
    call = f"BEGIN; SET LOCAL app.user_id='{uid(owner)}'; SELECT ops_private.admit_sales_import()->>'status'; COMMIT;"
    assert upload(api, owner, b"bad").status_code == 422
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: onboard_db.sql(call, user="si_api"), range(24)))
    assert (results.count("OK"), results.count("QUOTA_EXCEEDED")) == (19, 5)
    assert code(upload(api, owner, csv(line()))) == (429, "QUOTA_EXCEEDED")


def test_live_stage_limit_and_expiry(api: Scenario, owner: int, onboard_db: Database) -> None:
    for number in range(3):
        last = upload(api, owner, csv(line(price=f"{number + 1}.00")))
        assert last.status_code == 201
    assert code(upload(api, owner, csv(line(price="9.00")))) == (409, "STAGE_LIMIT")
    onboard_db.sql("UPDATE app_private.imports SET created_at=now()-interval '2 days', "
                   f"expires_at=now()-interval '1 day' WHERE id='{last.json()['import_id']}'")
    assert api.client.get("/v1/imports/" + last.json()["import_id"], headers=api.headers(owner)).json()["status"] == "expired"
    assert upload(api, owner, csv(line(price="9.00"))).status_code == 201
    assert onboard_db.sql(f"SELECT count(*) FROM stage_private.staged_sales WHERE import_id='{last.json()['import_id']}'") == "0"


def test_conflicts_with_committed_sales(api: Scenario, onboard_db: Database) -> None:
    # Tenant 1 owns committed order 001 / line 001 dated 2026-01-01 from the base fixture.
    response = upload(api, 1, csv(line("001", "001", "2026-01-02"), line("001", "002", "2026-01-02")))
    assert code(response) == (409, "CONFLICT")
    assert response.json()["error"]["details"] == [
        {"row": 2, "field": "line_id", "code": "LINE_ALREADY_IMPORTED"},
        {"row": 2, "field": "order_id", "code": "ORDER_CONFLICT"},
        {"row": 3, "field": "order_id", "code": "ORDER_CONFLICT"}]
    assert onboard_db.as_owner("SELECT count(*) FROM app_private.imports") == "1"  # nothing left behind
    assert upload(api, 1, csv(line("001", "003", "2026-01-01"))).status_code == 201


def test_busy_server_does_not_consume_quota(api: Scenario, owner: int, onboard_db: Database) -> None:
    held = [import_api._slots.acquire(blocking=False) for _ in range(import_api.MAX_CONCURRENT_UPLOADS)]
    try:
        assert all(held)
        response = upload(api, owner, csv(line()))
        assert code(response) == (503, "BUSY") and response.headers["retry-after"] == "5"
    finally:
        for _ in held:
            import_api._slots.release()
    assert onboard_db.sql("SELECT count(*) FROM ops_private.import_admissions a JOIN app_private.businesses b "
                          f"ON b.id=a.business_id WHERE b.owner_id='{uid(owner)}'") == "0"
    assert upload(api, owner, csv(line())).status_code == 201


@pytest.mark.parametrize("statement", [
    "SELECT ops_private.lock_workspace()", "SELECT ops_private.expire_own_stages(gen_random_uuid())",
    "SELECT ops_private.stage_conflicts(gen_random_uuid(),gen_random_uuid())",
    "SELECT * FROM ops_private.import_admissions", "SET ROLE si_import",
    "INSERT INTO stage_private.staged_sales SELECT * FROM stage_private.staged_sales",
])
def test_runtime_role_cannot_bypass_operations(api: Scenario, onboard_db: Database, statement: str) -> None:
    assert "permission denied" in onboard_db.sql(statement, user="si_api", succeeds=False)


@pytest.mark.parametrize("role", ["anon", "authenticated"])
def test_browser_roles_cannot_call_import_functions(api: Scenario, onboard_db: Database, role: str) -> None:
    for call in ("admit_sales_import()", "stage_sales_import('x','x','[]')"):
        assert "permission denied" in onboard_db.sql(
            f"SET app.user_id='{uid(1)}'; SELECT ops_private.{call}", user=role, succeeds=False)


@pytest.mark.parametrize("name,expected", [
    (None, "upload.csv"), ("../../etc/passwd", "passwd"), ("a\r\nb\u202e.csv", "ab.csv"),
    ("x" * 300, "x" * 120), ("  ", "upload.csv"),
])
def test_filename_is_display_metadata_only(name: str | None, expected: str) -> None:
    assert import_api.safe_filename(name) == expected


def commit(api: Scenario, number: int, body: dict[str, object]) -> Response:
    return api.client.post(f"/v1/imports/{body['import_id']}/commit", headers=api.headers(number),
                           json={"content_hash": body["content_hash"]})


def counts(db: Database, number: int) -> str:
    return db.as_owner("SELECT (SELECT count(*) FROM app_private.sales), (SELECT count(*) FROM app_private.orders), "
                       "(SELECT count(*) FROM stage_private.staged_sales)", number)


def test_fixture_commits_exactly_once_and_deletes_completely(api: Scenario, owner: int, onboard_db: Database) -> None:
    data = (DATA / "sales.csv").read_bytes()
    body = upload(api, owner, data).json()
    first = commit(api, owner, body)
    assert (first.status_code, first.json()["status"], first.json()["preview"]) == (200, "committed", [])
    assert commit(api, owner, body).json() == first.json()
    assert counts(onboard_db, owner) == "500|400|0"
    assert onboard_db.as_owner("SELECT sum(quantity*unit_price-discount_amount) FROM app_private.sales", owner) == "526180.00"
    assert code(upload(api, owner, data)) == (409, "ALREADY_IMPORTED")
    assert code(upload(api, owner, (DATA / "invalid/overlap_existing.csv").read_bytes())) == (409, "CONFLICT")
    listed = api.client.get("/v1/imports", headers=api.headers(owner)).json()
    assert [item["import_id"] for item in listed["items"]] == [body["import_id"]] and not listed["has_more"]
    path = "/v1/imports/" + body["import_id"]
    assert api.client.delete(path, headers=api.headers(1)).status_code == 404
    for _ in range(2):  # idempotent
        assert api.client.delete(path, headers=api.headers(owner)).status_code == 204
    assert counts(onboard_db, owner) == "0|0|0"
    assert onboard_db.as_owner("SELECT filename, net_bdt IS NULL FROM app_private.imports", owner) == "deleted|t"
    assert commit(api, owner, body).status_code == 404
    assert api.client.get(path, headers=api.headers(owner)).status_code == 404
    assert commit(api, owner, upload(api, owner, data).json()).status_code == 200  # may be imported again


def test_commit_checks_owner_hash_and_expiry(api: Scenario, owner: int, onboard_db: Database) -> None:
    body = upload(api, owner, csv(line())).json()
    assert commit(api, 1, body).status_code == 404
    assert code(commit(api, owner, {**body, "content_hash": "0" * 64})) == (409, "HASH_MISMATCH")
    assert commit(api, owner, {**body, "content_hash": "x"}).status_code == 422
    onboard_db.sql("UPDATE app_private.imports SET created_at=now()-interval '2 days', "
                   f"expires_at=now()-interval '1 day' WHERE id='{body['import_id']}'")
    assert code(commit(api, owner, body)) == (410, "EXPIRED")
    assert counts(onboard_db, owner).startswith("0|0|")


def test_two_stages_with_the_same_line_cannot_both_commit(api: Scenario, owner: int, onboard_db: Database) -> None:
    bodies = [upload(api, owner, csv(line(price=price))).json() for price in ("5.00", "6.00")]

    def confirm(body: dict[str, object]) -> str:
        return onboard_db.sql(f"BEGIN; SET LOCAL app.user_id='{uid(owner)}'; SELECT ops_private.commit_sales_import("
                              f"'{body['import_id']}','{body['content_hash']}')->>'status'; COMMIT;", user="si_api")
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(confirm, bodies)) == ["CONFLICT", "OK"]
    assert counts(onboard_db, owner) == "1|1|1"


def test_concurrent_commit_and_delete_leave_no_orphans(api: Scenario, owner: int, onboard_db: Database) -> None:
    body = upload(api, owner, csv(*[line(f"O{n}", f"L{n}") for n in range(50)])).json()
    calls = [f"commit_sales_import('{body['import_id']}','{body['content_hash']}')",
             f"delete_sales_import('{body['import_id']}')"] * 3
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lambda call: onboard_db.sql(
            f"BEGIN; SET LOCAL app.user_id='{uid(owner)}'; SELECT ops_private.{call}->>'status'; COMMIT;",
            user="si_api"), calls))
    assert set(results) <= {"OK", "NOT_FOUND"}
    assert counts(onboard_db, owner) == "0|0|0"


def test_order_time_is_filled_then_recomputed_on_delete(api: Scenario, owner: int, onboard_db: Database) -> None:
    order_time = "SELECT coalesce(order_time::text,'none') FROM app_private.orders"
    untimed = upload(api, owner, csv(line(item="L1"))).json()
    assert commit(api, owner, untimed).status_code == 200
    timed = upload(api, owner, csv(line(item="L2", clock="14:30"))).json()
    assert commit(api, owner, timed).status_code == 200
    assert onboard_db.as_owner(order_time, owner) == "14:30:00"
    assert code(upload(api, owner, csv(line(item="L3", clock="15:00")))) == (409, "CONFLICT")
    assert api.client.delete("/v1/imports/" + timed["import_id"], headers=api.headers(owner)).status_code == 204
    assert onboard_db.as_owner(order_time, owner) == "none"
    assert counts(onboard_db, owner) == "1|1|0"


def test_history_is_paginated(api: Scenario, owner: int) -> None:
    for number in range(3):
        assert commit(api, owner, upload(api, owner, csv(line(f"O{number}", f"L{number}"))).json()).status_code == 200
    pages = [api.client.get(f"/v1/imports?limit=2&offset={offset}", headers=api.headers(owner)).json() for offset in (0, 2)]
    assert [(len(page["items"]), page["has_more"]) for page in pages] == [(2, True), (1, False)]
    assert api.client.get("/v1/imports?limit=101", headers=api.headers(owner)).status_code == 422


def test_sweeper_removes_only_expired_unconfirmed_stages(api: Scenario, owner: int, onboard_db: Database) -> None:
    kept = upload(api, owner, csv(line(price="1.00"))).json()
    done = upload(api, owner, csv(line("O2", "L2"))).json()
    assert commit(api, owner, done).status_code == 200
    expired = upload(api, owner, csv(line(price="3.00"))).json()
    onboard_db.sql("UPDATE app_private.imports SET created_at=now()-interval '2 days', expires_at=now()-interval '1 day' "
                   f"WHERE id IN ('{expired['import_id']}','{done['import_id']}')")
    sweep = "SELECT ops_private.sweep_expired_stages()"
    assert int(onboard_db.sql(sweep, user="si_cleanup")) >= 1
    assert onboard_db.sql(sweep, user="si_cleanup") == "0"
    assert onboard_db.sql("SELECT string_agg(status, ',' ORDER BY status) FROM app_private.imports WHERE id IN "
                          f"('{kept['import_id']}','{done['import_id']}','{expired['import_id']}')") == "committed,failed,validated"
    assert counts(onboard_db, owner) == "1|1|1"
    assert "permission denied" in onboard_db.sql(sweep, user="si_api", succeeds=False)
    assert "permission denied" in onboard_db.sql("SELECT * FROM app_private.imports", user="si_cleanup", succeeds=False)


def test_maximum_file_commits_within_the_statement_timeout(api: Scenario, owner: int, onboard_db: Database) -> None:
    body = upload(api, owner, csv(*[line(f"O{n // 2}", f"L{n}") for n in range(10_000)])).json()
    assert commit(api, owner, body).status_code == 200
    assert counts(onboard_db, owner) == "10000|5000|0"
