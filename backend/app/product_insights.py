"""Deterministic product rankings/ABC over one authorized canonical snapshot."""
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from backend.app.sales_cleaning import clean_product_text, product_key
from backend.app.sales_kpis import MAX_SALES_LINES, SalesLine, aggregate_sales


class ProductInsightError(ValueError):
    """Safe bounded code; never includes original product text."""


@dataclass(frozen=True, slots=True)
class ProductSale:
    sale: SalesLine
    product_name: str
    sku: str | None = None


@dataclass(frozen=True, slots=True)
class ProductInsight:
    key: str
    name: str
    net_paisa: int
    units_sold: int
    order_count: int
    share_basis_points: int | None
    abc_class: Literal["A", "B", "C"] | None


def rank_products(rows: Iterable[ProductSale], *, limit: int = 10) -> tuple[ProductInsight, ...]:
    """Rank every product, then return the first `limit`."""
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ProductInsightError("INVALID_PRODUCT_LIMIT")
    return rank_all_products(rows)[:limit]


def rank_all_products(rows: Iterable[ProductSale]) -> tuple[ProductInsight, ...]:
    """Rank and classify all products; cutoff-crossing item stays in prior class.

    Shares round half-up independently and need not sum to 10,000 basis points.
    An all-zero snapshot has undefined shares/ABC, represented by None. No HTTP,
    auth, persistence or causal recommendation is implemented by this function.
    """
    if isinstance(rows, (str, bytes)) or not isinstance(rows, Iterable):
        raise ProductInsightError("INVALID_PRODUCT_INPUT")
    sales: list[SalesLine] = []
    groups: dict[str, list[SalesLine]] = {}
    names: dict[str, str] = {}
    for index, row in enumerate(rows):
        if index >= MAX_SALES_LINES:
            raise ProductInsightError("SALES_ROW_LIMIT")
        if not isinstance(row, ProductSale):
            raise ProductInsightError("INVALID_PRODUCT_ROW")
        key = product_key(row.product_name, row.sku)
        name = clean_product_text(row.product_name)
        names[key] = min(names.get(key, name), name)
        groups.setdefault(key, []).append(row.sale)
        sales.append(row.sale)
    # Also rejects duplicate line IDs across DIFFERENT product groups.
    total = aggregate_sales(sales).net_paisa
    metrics = {key: aggregate_sales(lines) for key, lines in groups.items()}
    ordered = sorted(metrics, key=lambda key: (-metrics[key].net_paisa, key))
    result: list[ProductInsight] = []
    cumulative = 0
    for key in ordered:
        values = metrics[key]
        classification: Literal["A", "B", "C"] | None = None
        share = None
        if total:
            classification = "A" if cumulative * 100 < total * 80 else (
                "B" if cumulative * 100 < total * 95 else "C"
            )
            share = (2 * values.net_paisa * 10_000 + total) // (2 * total)
        result.append(ProductInsight(key, names[key], values.net_paisa,
                                     values.units_sold, values.order_count, share, classification))
        cumulative += values.net_paisa
    return tuple(result)
