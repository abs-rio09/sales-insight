"""Exact KPI kernel over already tenant-scoped sales; no I/O or float money."""
from collections.abc import Iterable
from dataclasses import dataclass
import unicodedata

MAX_SALES_LINES = 100_000
MAX_PRICE_PAISA = 100_000_000_000  # BDT 1,000,000,000.00 per unit (PRD 8.1).


class SalesKpiError(ValueError):
    """Bounded validation code that never includes source identifiers or values."""


@dataclass(frozen=True, slots=True)
class SalesLine:
    order_id: str
    line_id: str
    quantity: int
    unit_price_paisa: int
    discount_paisa: int = 0


@dataclass(frozen=True, slots=True)
class SalesKpis:
    gross_paisa: int
    discount_paisa: int
    net_paisa: int
    order_count: int
    units_sold: int
    aov_paisa: int


def _valid_id(value: str) -> bool:
    """Require normalized identifiers; caller must not mix tenant datasets."""
    return (
        isinstance(value, str) and 1 <= len(value) <= 100
        and value == value.strip()
        and not any(unicodedata.category(char) in {"Cc", "Cf", "Cs"} for char in value)
    )


def _validate_line(line: SalesLine) -> None:
    if not isinstance(line, SalesLine):
        raise SalesKpiError("INVALID_SALES_LINE")
    if not _valid_id(line.order_id) or not _valid_id(line.line_id):
        raise SalesKpiError("INVALID_SALES_ID")
    if any(type(value) is not int for value in (
        line.quantity, line.unit_price_paisa, line.discount_paisa,
    )):
        raise SalesKpiError("INVALID_SALES_NUMBER")
    if not 1 <= line.quantity <= 10_000:
        raise SalesKpiError("INVALID_QUANTITY")
    if not 0 <= line.unit_price_paisa <= MAX_PRICE_PAISA:
        raise SalesKpiError("INVALID_PRICE")
    if not 0 <= line.discount_paisa <= line.quantity * line.unit_price_paisa:
        raise SalesKpiError("INVALID_DISCOUNT")


def aggregate_sales(lines: Iterable[SalesLine]) -> SalesKpis:
    """Aggregate exact paisa and round nonnegative AOV half-up to one paisa.

    This is not an authorization boundary, import parser or date filter. The
    API must supply one authorized snapshot of validated, canonical sales.
    """
    if isinstance(lines, (str, bytes)) or not isinstance(lines, Iterable):
        raise SalesKpiError("INVALID_SALES_INPUT")
    orders: set[str] = set()
    seen_lines: set[str] = set()
    gross = discount = units = 0
    for index, line in enumerate(lines):
        if index >= MAX_SALES_LINES:
            raise SalesKpiError("SALES_ROW_LIMIT")
        _validate_line(line)
        if line.line_id in seen_lines:
            raise SalesKpiError("DUPLICATE_SALES_LINE")
        seen_lines.add(line.line_id)
        orders.add(line.order_id)
        gross += line.quantity * line.unit_price_paisa
        discount += line.discount_paisa
        units += line.quantity
    net = gross - discount
    count = len(orders)
    aov = (2 * net + count) // (2 * count) if count else 0
    return SalesKpis(gross, discount, net, count, units, aov)
