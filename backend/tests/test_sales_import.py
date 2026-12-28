"""Sales CSV parser: golden fixture, every rejection path and normalization disclosure."""
from decimal import Decimal
import json
from pathlib import Path

import pytest

from backend.app import sales_import
from backend.app.sales_import import MAX_ISSUES, SalesImportError, parse_sales_csv

DATA = Path(__file__).resolve().parents[2] / "data"
HEADER = "order_id,line_id,order_date,order_time,product_name,sku,quantity,unit_price,discount_amount\n"


def csv(*rows: str) -> bytes:
    return (HEADER + "\n".join(rows) + "\n").encode()


def rejected(data: bytes) -> SalesImportError:
    with pytest.raises(SalesImportError) as caught:
        parse_sales_csv(data)
    return caught.value


def codes(data: bytes) -> list[tuple[int, str | None, str]]:
    return [(issue.row, issue.field, issue.code) for issue in rejected(data).issues]


def test_golden_fixture_totals() -> None:
    parsed = parse_sales_csv((DATA / "sales.csv").read_bytes())
    expected = json.loads((DATA / "sales_expected.json").read_text())["all"]
    net = sum(row.quantity * Decimal(row.unit_price) - Decimal(row.discount_amount) for row in parsed.rows)
    assert (len(parsed.rows), str(net)) == (expected["lines"], expected["net_revenue"])
    assert len({row.order_id for row in parsed.rows}) == expected["orders"]


@pytest.mark.parametrize("name,expected", [
    ("negative_quantity", [(2, "quantity", "INVALID_QUANTITY")]),
    ("excess_discount", [(2, "discount_amount", "DISCOUNT_EXCEEDS_GROSS")]),
    ("invalid_date", [(2, "order_date", "INVALID_DATE")]),
    ("duplicate_line", [(3, "line_id", "DUPLICATE_LINE_ID")]),
    ("conflicting_order_time", [(3, "order_time", "CONFLICTING_ORDER_TIME")]),
    ("scientific_money", [(2, "unit_price", "INVALID_PRICE")]),
])
def test_invalid_row_fixtures(name: str, expected: list[tuple[int, str, str]]) -> None:
    assert codes((DATA / "invalid" / f"{name}.csv").read_bytes()) == expected


@pytest.mark.parametrize("data,code", [
    ((DATA / "invalid/duplicate_header.csv").read_bytes(), "CSV_DUPLICATE_HEADER"),
    ((DATA / "invalid/malformed_quote.csv").read_bytes(), "CSV_MALFORMED"),
    ((DATA / "invalid/invalid_utf8.csv").read_bytes(), "CSV_ENCODING"),
    (b"", "CSV_EMPTY"), (HEADER.encode(), "CSV_NO_ROWS"), (HEADER.encode() + b"\n\n", "CSV_NO_ROWS"),
    (HEADER.encode() + b"a\0b", "CSV_NUL_BYTE"),
    (HEADER.encode("utf-16"), "CSV_NUL_BYTE"),
    (b"order_id;line_id\n1;2\n", "CSV_UNKNOWN_HEADER"),
    (b"x" * (sales_import.MAX_FILE_BYTES + 1), "CSV_TOO_LARGE"),
])
def test_invalid_files(data: bytes, code: str) -> None:
    error = rejected(data)
    assert (error.code, error.issues) == (code, ())


def test_row_limit_boundary() -> None:
    rows = [f"O{n},L{n},2026-11-01,,Cap,,1,1.00,0" for n in range(10_001)]
    assert len(parse_sales_csv(csv(*rows[:-1])).rows) == 10_000
    assert rejected(csv(*rows)).code == "CSV_ROW_LIMIT"


