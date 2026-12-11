"""In-memory synthetic headers; existing CSV fixtures remain byte-exact."""
import pytest

from backend.app.sales_headers import (
    MAX_HEADER_LENGTH, SALES_HEADERS, SalesHeaderError, canonical_sales_headers,
)

REQUIRED = ("order_id", "line_id", "order_date", "product_name", "quantity", "unit_price")


def test_canonical_and_reordered_headers_preserve_column_mapping() -> None:
    assert canonical_sales_headers(SALES_HEADERS) == SALES_HEADERS
    reverse = tuple(reversed(SALES_HEADERS))
    assert canonical_sales_headers(reverse) == reverse
    assert canonical_sales_headers(REQUIRED) == REQUIRED


@pytest.mark.parametrize("alias,canonical", [
    ("order_number", "order_id"), ("line_number", "line_id"),
    ("date", "order_date"), ("time", "order_time"), ("product", "product_name"),
    ("qty", "quantity"), ("price", "unit_price"), ("discount", "discount_amount"),
])
def test_every_documented_alias(alias: str, canonical: str) -> None:
    headers = [alias if name == canonical else name for name in SALES_HEADERS]
    assert canonical_sales_headers(headers) == SALES_HEADERS


def test_whitespace_case_and_idempotence() -> None:
    headers = [f"  {name.upper()} " for name in SALES_HEADERS]
    result = canonical_sales_headers(headers)
    assert result == SALES_HEADERS
    assert canonical_sales_headers(result) == result


@pytest.mark.parametrize("missing", REQUIRED)
def test_each_required_column_is_required(missing: str) -> None:
    with pytest.raises(SalesHeaderError, match="^CSV_MISSING_HEADER$"):
        canonical_sales_headers([name for name in SALES_HEADERS if name != missing])


@pytest.mark.parametrize("duplicate", ["quantity", "qty", " QTY "])
def test_duplicate_aliases_are_not_silently_overwritten(duplicate: str) -> None:
    with pytest.raises(SalesHeaderError, match="^CSV_DUPLICATE_HEADER$"):
        canonical_sales_headers([*REQUIRED, duplicate])


@pytest.mark.parametrize("invalid", ["customer_email", "", "amount"])
def test_unknown_headers_are_rejected_without_echo(invalid: str) -> None:
    with pytest.raises(SalesHeaderError) as error:
        canonical_sales_headers([*REQUIRED, invalid])
    assert str(error.value) == "CSV_UNKNOWN_HEADER"


@pytest.mark.parametrize("invalid", [
    "\x00sku", "sku\n", "sku\t", "sku\x7f", "\ufeffsku", "\u09a8\u09be\u09ae",
    "s" * (MAX_HEADER_LENGTH + 1), None, 3,
])
def test_invalid_names_and_types(invalid: object) -> None:
    with pytest.raises(SalesHeaderError, match="^CSV_INVALID_HEADER$"):
        canonical_sales_headers([*REQUIRED, invalid])


def test_header_length_limit() -> None:
    at_limit = " " * (MAX_HEADER_LENGTH - len("sku")) + "sku"
    assert canonical_sales_headers([*REQUIRED, at_limit])[-1] == "sku"


@pytest.mark.parametrize("headers", [[], ["sku"] * 10])
def test_header_count_bounds(headers: list[str]) -> None:
    with pytest.raises(SalesHeaderError, match="^CSV_HEADER_COUNT$"):
        canonical_sales_headers(headers)


@pytest.mark.parametrize("headers", ["order_id", b"order_id", None, iter(REQUIRED)])
def test_reject_invalid_containers(headers: object) -> None:
    with pytest.raises(SalesHeaderError, match="^CSV_HEADER_CONTAINER$"):
        canonical_sales_headers(headers)
