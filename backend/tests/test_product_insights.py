"""Product insight contract tests; synthetic records only, no fixture edits."""
from collections.abc import Iterator
from dataclasses import replace
import random

import pytest

from backend.app.product_insights import ProductInsightError, ProductSale, rank_products
from backend.app.sales_cleaning import SalesTextError
from backend.app.sales_kpis import MAX_PRICE_PAISA, SalesKpiError, SalesLine


def row(number: int, name: str, revenue: int, *, sku: str | None = None) -> ProductSale:
    return ProductSale(SalesLine(f"O{number}", f"L{number}", 1, revenue), name, sku)


def test_ranking_exact_shares_and_crossing_cutoffs() -> None:
    result = rank_products([row(1, "A", 70), row(2, "B", 20), row(3, "C", 7), row(4, "D", 3)])
    assert [r.net_paisa for r in result] == [70, 20, 7, 3]
    assert [r.abc_class for r in result] == ["A", "A", "B", "C"]
    assert [r.share_basis_points for r in result] == [7000, 2000, 700, 300]


def test_exact_cutoff_and_zero_revenue_product() -> None:
    result = rank_products([row(1, "A", 80), row(2, "B", 15), row(3, "C", 5), row(4, "D", 0)])
    assert [r.abc_class for r in result] == ["A", "B", "C", "C"]
    assert result[-1].share_basis_points == 0


def test_all_zero_and_empty() -> None:
    assert rank_products([]) == ()
    result = rank_products([row(1, "B", 0), row(2, "A", 0)])
    assert [r.key for r in result] == ["name:a", "name:b"]
    assert all(r.abc_class is None and r.share_basis_points is None for r in result)


def test_unicode_names_sku_namespace_and_stable_display() -> None:
    rows = [row(1, "  Cafe\u0301 ", 101, sku=" X "), row(2, "CAF\u00c9", 200, sku="x"),
            row(3, " X ", 99), row(4, "\u09aa\u09be\u099e\u09cd\u099c\u09be\u09ac\u09bf", 98)]
    result = rank_products(rows)
    assert result[0].key == "sku:x" and result[0].net_paisa == 301
    assert result[0].name == "CAF\u00c9" and result[0].units_sold == 2
    assert {r.key for r in result} >= {"sku:x", "name:x"}
    assert rank_products(reversed(rows)) == result


def test_duplicate_order_count_and_line_net_discount() -> None:
    a = ProductSale(SalesLine("O1", "L1", 2, 150, 75), "Shirt")
    b = ProductSale(SalesLine("O1", "L2", 1, 50), "shirt")
    result = rank_products([a, b])[0]
    assert (result.net_paisa, result.units_sold, result.order_count) == (275, 3, 1)


def test_duplicates_across_groups_are_rejected() -> None:
    a = row(1, "A", 1)
    with pytest.raises(SalesKpiError, match="^DUPLICATE_SALES_LINE$"):
        rank_products([a, replace(a, product_name="B")])


@pytest.mark.parametrize("limit", [0, -1, 101, True, 1.5, "10", None])
def test_limit_validation(limit: object) -> None:
    with pytest.raises(ProductInsightError, match="^INVALID_PRODUCT_LIMIT$"):
        rank_products([], limit=limit)  # type: ignore[arg-type] -- adversarial boundary


@pytest.mark.parametrize("value", [None, 10, "csv", b"csv"])
def test_input_validation(value: object) -> None:
    with pytest.raises(ProductInsightError, match="^INVALID_PRODUCT_INPUT$"):
        rank_products(value)  # type: ignore[arg-type] -- adversarial boundary


def test_bad_rows_names_and_numbers_never_echo_source() -> None:
    with pytest.raises(ProductInsightError, match="^INVALID_PRODUCT_ROW$"):
        rank_products(["PRIVATE"])  # type: ignore[list-item] -- adversarial boundary
    with pytest.raises(SalesTextError, match="^INVALID_PRODUCT_TEXT$"):
        rank_products([row(1, "", 1)])
    with pytest.raises(SalesKpiError, match="^INVALID_SALES_NUMBER$"):
        rank_products([row(1, "PRIVATE", True)])


def test_limit_applies_after_global_abc_and_tie_sorting() -> None:
    rows = [row(n, f"P{n:02d}", 100) for n in reversed(range(20))]
    all_rows = rank_products(rows, limit=100)
    assert rank_products(rows) == all_rows[:10]
    assert [r.key for r in all_rows] == sorted(r.key for r in all_rows)
    assert [r.abc_class for r in all_rows].count("A") == 16
    assert [r.abc_class for r in all_rows].count("B") == 3


def test_large_exact_values_and_half_up_share() -> None:
    result = rank_products([row(1, "A", MAX_PRICE_PAISA), row(2, "B", MAX_PRICE_PAISA)])
    assert [r.net_paisa for r in result] == [MAX_PRICE_PAISA, MAX_PRICE_PAISA]
    result = rank_products([row(1, "Large", 19999), row(2, "Small", 1)])
    assert result[1].share_basis_points == 1  # 0.5 basis point rounds up


def test_bounded_generator_consumption() -> None:
    def records() -> Iterator[ProductSale]:
        for n in range(100_002):
            assert n <= 100_000, "Read beyond limit plus sentinel"
            yield row(n, "A", 1)
    with pytest.raises(ProductInsightError, match="^SALES_ROW_LIMIT$"):
        rank_products(records())


def test_deterministic_randomized_revenue_oracle() -> None:
    rng = random.Random(410)
    for _ in range(20):
        rows = [row(n, f"P{n % 7}", rng.randrange(10000)) for n in range(50)]
        result = rank_products(rows)
        expected = {f"name:p{p}": sum(r.sale.unit_price_paisa for r in rows if r.product_name == f"P{p}") for p in range(7)}
        assert {r.key: r.net_paisa for r in result} == expected
        rng.shuffle(rows)
        assert rank_products(rows) == result
