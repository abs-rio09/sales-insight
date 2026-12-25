"""Owner exports: normalized sales rows and the report shown on screen (SI-12)."""
from collections.abc import Iterable, Iterator
import csv
from datetime import date, datetime
import io
import json
from typing import Literal
import unicodedata
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from starlette.responses import Response, StreamingResponse

from backend.app.analytics_api import hold_snapshot, load_forecast, load_overview, resolve_window
from backend.app.auth import AuthRuntime, verified_identity
from backend.app.sales_analytics import SalesForecast, SalesOverview, Window
from backend.app.sales_headers import SALES_HEADERS

Identity = tuple[AuthRuntime, UUID]
ExportFormat = Literal["csv", "json"]
FORECAST_DAYS = 7
CHUNK_ROWS = 500
router = APIRouter(prefix="/v1/exports")


def safe_text(value: str | None) -> str:
    """Stop spreadsheets from running text as a formula; the database keeps the original.

    Checks the first visible character, including full-width forms such as U+FF1D.
    """
    if not value:
        return ""
    for char in value:
        if char.isspace() or unicodedata.category(char) in {"Cc", "Cf"}:
            continue
        if unicodedata.normalize("NFKC", char)[0] in "=+-@":
            return "'" + value
        break
    return "'" + value if value[0] in "\t\r\n" else value


