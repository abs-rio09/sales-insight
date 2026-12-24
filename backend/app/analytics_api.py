"""Authenticated analytics over the owner's committed sales (SI-08/10/11)."""
from datetime import date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from psycopg import Connection

from backend.app.auth import AuthRuntime, verified_identity
from backend.app.http_boundary import ApiError
from backend.app.sales_analytics import (
    MAX_DAILY_DAYS, SaleRecord, SalesForecast, SalesOverview, Window, build_forecast, build_overview,
    covered_history,
)
from backend.app.sales_kpis import SalesLine

Identity = tuple[AuthRuntime, UUID]
PRESETS = {"7d": 7, "30d": 30, "90d": 90}
router = APIRouter(prefix="/v1/analytics")


def dhaka_today() -> date:
    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


def _invalid_range() -> ApiError:
    return ApiError(422, "INVALID_RANGE", f"Choose a valid range of at most {MAX_DAILY_DAYS} days.")


def hold_snapshot(conn: Connection) -> None:
    """Share-lock the active workspace: import commits and deletions wait for this read."""
    if conn.execute("SELECT ops_private.current_workspace()").fetchone() == (None,):
        raise HTTPException(404)


def resolve_window(conn: Connection, name: str | None, start: date | None, end: date | None) -> Window:
    """Reject ambiguous or oversized requests instead of truncating them."""
    if start is not None or end is not None:
        if name is not None or start is None or end is None or not 0 <= (end - start).days < MAX_DAILY_DAYS:
            raise _invalid_range()
        if start.toordinal() <= MAX_DAILY_DAYS:  # the previous period must exist too
            raise _invalid_range()
        return Window("custom", start, end)
    if name == "all":
        first, last = conn.execute("SELECT min(order_date), max(order_date) FROM app_private.orders").fetchone()
        return Window("all", first, last)
    name = name or "30d"
    if name not in PRESETS:
        raise _invalid_range()
    today = dhaka_today()
    return Window(name, today - timedelta(days=PRESETS[name] - 1), today)


def load_sales(conn: Connection, start: date, end: date) -> list[SaleRecord]:
    """RLS scopes the rows. Paisa conversion is exact: both columns have scale <= 2."""
    rows = conn.execute(
        "SELECT s.order_id, s.line_id, s.quantity, (s.unit_price*100)::bigint, (s.discount_amount*100)::bigint, "
        "o.order_date, o.order_time, s.product_name, s.sku FROM app_private.orders o "
        "JOIN app_private.sales s ON s.business_id=o.business_id AND s.order_id=o.order_id "
        "WHERE o.order_date BETWEEN %s AND %s", (start, end))
    return [SaleRecord(SalesLine(*row[:5]), *row[5:]) for row in rows]


def load_overview(conn: Connection, window: Window) -> SalesOverview:
    if window.start is None or window.end is None:
        return build_overview([], window)
    earliest = window.previous[0] if window.previous else window.start
    return build_overview(load_sales(conn, earliest, window.end), window)


def load_forecast(conn: Connection, horizon: int) -> SalesForecast:
    intervals = conn.execute("SELECT first_date, last_date FROM app_private.imports "
                             "WHERE kind='sales' AND status='committed' AND first_date IS NOT NULL").fetchall()
    coverage = covered_history(intervals, dhaka_today())
    daily: dict[date, int] = {}
    if coverage is not None:
        daily = {day: int(paisa) for day, paisa in conn.execute(
            "SELECT o.order_date, sum((s.quantity*s.unit_price-s.discount_amount)*100) FROM app_private.orders o "
            "JOIN app_private.sales s ON s.business_id=o.business_id AND s.order_id=o.order_id "
            "WHERE o.order_date BETWEEN %s AND %s GROUP BY o.order_date", coverage)}
    return build_forecast(daily, coverage, horizon)


@router.get("/sales", response_model=SalesOverview)
def sales_overview(range_name: str | None = Query(None, alias="range", max_length=10),
                   start_date: date | None = None, end_date: date | None = None,
                   identity: Identity = Depends(verified_identity)) -> SalesOverview:
    runtime, actor = identity
    with runtime.transaction(actor) as conn:
        hold_snapshot(conn)
        return load_overview(conn, resolve_window(conn, range_name, start_date, end_date))


@router.get("/forecast", response_model=SalesForecast)
def sales_forecast(horizon: int = Query(7, ge=1, le=14),
                   identity: Identity = Depends(verified_identity)) -> SalesForecast:
    runtime, actor = identity
    with runtime.transaction(actor) as conn:
        hold_snapshot(conn)
        return load_forecast(conn, horizon)
