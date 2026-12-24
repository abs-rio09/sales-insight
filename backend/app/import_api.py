"""Authenticated sales CSV validation, confirmation, history and deletion (SI-06/07)."""
import asyncio
from collections.abc import AsyncGenerator
from dataclasses import asdict
import json
import threading
import unicodedata
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from psycopg import Connection
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from backend.app.auth import AuthRuntime, verified_identity
from backend.app.http_boundary import ApiError
from backend.app.sales_import import MAX_FILE_BYTES, ParsedImport, SalesImportError, parse_sales_csv

MAX_BODY_BYTES = MAX_FILE_BYTES + 16 * 1024  # multipart framing only
UPLOAD_TIMEOUT_SECONDS = 60
MAX_CONCURRENT_UPLOADS = 2  # per process: bounds parse memory and CPU
PREVIEW_ROWS = 20
Identity = tuple[AuthRuntime, UUID]
router = APIRouter(prefix="/v1/imports")
_slots = threading.BoundedSemaphore(MAX_CONCURRENT_UPLOADS)

# Expected database outcomes. No message contains uploaded text.
OUTCOMES = {
    "QUOTA_EXCEEDED": (429, "Daily import limit reached. Try again tomorrow."),
    "STAGE_LIMIT": (409, "Confirm or discard a pending import first."),
    "CAPACITY_EXCEEDED": (409, "Workspace sales capacity reached."),
    "ALREADY_IMPORTED": (409, "This content has already been imported."),
    "CONFLICT": (409, "Some rows conflict with sales already imported."),
    "HASH_MISMATCH": (409, "The confirmed content does not match the validated file."),
    "EXPIRED": (410, "The preview expired. Upload the file again."),
    "NOT_FOUND": (404, "Resource not found."),
}


class _MemoryParser(MultiPartParser):
    spool_max_size = MAX_BODY_BYTES + 1  # The bounded body never reaches a temporary file.


def require_ok(result: dict[str, object]) -> None:
    status = str(result["status"])
    if status == "OK":
        return
    http_status, message = OUTCOMES[status]
    conflicts = result.get("conflicts") or []
    # Stored numbers count data rows; users see spreadsheet rows (header is row 1).
    details = tuple({"row": item["row"] + 1, "field": "line_id" if item["code"] == "LINE_ALREADY_IMPORTED"
                     else "order_id", "code": item["code"]} for item in conflicts)
    raise ApiError(http_status, status, message, details)


def _too_large() -> ApiError:
    return ApiError(413, "PAYLOAD_TOO_LARGE", "Request exceeds allowed size.")


async def _bounded(request: Request) -> AsyncGenerator[bytes, None]:
    received = 0
    async for chunk in request.stream():
        received += len(chunk)
        if received > MAX_BODY_BYTES:
            raise _too_large()
        yield chunk


async def _read_csv(request: Request) -> tuple[str, bytes]:
    """Exactly one `file` part, held in memory only and counted while streaming."""
    try:
        async with asyncio.timeout(UPLOAD_TIMEOUT_SECONDS):
            form = await _MemoryParser(request.headers, _bounded(request), max_files=1, max_fields=0).parse()
    except TimeoutError:
        raise ApiError(400, "UPLOAD_TIMEOUT", "Upload took too long.") from None
    except (MultiPartException, KeyError, ValueError):
        raise ApiError(400, "INVALID_UPLOAD", "Send one CSV file.") from None
    try:
        upload = form.get("file")
        if not isinstance(upload, UploadFile):
            raise ApiError(400, "INVALID_UPLOAD", "Send one CSV file.")
        data = await upload.read()
    finally:
        await form.close()
    if len(data) > MAX_FILE_BYTES:
        raise _too_large()
    return safe_filename(upload.filename), data


def safe_filename(value: str | None) -> str:
    """Display metadata only; never used as a path."""
    base = (value or "").replace("\\", "/").rsplit("/", 1)[-1]
    kept = "".join(char for char in unicodedata.normalize("NFC", base)
                   if unicodedata.category(char) not in {"Cc", "Cf", "Cs", "Zl", "Zp"})
    return kept.strip()[:120].strip() or "upload.csv"


def _admit(runtime: AuthRuntime, actor: UUID) -> None:
    with runtime.transaction(actor) as conn:
        result = conn.execute("SELECT ops_private.admit_sales_import()").fetchone()[0]
    require_ok(result)


def _parse(data: bytes) -> ParsedImport:
    try:
        return parse_sales_csv(data)
    except SalesImportError as exc:
        raise ApiError(
            422, exc.code,
            f"{exc.issue_count} problems found. Nothing was imported." if exc.issue_count
            else "The file could not be read. Nothing was imported.",
            tuple(asdict(issue) for issue in exc.issues),
        ) from None