def csv_chunks(rows: Iterable[tuple[object, ...]]) -> Iterator[bytes]:
    """RFC 4180 with a BOM so that Excel shows Bangla. Callers neutralize text cells."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    buffer.write("\ufeff")
    for count, row in enumerate(rows, start=1):
        writer.writerow(row)
        if count % CHUNK_ROWS == 0:
            yield buffer.getvalue().encode("utf-8")
            buffer.seek(0)
            buffer.truncate()
    yield buffer.getvalue().encode("utf-8")


def _filename(kind: str, window: Window, extension: str) -> str:
    span = "empty" if window.start is None else f"{window.start}-to-{window.end}"
    return f"{kind}-{span}.{extension}"


def _download(content: Iterator[bytes], kind: str, window: Window, extension: ExportFormat) -> StreamingResponse:
    media = "text/csv; charset=utf-8" if extension == "csv" else "application/json"
    return StreamingResponse(content, media_type=media, headers={
        "Content-Disposition": f'attachment; filename="{_filename(kind, window, extension)}"'})


def _generated_at() -> str:
    return datetime.now(ZoneInfo("Asia/Dhaka")).isoformat(timespec="seconds")


def _envelope(window: Window) -> dict[str, object]:
    return {"generated_at": _generated_at(), "timezone": "Asia/Dhaka", "currency": "BDT",
            "start_date": None if window.start is None else window.start.isoformat(),
            "end_date": None if window.end is None else window.end.isoformat()}


# Columns 1-9 are the import template. The last two are the untouched originals (JSON only).
_ROWS = (
    "SELECT s.order_id, s.line_id, o.order_date::text, o.order_time::text, s.product_name, s.sku, s.quantity, "
    "s.unit_price::numeric(12,2)::text, s.discount_amount::numeric(16,2)::text, "
    "coalesce(s.source_product_name, s.product_name), coalesce(s.source_sku, s.sku) "
    "FROM app_private.orders o JOIN app_private.sales s ON s.business_id=o.business_id AND s.order_id=o.order_id "
    "WHERE o.order_date BETWEEN %s AND %s ORDER BY o.order_date, o.order_time NULLS FIRST, s.order_id, s.line_id"
)


def _sales_csv(rows: list[tuple[object, ...]]) -> Iterator[tuple[object, ...]]:
    yield SALES_HEADERS
    for order_id, line_id, day, clock, name, sku, quantity, price, discount, *_ in rows:
        yield (safe_text(order_id), safe_text(line_id), day, clock or "", safe_text(name), safe_text(sku),
               quantity, price, discount)


def _sales_json(rows: list[tuple[object, ...]], envelope: dict[str, object]) -> Iterator[bytes]:
    keys = (*SALES_HEADERS, "source_product_name", "source_sku")
    head = json.dumps({**envelope, "row_count": len(rows)}, ensure_ascii=False)
    yield (head[:-1] + ', "rows": [').encode("utf-8")
    for start in range(0, len(rows), CHUNK_ROWS):
        part = ",".join(json.dumps(dict(zip(keys, row, strict=True)), ensure_ascii=False)
                        for row in rows[start:start + CHUNK_ROWS])
        yield (("," if start else "") + part).encode("utf-8")
    yield b"]}"


@router.get("/sales")
def export_sales(file_format: ExportFormat = Query("csv", alias="format"),
                 range_name: str | None = Query(None, alias="range", max_length=10),
                 start_date: date | None = None, end_date: date | None = None,
                 identity: Identity = Depends(verified_identity)) -> Response:
    """Rows are bounded by the workspace capacity and read in full before streaming."""
    runtime, actor = identity
    with runtime.transaction(actor) as conn:
        hold_snapshot(conn)
        window = resolve_window(conn, range_name, start_date, end_date)
        rows = [] if window.start is None else conn.execute(_ROWS, (window.start, window.end)).fetchall()
    content = csv_chunks(_sales_csv(rows)) if file_format == "csv" else _sales_json(rows, _envelope(window))
    return _download(content, "sales", window, file_format)


def report_rows(sales: SalesOverview, forecast: SalesForecast, envelope: dict[str, object]) -> Iterator[tuple[object, ...]]:
    """One tidy table. `kind` keeps actual sales and estimates apart in every row."""
    yield "kind", "section", "item", "metric", "value"
    for key, value in envelope.items():
        yield "info", "report", "", key, "" if value is None else value
    yield "info", "report", "", "note", "Net revenue is not profit. Estimates are not guarantees."
    for metric, value in sales.kpis.model_dump().items():
        yield "actual", "summary", "", metric, value
    if sales.previous is not None:
        period = f"{sales.previous.start_date} to {sales.previous.end_date}"
        for metric, value in sales.previous.kpis.model_dump().items():
            yield "actual", "previous_period", period, metric, value
        yield ("actual", "previous_period", period, "net_revenue_change_percent",
               sales.previous.net_revenue_change_percent or "unavailable")
    for point in sales.series:
        yield "actual", f"net_revenue_by_{sales.range.granularity}", point.bucket, "net_revenue_bdt", point.net_revenue_bdt
    for rank, item in enumerate(sales.products, start=1):
        for metric, value in (("rank", rank), ("net_revenue_bdt", item.net_revenue_bdt), ("units_sold", item.units_sold),
                              ("orders", item.orders), ("share_percent", item.share_percent or "unavailable"),
                              ("abc_class", item.abc_class or "unavailable")):
            yield "actual", "products", safe_text(item.name), metric, value
    yield "info", "products", "", "listed_of_total", f"{len(sales.products)} of {sales.product_count}"
    yield "info", "forecast", "", "status", forecast.reason or forecast.status
    yield "info", "forecast", "", "data_through", forecast.data_through or ""
    for point in forecast.predictions:
        yield "estimate", "forecast", point.bucket, "net_revenue_bdt", point.net_revenue_bdt
    if forecast.backtest is not None:
        yield "info", "forecast", "", "mean_absolute_error_bdt", forecast.backtest.moving_average_mae_bdt


@router.get("/report")
def export_report(file_format: ExportFormat = Query("csv", alias="format"),
                  range_name: str | None = Query(None, alias="range", max_length=10),
                  start_date: date | None = None, end_date: date | None = None,
                  identity: Identity = Depends(verified_identity)) -> Response:
    runtime, actor = identity
    with runtime.transaction(actor) as conn:
        hold_snapshot(conn)
        window = resolve_window(conn, range_name, start_date, end_date)
        sales, forecast = load_overview(conn, window), load_forecast(conn, FORECAST_DAYS)
    envelope = _envelope(window)
    if file_format == "csv":
        return _download(csv_chunks(report_rows(sales, forecast, envelope)), "report", window, "csv")
    body = {**envelope, "actual": sales.model_dump(mode="json"), "estimate": forecast.model_dump(mode="json")}
    return _download(iter([json.dumps(body, ensure_ascii=False).encode("utf-8")]), "report", window, "json")
