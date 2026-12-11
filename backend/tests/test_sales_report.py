"""KPI response service tests; no auth bypass, DB or live provider."""
from collections.abc import Iterator
from datetime import date, datetime
import json

import pytest
from pydantic import ValidationError

from backend.app.sales_kpis import SalesKpiError, SalesLine
from backend.app.sales_report import DatedSale, SalesReportError, summarize_sales

START, END = date(2026, 1, 3), date(2026, 1, 4)


def row(n: int, day: int, price: int = 100) -> DatedSale:
    return DatedSale(SalesLine(f"O{n}", f"L{n}", 1, price), date(2026, 1, day))


def test_inclusive_window_prior_period_and_zero_filled_days() -> None:
    result = summarize_sales([row(1, 1, 100), row(2, 2, 300), row(3, 3, 800), row(4, 5, 999)],
                             start_date=START, end_date=END)
    assert result.kpis.net_revenue_bdt == "8.00" and result.kpis.orders == 1
    assert result.previous_kpis.net_revenue_bdt == "4.00"
    assert result.net_revenue_change_percent == "100.00"
    assert [d.net_revenue_bdt for d in result.daily] == ["8.00", "0.00"]
    assert result.previous_start_date == date(2026, 1, 1)
    assert result.previous_end_date == date(2026, 1, 2)
    assert result.currency == "BDT" and result.timezone == "Asia/Dhaka"


def test_empty_zero_prior_and_negative_change() -> None:
    empty = summarize_sales([], start_date=START, end_date=END)
    assert empty.kpis.net_revenue_bdt == "0.00" and empty.net_revenue_change_percent is None
    only_prior = summarize_sales([row(1, 1)], start_date=START, end_date=END)
    assert only_prior.net_revenue_change_percent == "-100.00"
    assert summarize_sales([row(1, 3)], start_date=START, end_date=END).net_revenue_change_percent is None


def test_discount_units_multiline_orders_and_half_up_aov() -> None:
    rows = [DatedSale(SalesLine("A", "1", 2, 100, 50), START),
            DatedSale(SalesLine("A", "2", 1, 50), START),
            DatedSale(SalesLine("B", "3", 1, 1), END)]
    values = summarize_sales(rows, start_date=START, end_date=END).kpis
    assert (values.gross_sales_bdt, values.discount_bdt, values.net_revenue_bdt) == ("2.51", "0.50", "2.01")
    assert (values.orders, values.units_sold, values.average_order_value_bdt) == (2, 4, "1.01")


@pytest.mark.parametrize(("current", "previous", "expected"), [(1, 3, "-66.67"), (2, 3, "-33.33"), (3, 3, "0.00"), (4, 3, "33.33")])
def test_percentage_rounding(current: int, previous: int, expected: str) -> None:
    report = summarize_sales([row(1, 1, previous), row(2, 3, current)], start_date=START, end_date=END)
    assert report.net_revenue_change_percent == expected


def test_leap_day_and_366_day_limit() -> None:
    report = summarize_sales([], start_date=date(2024, 1, 1), end_date=date(2024, 12, 31))
    assert len(report.daily) == 366 and report.daily[59].day == date(2024, 2, 29)


@pytest.mark.parametrize(("start", "end"), [(END, START), (date(2024, 1, 1), date(2025, 1, 1)),
    (date.min, date.min), ("2026-01-03", END), (datetime(2026, 1, 3), END), (None, END)])
def test_reject_bad_unbounded_or_timestamp_windows(start: object, end: object) -> None:
    with pytest.raises(SalesReportError, match="^INVALID_DATE_WINDOW$"):
        summarize_sales([], start_date=start, end_date=end)  # type: ignore[arg-type] -- negative contract test


@pytest.mark.parametrize("value", [None, 1, "PRIVATE", b"PRIVATE"])
def test_reject_invalid_iterables(value: object) -> None:
    with pytest.raises(SalesReportError, match="^INVALID_REPORT_INPUT$"):
        summarize_sales(value, start_date=START, end_date=END)  # type: ignore[arg-type] -- negative contract test


def test_reject_bad_rows_and_conflicting_order_dates() -> None:
    with pytest.raises(SalesReportError, match="^INVALID_DATED_SALE$"):
        summarize_sales(["PRIVATE"], start_date=START, end_date=END)  # type: ignore[list-item] -- invalid row
    rows = [DatedSale(SalesLine("A", "1", 1, 1), START), DatedSale(SalesLine("A", "2", 1, 1), END)]
    with pytest.raises(SalesReportError, match="^CONFLICTING_ORDER_DATE$"):
        summarize_sales(rows, start_date=START, end_date=END)
    with pytest.raises(SalesKpiError, match="^DUPLICATE_SALES_LINE$"):
        summarize_sales([row(1, 1), row(1, 1)], start_date=START, end_date=END)


def test_json_money_is_exact_and_model_is_immutable() -> None:
    value = DatedSale(SalesLine("A", "1", 10000, 100_000_000_000), START)
    report = summarize_sales([value], start_date=START, end_date=END)
    payload = json.loads(report.model_dump_json())
    assert payload["kpis"]["net_revenue_bdt"] == "10000000000000.00"
    assert payload["start_date"] == "2026-01-03"
    with pytest.raises(ValidationError):
        report.currency = "USD"  # type: ignore[assignment] -- frozen model test


def test_bounded_snapshot_generator_and_order_invariance() -> None:
    def records() -> Iterator[DatedSale]:
        for n in range(100_002):
            assert n <= 100_000, "Consumed beyond cap plus sentinel"
            yield row(n, 3)
    with pytest.raises(SalesReportError, match="^SALES_ROW_LIMIT$"):
        summarize_sales(records(), start_date=START, end_date=END)
    values = [row(1, 1), row(2, 3), row(3, 4)]
    assert summarize_sales(values, start_date=START, end_date=END) == summarize_sales(reversed(values), start_date=START, end_date=END)