_METADATA = (
    "SELECT id::text AS import_id, filename, CASE WHEN status='validated' AND expires_at<=now() "
    "THEN 'expired' ELSE status END AS status, row_count, first_date::text, last_date::text, "
    "net_bdt::text AS net_revenue_bdt, content_hash, created_at, committed_at, expires_at "
    "FROM app_private.imports WHERE kind='sales' AND status IN ('validated','committed') "
)


def read_import(conn: Connection, import_id: UUID) -> dict[str, object] | None:
    """Metadata plus a bounded preview while the stage is live. RLS scopes both reads."""
    with conn.cursor(row_factory=dict_row) as cursor:
        found = cursor.execute(_METADATA + "AND id=%s", (import_id,)).fetchone()
        if found is None:
            return None
        found["preview"] = cursor.execute(
            "SELECT row_number + 1 AS row, order_id, line_id, reported_order_date::text AS order_date, "
            "reported_order_time::text AS order_time, product_name, source_product_name, sku, quantity, "
            "unit_price::text, discount_amount::text FROM stage_private.staged_sales "
            "WHERE import_id=%s ORDER BY row_number LIMIT %s", (import_id, PREVIEW_ROWS)).fetchall()
    return found


def _stage(runtime: AuthRuntime, actor: UUID, filename: str, data: bytes) -> dict[str, object]:
    parsed = _parse(data)
    rows = json.dumps([row.as_json() for row in parsed.rows], ensure_ascii=False)
    with runtime.transaction(actor) as conn:
        result = conn.execute("SELECT ops_private.stage_sales_import(%s,%s,%s::jsonb)",
                              (parsed.content_hash, filename, rows)).fetchone()[0]
        body = read_import(conn, UUID(result["import_id"])) if result["status"] == "OK" else None
    require_ok(result)
    if body is None:
        raise HTTPException(503)
    return {**body, "transformations": asdict(parsed.transformations)}


@router.post("/sales/validate", status_code=201)
async def validate_sales(request: Request, identity: Identity = Depends(verified_identity)) -> dict[str, object]:
    runtime, actor = identity
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "multipart/form-data":
        raise ApiError(400, "INVALID_UPLOAD", "Send one CSV file.")
    if request.headers.get("content-encoding", "identity").lower() != "identity":
        raise ApiError(400, "INVALID_UPLOAD", "Compressed uploads are not accepted.")
    declared = request.headers.get("content-length", "")
    if declared.isascii() and declared.isdigit() and int(declared[:20]) > MAX_BODY_BYTES:
        raise _too_large()
    if not _slots.acquire(blocking=False):
        raise ApiError(503, "BUSY", "Too many uploads are being processed. Try again shortly.",
                       headers={"retry-after": "5"})
    try:
        await run_in_threadpool(_admit, runtime, actor)
        filename, data = await _read_csv(request)
        return await run_in_threadpool(_stage, runtime, actor, filename, data)
    finally:
        _slots.release()


@router.get("")
def list_imports(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0, le=10_000),
                 identity: Identity = Depends(verified_identity)) -> dict[str, object]:
    """Newest first. Discarded and deleted imports are not listed."""
    runtime, actor = identity
    with runtime.transaction(actor) as conn, conn.cursor(row_factory=dict_row) as cursor:
        items = cursor.execute(_METADATA + "ORDER BY created_at DESC, id LIMIT %s OFFSET %s",
                               (limit + 1, offset)).fetchall()
    return {"items": items[:limit], "has_more": len(items) > limit}


@router.get("/{import_id}")
def get_import(import_id: UUID, identity: Identity = Depends(verified_identity)) -> dict[str, object]:
    runtime, actor = identity
    with runtime.transaction(actor) as conn:
        found = read_import(conn, import_id)
    if found is None:
        raise HTTPException(404)
    return found


class ImportConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


@router.post("/{import_id}/commit")
def commit_import(import_id: UUID, body: ImportConfirmation,
                  identity: Identity = Depends(verified_identity)) -> dict[str, object]:
    """Repeating a successful confirmation returns the same committed import."""
    runtime, actor = identity
    with runtime.transaction(actor) as conn:
        result = conn.execute("SELECT ops_private.commit_sales_import(%s,%s)",
                              (import_id, body.content_hash)).fetchone()[0]
        found = read_import(conn, import_id) if result["status"] == "OK" else None
    require_ok(result)
    if found is None:
        raise HTTPException(503)
    return found


@router.delete("/{import_id}", status_code=204)
def delete_import(import_id: UUID, identity: Identity = Depends(verified_identity)) -> None:
    runtime, actor = identity
    with runtime.transaction(actor) as conn:
        result = conn.execute("SELECT ops_private.delete_sales_import(%s)", (import_id,)).fetchone()[0]
    require_ok(result)
