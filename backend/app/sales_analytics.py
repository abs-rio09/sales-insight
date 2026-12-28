"""One consistent sales overview from an authorized snapshot (SI-08/10/11). Pure functions.

Money is integer paisa inside and a decimal string in the response. Dates are canonical
Asia/Dhaka business dates; an order's canonical time applies to all of its lines.
"""
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, time, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict

from backend.app.product_insights import ProductInsight, ProductSale, rank_all_products
from backend.app.sales_forecast import DailyRevenue as ForecastDay, MAX_HISTORY, forecast_daily_revenue
from backend.app.sales_kpis import SalesLine, aggregate_sales
from backend.app.sales_report import DatedSale, KpiValues, format_bdt, kpi_values, summarize_sales

MAX_DAILY_DAYS = 366
MAX_PRODUCTS = 100
RangeName = Literal["7d", "30d", "90d", "all", "custom"]


@dataclass(frozen=True, slots=True)
class SaleRecord:
    sale: SalesLine
    order_date: date
    order_time: time | None
    product_name: str
    sku: str | None

    @property
    def net_paisa(self) -> int:
        return self.sale.quantity * self.sale.unit_price_paisa - self.sale.discount_paisa


@dataclass(frozen=True, slots=True)
class Window:
    """Inclusive dates; both are None only for all-time before any sale exists."""
    name: RangeName
    start: date | None
    end: date | None

    @property
    def previous(self) -> tuple[date, date] | None:
        if self.name == "all" or self.start is None or self.end is None:
            return None
        days = (self.end - self.start).days + 1
        return self.start - timedelta(days=days), self.start - timedelta(days=1)


