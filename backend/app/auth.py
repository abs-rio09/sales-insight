"""Verified Supabase identity and one transaction per authenticated operation."""
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
import os
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
import jwt
from psycopg import Connection, Error, errors
from psycopg_pool import ConnectionPool, PoolTimeout
from pydantic import BaseModel, ConfigDict, Field

ALGORITHMS = ("ES256", "RS256")
router = APIRouter(prefix="/v1")


def unauthorized() -> HTTPException:
    return HTTPException(401, headers={"WWW-Authenticate": "Bearer"})


@dataclass(frozen=True)
class AuthRuntime:
    issuer: str
    keys: jwt.PyJWKClient
    pool: ConnectionPool

    def verify(self, token: str) -> UUID:
        try:
            if not 1 <= len(token) <= 8192:
                raise ValueError("token length")
            header = jwt.get_unverified_header(token)
            algorithm, kid = header.get("alg"), header.get("kid")
            if algorithm not in ALGORITHMS or not isinstance(kid, str) or not 1 <= len(kid) <= 256:
                raise ValueError("signing key")
            key = self.keys.get_signing_key_from_jwt(token)
            if key.algorithm_name != algorithm:
                raise ValueError("algorithm mismatch")
            claims = jwt.decode(token, key, algorithms=[algorithm], issuer=self.issuer,
                                audience="authenticated",
                                options={"require": ["iss", "aud", "exp", "sub"], "verify_nbf": True})
            # Supabase may omit nbf; when supplied it must be valid.
            if (type(claims["exp"]) is not int or
                ("nbf" in claims and type(claims["nbf"]) is not int) or
                claims.get("role") != "authenticated"):
                raise ValueError("claims")
            actor = UUID(claims["sub"])
            if str(actor) != claims["sub"]:
                raise ValueError("subject")
            return actor
        except jwt.PyJWKClientConnectionError:
            raise HTTPException(503) from None
        except (jwt.PyJWTError, TypeError, ValueError, AttributeError, OverflowError):
            raise unauthorized() from None

    @contextmanager
    def transaction(self, actor: UUID) -> Iterator[Connection]:
        try:
            with self.pool.connection() as conn, conn.transaction():
                role = conn.execute(
                    "SELECT current_user='si_api' AND session_user='si_api' "
                    "AND NOT rolsuper AND NOT rolbypassrls FROM pg_roles WHERE rolname=current_user"
                ).fetchone()
                if role != (True,):
                    raise HTTPException(503)
                if conn.execute("SELECT nullif(current_setting('app.user_id', true),'')").fetchone() != (None,):
                    raise HTTPException(503)
                if conn.execute("SELECT ops_private.account_eligible(%s)", (actor,)).fetchone() != (True,):
                    raise HTTPException(403)
                conn.execute("SELECT set_config('app.user_id', %s, true)", (str(actor),))
                yield conn
        except errors.InsufficientPrivilege:
            raise HTTPException(403) from None
        except errors.InvalidParameterValue:
            raise HTTPException(422) from None
        except (Error, PoolTimeout):
            raise HTTPException(503) from None


def runtime_from_env() -> AuthRuntime | None:
    issuer, dsn = os.getenv("SI_AUTH_ISSUER"), os.getenv("SI_DATABASE_DSN")
    if issuer is None and dsn is None:
        return None
    if not issuer or not dsn:
        raise ValueError("Configure both authentication settings")
    url = urlsplit(issuer)
    if (not url.hostname or url.path != "/auth/v1" or url.query or url.fragment
        or url.username or url.password or not (url.scheme == "https" or
        (url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1"}))):
        raise ValueError("Invalid authentication issuer")
    keys = jwt.PyJWKClient(issuer + "/.well-known/jwks.json", timeout=3, lifespan=300)
    pool = ConnectionPool(dsn, min_size=1, max_size=4, timeout=5, open=False,
                          kwargs={"connect_timeout": 3, "options": "-c statement_timeout=5000 -c lock_timeout=3000"})
    return AuthRuntime(issuer, keys, pool)


def verified_identity(request: Request) -> tuple[AuthRuntime, UUID]:
    values = request.headers.getlist("authorization")
    if len(values) != 1 or not values[0].startswith("Bearer "):
        raise unauthorized()
    runtime = request.app.state.auth
    if runtime is None:
        raise HTTPException(503)
    return runtime, runtime.verify(values[0][7:])


class WorkspaceName(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200)


@router.post("/workspace/onboard")
def onboard_workspace(body: WorkspaceName, identity: tuple[AuthRuntime, UUID] = Depends(verified_identity)) -> dict[str, str]:
    runtime, actor = identity
    with runtime.transaction(actor) as conn:
        row = conn.execute("SELECT ops_private.onboard_workspace(%s)", (body.name,)).fetchone()
        if not row or row[0] is None:
            raise HTTPException(503)
        result = {"workspace_id": str(row[0])}
    return result


@router.get("/workspace")
def get_workspace(identity: tuple[AuthRuntime, UUID] = Depends(verified_identity)) -> dict[str, str]:
    runtime, actor = identity
    with runtime.transaction(actor) as conn:
        row = conn.execute("SELECT ops_private.current_workspace()").fetchone()
        if not row or row[0] is None:
            raise HTTPException(404)
        result = {"workspace_id": str(row[0])}
    return result