@pytest.mark.parametrize("row,field,code", [
    (",L1,2026-11-01,,Cap,,1,1,0", "order_id", "INVALID_IDENTIFIER"),
    ("O1,L\u200b1,2026-11-01,,Cap,,1,1,0", "line_id", "INVALID_IDENTIFIER"),
    ("O1,L1,2026-02-30,,Cap,,1,1,0", "order_date", "INVALID_DATE"),
    ("O1,L1,২০২৬-11-01,,Cap,,1,1,0", "order_date", "INVALID_DATE"),
    ("O1,L1,2026-11-01,24:00,Cap,,1,1,0", "order_time", "INVALID_TIME"),
    ("O1,L1,2026-11-01,2pm,Cap,,1,1,0", "order_time", "INVALID_TIME"),
    ("O1,L1,2026-11-01,,   ,,1,1,0", "product_name", "INVALID_PRODUCT_NAME"),
    (f"O1,L1,2026-11-01,,{'x' * 201},,1,1,0", "product_name", "INVALID_PRODUCT_NAME"),
    (f"O1,L1,2026-11-01,,Cap,{'x' * 101},1,1,0", "sku", "INVALID_SKU"),
    ("O1,L1,2026-11-01,,Cap,,0,1,0", "quantity", "INVALID_QUANTITY"),
    ("O1,L1,2026-11-01,,Cap,,10001,1,0", "quantity", "INVALID_QUANTITY"),
    ("O1,L1,2026-11-01,,Cap,,1.0,1,0", "quantity", "INVALID_QUANTITY"),
    ("O1,L1,2026-11-01,,Cap,,1,-1,0", "unit_price", "INVALID_PRICE"),
    ("O1,L1,2026-11-01,,Cap,,1,1.005,0", "unit_price", "INVALID_PRICE"),
    ("O1,L1,2026-11-01,,Cap,,1,1000000000.01,0", "unit_price", "INVALID_PRICE"),
    ("O1,L1,2026-11-01,,Cap,,1,NaN,0", "unit_price", "INVALID_PRICE"),
    ("O1,L1,2026-11-01,,Cap,,1,1,x", "discount_amount", "INVALID_DISCOUNT"),
    ("O1,L1,2026-11-01,,Cap,,1,1", None, "WRONG_COLUMN_COUNT"),
    (f"O1,L1,2026-11-01,,{'x' * 4097},,1,1,0", None, "FIELD_TOO_LONG"),
])
def test_single_row_rejections(row: str, field: str | None, code: str) -> None:
    assert codes(csv(row)) == [(2, field, code)]


def test_order_consistency_and_time_fill() -> None:
    assert codes(csv("O1,L1,2026-11-01,,Cap,,1,1,0", "O1,L2,2026-11-02,,Cap,,1,1,0")) == [
        (3, "order_date", "CONFLICTING_ORDER_DATE")]
    rows = parse_sales_csv(csv("O1,L1,2026-11-01,,Cap,,1,1,0", "O1,L2,2026-11-01,14:30,Cap,,1,1,0",
                               "O1,L3,2026-11-01,14:30:00,Cap,,1,1,0")).rows
    assert [row.order_time for row in rows] == [None, "14:30:00", "14:30:00"]  # reported, never invented


def test_issue_list_is_bounded_but_count_is_exact() -> None:
    error = rejected(csv(*[f"O{n},L{n},bad,,Cap,,1,1,0" for n in range(80)]))
    assert (error.issue_count, len(error.issues)) == (80, MAX_ISSUES)


def test_errors_never_contain_uploaded_text() -> None:
    error = rejected(csv("O1,L1,PRIVATE-VALUE,,Cap,,1,1,0"))
    assert "PRIVATE" not in str(error) + repr(error.issues)


def test_normalization_is_disclosed_and_original_kept() -> None:
    data = ("\ufeffOrder_Number,line_number,Date,Product,sku,qty,price\r\n"
            " 007 ,001,2026-11-01,\"  লাল   শাড়ি \", ab ,2,550\r\n\r\n"
            "007,002,2026-11-01,=SUM(A1),,1,0.5\r\n").encode()
    parsed = parse_sales_csv(data)
    first, second = parsed.rows
    assert (first.order_id, first.line_id, first.product_name, first.sku) == ("007", "001", "লাল শাড়ি", "ab")
    assert (first.source_product_name, first.source_sku) == ("  লাল   শাড়ি ", " ab ")
    assert (first.unit_price, first.discount_amount) == ("550.00", "0.00")
    assert (second.row_number, second.product_name, second.source_product_name) == (3, "=SUM(A1)", None)
    counts = parsed.transformations
    assert (counts.product_names_normalized, counts.skus_normalized, counts.discounts_defaulted,
            counts.lines_without_time) == (1, 1, 2, 2)


def test_hash_ignores_encoding_but_not_values() -> None:
    row = "O1,L1,2026-11-01,,Cap,,1,1.00,0.00"
    base = parse_sales_csv(csv(row)).content_hash
    assert parse_sales_csv(b"\xef\xbb\xbf" + csv(row).replace(b"\n", b"\r\n")).content_hash == base
    assert parse_sales_csv(csv(row.replace("1.00", "1.01"))).content_hash != base
