"""Generated JWT keys and real one-connection PostgreSQL pool; no external Auth."""
from collections.abc import Iterator
from dataclasses import dataclass
from time import time
from uuid import UUID

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo
from psycopg_pool import ConnectionPool

from backend.app.auth import AuthRuntime
from backend.app.main import create_app
from backend.tests.test_private_sales_db import Database, ROOT, database, uid
from backend.tests.test_workspace_onboarding import onboard_db, add_user

ISSUER = "http://localhost:54321/auth/v1"


@dataclass
class Scenario:
    client: TestClient
    runtime: AuthRuntime
    key: ec.EllipticCurvePrivateKey

    def token(self, number: int = 1, **changes: object) -> str:
        claims = {"iss": ISSUER, "aud": "authenticated", "sub": uid(number),
                  "role": "authenticated", "exp": int(time()) + 120, "nbf": int(time()) - 1}
        claims.update(changes)
        return jwt.encode(claims, self.key, algorithm="ES256", headers={"kid": "synthetic"})

    def headers(self, number: int = 1, **changes: object) -> dict[str, str]:
        return {"Authorization": "Bearer " + self.token(number, **changes)}


@pytest.fixture(scope="module")
def scenario(onboard_db: Database) -> Iterator[Scenario]:
    onboard_db.sql((ROOT / "supabase/migrations/202612130002_current_account.sql").read_text(), user="migrator")
    for number in (110, 111, 112, 113, 114):
        add_user(onboard_db, number)
    onboard_db.sql(f"UPDATE auth.users SET deleted_at=now() WHERE id='{uid(111)}';"
                   f"UPDATE auth.users SET banned_until=now()+interval '1 day' WHERE id='{uid(112)}';"
                   f"INSERT INTO app_private.account_lifecycle (user_id,state) VALUES ('{uid(113)}','deleted');")
    key = ec.generate_private_key(ec.SECP256R1())
    jwk = jwt.algorithms.ECAlgorithm.to_jwk(key.public_key(), as_dict=True)
    jwk.update(kid="synthetic", alg="ES256", use="sig")
    keys = jwt.PyJWKClient(ISSUER + "/.well-known/jwks.json")
    keys.fetch_data = lambda: {"keys": [jwk]}  # only transport stubbed; signature is real
    pool = ConnectionPool(make_conninfo(host=str(onboard_db.socket), user="si_api", dbname="postgres"),
                          min_size=1, max_size=1, open=False, timeout=5)
    runtime = AuthRuntime(ISSUER, keys, pool)
    with TestClient(create_app(auth=runtime)) as client:
        yield Scenario(client, runtime, key)


@pytest.mark.parametrize("value", [None, "Bearer invalid", "Basic invalid"])
def test_missing_malformed_token(scenario: Scenario, value: str | None) -> None:
    response = scenario.client.get("/v1/workspace", headers={} if value is None else {"Authorization": value})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("changes", [
    {"iss": "https://wrong.invalid/auth/v1"}, {"aud": "other"},
    {"exp": 1}, {"nbf": 4102444800}, {"sub": "not-a-uuid"}, {"role": "service_role"},
])
def test_bad_claims(scenario: Scenario, changes: dict[str, object]) -> None:
    assert scenario.client.get("/v1/workspace", headers=scenario.headers(**changes)).status_code == 401


def test_wrong_algorithm_and_forgery(scenario: Scenario) -> None:
    claims = {"sub": uid(1), "iss": ISSUER, "aud": "authenticated", "role": "authenticated",
              "exp": int(time()) + 60, "nbf": int(time()) - 1}
    for key, alg in [(None, "none"), ("x" * 32, "HS256"), (ec.generate_private_key(ec.SECP256R1()), "ES256")]:
        token = jwt.encode(claims, key, algorithm=alg, headers={"kid": "synthetic"})
        assert scenario.client.get("/v1/workspace", headers={"Authorization": "Bearer " + token}).status_code == 401


@pytest.mark.parametrize("number", [111, 112, 113, 999])
def test_current_account_denial(scenario: Scenario, number: int) -> None:
    headers = scenario.headers(number)
    assert scenario.client.get("/v1/workspace", headers=headers).status_code == 403
    assert scenario.client.post("/v1/workspace/onboard", headers=headers, json={"name": "Synthetic"}).status_code == 403


def test_owner_onboarding_and_untrusted_ids(scenario: Scenario) -> None:
    headers = scenario.headers(110)
    assert scenario.client.get("/v1/workspace", headers=headers).status_code == 404
    first = scenario.client.post("/v1/workspace/onboard", headers=headers, json={"name": "Synthetic"})
    assert first.status_code == 200
    assert scenario.client.post("/v1/workspace/onboard", headers=headers, json={"name": "Other"}).json() == first.json()
    assert scenario.client.post("/v1/workspace/onboard", headers=headers, json={"name": "X", "owner_id": uid(2)}).status_code == 422
    assert scenario.client.get("/v1/workspace?owner_id=" + uid(2), headers={**headers, "X-User-ID": uid(2)}).json() == first.json()
    assert first.json()["workspace_id"] != uid(12)


def test_same_pooled_connection_clears_identity_and_rolls_back(scenario: Scenario) -> None:
    pids = []
    for number in (1, 2):
        actor = scenario.runtime.verify(scenario.token(number))
        with scenario.runtime.transaction(actor) as conn:
            pids.append(conn.info.backend_pid)
            rows = conn.execute("SELECT business_id FROM app_private.sales").fetchall()
            assert rows == [(UUID(uid(number + 10)),)]
        with scenario.runtime.pool.connection() as conn:
            assert conn.execute("SELECT count(*) FROM app_private.sales").fetchone() == (0,)
    with pytest.raises(RuntimeError):
        with scenario.runtime.transaction(scenario.runtime.verify(scenario.token(114))) as conn:
            pids.append(conn.info.backend_pid)
            assert conn.execute("SELECT ops_private.onboard_workspace(%s)", ("Rolled back",)).fetchone()[0] is not None
            raise RuntimeError("synthetic rollback")
    with scenario.runtime.pool.connection() as conn:
        pids.append(conn.info.backend_pid)
        assert conn.execute("SELECT nullif(current_setting('app.user_id',true),'')").fetchone() == (None,)
    assert len(set(pids)) == 1
    assert scenario.client.get("/v1/workspace", headers=scenario.headers(114)).status_code == 404
