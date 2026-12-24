"""Bounded KPI response service; caller supplies one authorized local-date snapshot.

No HTTP route is exposed before SI-04/05/07. Dates are canonical Asia/Dhaka
business dates, not naive timestamps. All money leaves this service as strings.
"""
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict

from backend.app.sales_kpis import MAX_SALES_LINES, SalesKpis, SalesLine, aggregate_sales


class SalesReportError(ValueError):
    """Bounded code without customer values."""


@dataclass(frozen=True, slots=True)
class DatedSale:
    sale: SalesLine
    order_date: date


class KpiValues(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")
    gross_sales_bdt: str
    discount_bdt: str
    net_revenue_bdt: str
    orders: int
    units_sold: int
    average_order_value_bdt: str


class DailyRevenue(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")
    day: date
    net_revenue_bdt: str


class SalesReport(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")
    start_date: date
    end_date: date
    previous_start_date: date
    previous_end_date: date
    currency: Literal["BDT"] = "BDT"
    timezone: Literal["Asia/Dhaka"] = "Asia/Dhaka"
    kpis: KpiValues
    previous_kpis: KpiValues
    net_revenue_change_percent: str | None
    daily: tuple[DailyRevenue, ...]


def format_bdt(paisa: int) -> str:
    return f"{paisa // 100}.{paisa % 100:02d}"


def kpi_values(kpis: SalesKpis) -> KpiValues:
    return KpiValues(gross_sales_bdt=format_bdt(kpis.gross_paisa), discount_bdt=format_bdt(kpis.discount_paisa),
                     net_revenue_bdt=format_bdt(kpis.net_paisa), orders=kpis.order_count,
                     units_sold=kpis.units_sold, average_order_value_bdt=format_bdt(kpis.aov_paisa))


def _change(current: int, previous: int) -> str | None:
    if previous == 0:
        return None
    delta = current - previous
    hundredths = (2 * abs(delta) * 10_000 + previous) // (2 * previous)
    sign = "-" if delta < 0 and hundredths else ""
    return f"{sign}{hundredths // 100}.{hundredths % 100:02d}"


def summarize_sales(rows: Iterable[DatedSale], *, start_date: date, end_date: date) -> SalesReport:
    """Inclusive daily range <=366 days, equal prior range, no float arithmetic.

    Long all-time/monthly windows, hours/products, authentication and DB queries
    remain separate integration work. Reject malformed snapshots rather than
    quietly removing rows, including inconsistent canonical dates for an order.
    """
    if type(start_date) is not date or type(end_date) is not date:
        raise SalesReportError("INVALID_DATE_WINDOW")
    days = (end_date - start_date).days + 1
    if not 1 <= days <= 366:
        raise SalesReportError("INVALID_DATE_WINDOW")
    try:
        previous_start = start_date - timedelta(days=days)
        previous_end = start_date - timedelta(days=1)
    except OverflowError as exc:
        raise SalesReportError("INVALID_DATE_WINDOW") from exc
    if isinstance(rows, (str, bytes)) or not isinstance(rows, Iterable):
        raise SalesReportError("INVALID_REPORT_INPUT")
    snapshot: list[DatedSale] = []
    for index, row in enumerate(rows):
        if index >= MAX_SALES_LINES:
            raise SalesReportError("SALES_ROW_LIMIT")
        if not isinstance(row, DatedSale) or type(row.order_date) is not date:
            raise SalesReportError("INVALID_DATED_SALE")
        snapshot.append(row)
    aggregate_sales(row.sale for row in snapshot)  # Validate full snapshot + duplicate IDs.
    order_dates: dict[str, date] = {}
    current_lines: list[SalesLine] = []
    previous_lines: list[SalesLine] = []
    daily = {start_date + timedelta(days=i): 0 for i in range(days)}
    for row in snapshot:
        known = order_dates.setdefault(row.sale.order_id, row.order_date)
        if known != row.order_date:
            raise SalesReportError("CONFLICTING_ORDER_DATE")
        if start_date <= row.order_date <= end_date:
            current_lines.append(row.sale)
            daily[row.order_date] += row.sale.quantity * row.sale.unit_price_paisa - row.sale.discount_paisa
        elif previous_start <= row.order_date <= previous_end:
            previous_lines.append(row.sale)
    current, previous = aggregate_sales(current_lines), aggregate_sales(previous_lines)
    return SalesReport(start_date=start_date, end_date=end_date,
                       previous_start_date=previous_start, previous_end_date=previous_end,
                       kpis=kpi_values(current), previous_kpis=kpi_values(previous),
                       net_revenue_change_percent=_change(current.net_paisa, previous.net_paisa),
                       daily=tuple(DailyRevenue(day=day, net_revenue_bdt=format_bdt(value)) for day, value in daily.items()))
