"""Independent exact-math oracle and synthetic negative cases."""
from dataclasses import FrozenInstanceError, replace
from decimal import Decimal, ROUND_HALF_UP
import random

import pytest

from backend.app.sales_kpis import (
    MAX_PRICE_PAISA, MAX_SALES_LINES, SalesKpiError, SalesKpis,
    SalesLine, aggregate_sales,
)

ROW = SalesLine("0001", "L1", 2, 125, 50)


def test_empty_and_multiple_order_lines() -> None:
    assert aggregate_sales([]) == SalesKpis(0, 0, 0, 0, 0, 0)
    rows = [ROW, SalesLine("0001", "L2", 1, 100), SalesLine("0002", "L3", 1, 101)]
    assert aggregate_sales(rows) == SalesKpis(451, 50, 401, 2, 4, 201)
    assert aggregate_sales(reversed(rows)) == aggregate_sales(rows)


def test_zero_and_fully_discounted_sales_still_count_orders_units() -> None:
    rows = [SalesLine("a", "1", 2, 0), SalesLine("b", "2", 1, 10, 10)]
    assert aggregate_sales(rows) == SalesKpis(10, 10, 0, 2, 3, 0)


def test_upper_numeric_bounds_are_exact() -> None:
    row = SalesLine("a", "1", 10_000, MAX_PRICE_PAISA)
    result = aggregate_sales([row, replace(row, line_id="2")])
    assert result.gross_paisa == 2_000_000_000_000_000
    assert result.aov_paisa == result.gross_paisa


@pytest.mark.parametrize("field,value,code", [
    ("quantity", 0, "INVALID_QUANTITY"), ("quantity", 10_001, "INVALID_QUANTITY"),
    ("quantity", True, "INVALID_SALES_NUMBER"), ("quantity", 1.0, "INVALID_SALES_NUMBER"),
    ("unit_price_paisa", -1, "INVALID_PRICE"),
    ("unit_price_paisa", MAX_PRICE_PAISA + 1, "INVALID_PRICE"),
    ("unit_price_paisa", 1.25, "INVALID_SALES_NUMBER"),
    ("discount_paisa", -1, "INVALID_DISCOUNT"), ("discount_paisa", 251, "INVALID_DISCOUNT"),
    ("discount_paisa", False, "INVALID_SALES_NUMBER"),
    ("discount_paisa", Decimal("1"), "INVALID_SALES_NUMBER"),
])
def test_invalid_numbers(field: str, value: object, code: str) -> None:
    with pytest.raises(SalesKpiError) as error:
        aggregate_sales([replace(ROW, **{field: value})])
    assert str(error.value) == code


@pytest.mark.parametrize("field", ["order_id", "line_id"])
@pytest.mark.parametrize("value", ["", " x", "x ", "x" * 101, "x\x00", "x\u200b", None, 1])
def test_invalid_identifiers(field: str, value: object) -> None:
    with pytest.raises(SalesKpiError, match="^INVALID_SALES_ID$"):
        aggregate_sales([replace(ROW, **{field: value})])


def test_identifier_case_and_leading_zeros_are_significant() -> None:
    rows = [SalesLine(value, str(i), 1, 1) for i, value in enumerate(("001", "1", "A", "a"))]
    assert aggregate_sales(rows).order_count == 4


def test_duplicate_line_does_not_double_count() -> None:
    with pytest.raises(SalesKpiError, match="^DUPLICATE_SALES_LINE$"):
        aggregate_sales([ROW, replace(ROW, order_id="other")])


def test_row_limit_is_bounded_even_for_an_iterator() -> None:
    rows = (replace(ROW, line_id=str(i)) for i in range(MAX_SALES_LINES))
    assert aggregate_sales(rows).units_sold == MAX_SALES_LINES * 2
    excess = (replace(ROW, line_id=str(i)) for i in range(MAX_SALES_LINES + 1))
    with pytest.raises(SalesKpiError, match="^SALES_ROW_LIMIT$"):
        aggregate_sales(excess)


@pytest.mark.parametrize("value", [None, "data", b"data", 42])
def test_invalid_container(value: object) -> None:
    with pytest.raises(SalesKpiError, match="^INVALID_SALES_INPUT$"):
        aggregate_sales(value)


@pytest.mark.parametrize("value", [None, {}, ("a", "b", 1, 2), "private-record"])
def test_invalid_line(value: object) -> None:
    with pytest.raises(SalesKpiError, match="^INVALID_SALES_LINE$"):
        aggregate_sales([value])


def test_frozen_inputs_and_outputs() -> None:
    with pytest.raises(FrozenInstanceError):
        ROW.quantity = 4
    with pytest.raises(FrozenInstanceError):
        aggregate_sales([ROW]).net_paisa = 0


def test_seeded_cases_match_independent_decimal_oracle() -> None:
    rng = random.Random(20261212)
    for sample in range(50):
        rows = []
        for i in range(rng.randint(1, 30)):
            quantity, price = rng.randint(1, 10), rng.randint(0, 10000)
            rows.append(SalesLine(str(i % 5), f"{sample}-{i}", quantity, price, rng.randint(0, quantity * price)))
        expected = sum(Decimal(r.quantity) * Decimal(r.unit_price_paisa) - Decimal(r.discount_paisa) for r in rows)
        orders = len({r.order_id for r in rows})
        aov = (expected / Decimal(orders)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        result = aggregate_sales(rows)
        assert result.net_paisa == expected
        assert result.aov_paisa == aov