class Strict(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")


class RangeInfo(Strict):
    name: RangeName
    start_date: date | None
    end_date: date | None
    granularity: Literal["day", "month"]


class PreviousPeriod(Strict):
    start_date: date
    end_date: date
    kpis: KpiValues
    net_revenue_change_percent: str | None


class SeriesPoint(Strict):
    bucket: date  # the day, or the first day of the month
    net_revenue_bdt: str


class Product(Strict):
    name: str
    sku_based: bool
    net_revenue_bdt: str
    units_sold: int
    orders: int
    share_percent: str | None
    abc_class: Literal["A", "B", "C"] | None


class AbcGroup(Strict):
    abc_class: Literal["A", "B", "C"]
    products: int
    net_revenue_bdt: str


class Bucket(Strict):
    value: int  # weekday 0-6 with Monday first, or hour 0-23
    net_revenue_bdt: str


class Distribution(Strict):
    buckets: tuple[Bucket, ...]
    peaks: tuple[int, ...]  # earliest first; more than one means a tie
    lines_covered: int
    lines_total: int


class SalesOverview(Strict):
    range: RangeInfo
    currency: Literal["BDT"] = "BDT"
    timezone: Literal["Asia/Dhaka"] = "Asia/Dhaka"
    kpis: KpiValues
    previous: PreviousPeriod | None
    series: tuple[SeriesPoint, ...]
    products: tuple[Product, ...]
    product_count: int
    abc: tuple[AbcGroup, ...]
    weekdays: Distribution
    hours: Distribution


class ForecastBacktest(Strict):
    holdout_start: date
    holdout_days: int
    moving_average_mae_bdt: str
    naive_mae_bdt: str


class SalesForecast(Strict):
    status: Literal["available", "unavailable"]
    reason: Literal["NO_SALES", "INSUFFICIENT_HISTORY"] | None
    method: Literal["trailing_7_day_mean"] = "trailing_7_day_mean"
    data_through: date | None  # last complete day covered by an import
    history_days: int
    predictions: tuple[SeriesPoint, ...]
    backtest: ForecastBacktest | None


def _series(rows: Sequence[SaleRecord], start: date, end: date) -> tuple[Literal["day", "month"], tuple[SeriesPoint, ...]]:
    """Zero-filled days, or months once the span exceeds the daily limit."""
    days = (end - start).days + 1
    totals: dict[date, int]
    if days <= MAX_DAILY_DAYS:
        totals = {start + timedelta(days=offset): 0 for offset in range(days)}
        for row in rows:
            totals[row.order_date] += row.net_paisa
        granularity: Literal["day", "month"] = "day"
    else:
        # Months without sales between the first and last month are filled with zero.
        first, last = start.year * 12 + start.month - 1, end.year * 12 + end.month - 1
        if last - first >= 1200:
            totals = {}  # Implausible span (over 100 years): list observed months only.
        else:
            totals = {date(index // 12, index % 12 + 1, 1): 0 for index in range(first, last + 1)}
        for row in rows:
            month = row.order_date.replace(day=1)
            totals[month] = totals.get(month, 0) + row.net_paisa
        granularity = "month"
    return granularity, tuple(SeriesPoint(bucket=day, net_revenue_bdt=format_bdt(totals[day])) for day in sorted(totals))


def _distribution(observed: Sequence[tuple[int, int]], size: int, total_lines: int) -> Distribution:
    totals: dict[int, int] = {}
    for value, paisa in observed:
        totals[value] = totals.get(value, 0) + paisa
    best = max(totals.values(), default=0)
    return Distribution(
        buckets=tuple(Bucket(value=value, net_revenue_bdt=format_bdt(totals.get(value, 0))) for value in range(size)),
        peaks=tuple(value for value in sorted(totals) if totals[value] == best) if best else (),
        lines_covered=len(observed), lines_total=total_lines)


def _product(item: ProductInsight) -> Product:
    share = item.share_basis_points
    return Product(name=item.name, sku_based=item.key.startswith("sku:"), net_revenue_bdt=format_bdt(item.net_paisa),
                   units_sold=item.units_sold, orders=item.order_count,
                   share_percent=None if share is None else f"{share // 100}.{share % 100:02d}",
                   abc_class=item.abc_class)


def build_overview(rows: Sequence[SaleRecord], window: Window) -> SalesOverview:
    """`rows` must cover the window and, unless all-time, its previous period."""
    if window.start is None or window.end is None:
        current: list[SaleRecord] = []
        granularity: Literal["day", "month"] = "day"
        series: tuple[SeriesPoint, ...] = ()
    else:
        current = [row for row in rows if window.start <= row.order_date <= window.end]
        granularity, series = _series(current, window.start, window.end)

    previous = None
    if window.previous is not None and window.start is not None and window.end is not None:
        report = summarize_sales([DatedSale(row.sale, row.order_date) for row in rows],
                                 start_date=window.start, end_date=window.end)
        kpis = report.kpis
        previous = PreviousPeriod(start_date=report.previous_start_date, end_date=report.previous_end_date,
                                  kpis=report.previous_kpis,
                                  net_revenue_change_percent=report.net_revenue_change_percent)
    else:
        kpis = kpi_values(aggregate_sales(row.sale for row in current))

    ranked = rank_all_products(ProductSale(row.sale, row.product_name, row.sku) for row in current)
    groups = []
    for name in ("A", "B", "C"):
        members = [item for item in ranked if item.abc_class == name]
        if members:
            groups.append(AbcGroup(abc_class=name, products=len(members),
                                   net_revenue_bdt=format_bdt(sum(item.net_paisa for item in members))))
    return SalesOverview(
        range=RangeInfo(name=window.name, start_date=window.start, end_date=window.end, granularity=granularity),
        kpis=kpis, previous=previous, series=series,
        products=tuple(_product(item) for item in ranked[:MAX_PRODUCTS]), product_count=len(ranked),
        abc=tuple(groups),
        weekdays=_distribution([(row.order_date.weekday(), row.net_paisa) for row in current], 7, len(current)),
        hours=_distribution([(row.order_time.hour, row.net_paisa) for row in current if row.order_time is not None],
                            24, len(current)),
    )


def covered_history(intervals: Sequence[tuple[date, date]], today: date) -> tuple[date, date] | None:
    """Longest unbroken run of covered complete days, ending at the latest covered day.

    Each committed import covers its first through last sale date, so a covered day
    without sales is a true zero. Days between imports are unknown and end the run.
    """
    yesterday = today - timedelta(days=1)
    usable = sorted(((start, min(end, yesterday)) for start, end in intervals if start <= yesterday),
                    key=lambda item: item[1], reverse=True)
    if not usable:
        return None
    start, end = usable[0]
    # Sorted by end: repeat until no interval touches or overlaps the current run.
    changed = True
    while changed:
        changed = False
        for other_start, other_end in usable:
            if other_start < start and other_end >= start - timedelta(days=1):
                start, changed = other_start, True
    return max(start, end - timedelta(days=MAX_HISTORY - 1)), end


def build_forecast(daily_paisa: dict[date, int], coverage: tuple[date, date] | None, horizon: int) -> SalesForecast:
    if coverage is None:
        return SalesForecast(status="unavailable", reason="NO_SALES", data_through=None,
                             history_days=0, predictions=(), backtest=None)
    start, end = coverage
    days = (end - start).days + 1
    history = tuple(ForecastDay(start + timedelta(days=offset), daily_paisa.get(start + timedelta(days=offset), 0))
                    for offset in range(days))
    result = forecast_daily_revenue(history, end, horizon)
    score = result.backtest
    return SalesForecast(
        status=result.status, reason=None if result.status == "available" else "INSUFFICIENT_HISTORY",
        data_through=end, history_days=days,
        predictions=tuple(SeriesPoint(bucket=item.day, net_revenue_bdt=format_bdt(item.net_paisa))
                          for item in result.predictions),
        backtest=None if score is None else ForecastBacktest(
            holdout_start=score.holdout_start, holdout_days=score.holdout_days,
            moving_average_mae_bdt=format_bdt(score.moving_average_mae_paisa),
            naive_mae_bdt=format_bdt(score.naive_mae_paisa)))
