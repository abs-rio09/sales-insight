"""Strict, bounded sales CSV parsing (PRD F04/8.1, SEC-06). Pure: no I/O or logging.

The whole file is rejected if any row is invalid. Issues carry a row number, field
and code only, never uploaded text.
"""
from collections.abc import Callable
import csv
from dataclasses import dataclass
from datetime import date, time
from decimal import Decimal
import hashlib
import io
import json
import re

import pandas as pd

from backend.app.sales_cleaning import (
    MAX_RAW_TEXT, SalesTextError, clean_identifier, clean_product_text, clean_sku, product_key,
)
from backend.app.sales_headers import SalesHeaderError, canonical_sales_headers

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_ROWS = 10_000
MAX_ISSUES = 50
MAX_PRICE = Decimal("1000000000.00")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_TIME = re.compile(r"[0-9]{2}:[0-9]{2}(:[0-9]{2})?")
_QUANTITY = re.compile(r"[0-9]{1,5}")
_MONEY = re.compile(r"[0-9]{1,14}(\.[0-9]{1,2})?")


@dataclass(frozen=True, slots=True)
class RowIssue:
    """`row` is the spreadsheet row: the header is row 1."""
    row: int
    field: str | None
    code: str


class SalesImportError(ValueError):
    """The entire file is rejected; `issues` is truncated to MAX_ISSUES."""

    def __init__(self, code: str, issues: tuple[RowIssue, ...] = (), issue_count: int = 0) -> None:
        super().__init__(code)
        self.code = code
        self.issues = issues
        self.issue_count = issue_count


@dataclass(frozen=True, slots=True)
class ImportRow:
    row_number: int  # 1-based data row; spreadsheet row is row_number + 1
    order_id: str
    line_id: str
    order_date: str
    order_time: str | None
    product_name: str
    product_key: str
    sku: str | None
    quantity: int
    unit_price: str
    discount_amount: str
    source_product_name: str | None
    source_sku: str | None

    def as_json(self) -> dict[str, object]:
        return {name: getattr(self, name) for name in self.__slots__}


@dataclass(frozen=True, slots=True)
class Transformations:
    """Disclosed counts of every value changed or defaulted by normalization."""
    product_names_normalized: int
    skus_normalized: int
    discounts_defaulted: int
    lines_without_time: int


@dataclass(frozen=True, slots=True)
class ParsedImport:
    rows: tuple[ImportRow, ...]
    content_hash: str
    transformations: Transformations


def _day(value: str) -> str:
    if not _DATE.fullmatch(value):
        raise ValueError
    return date.fromisoformat(value).isoformat()


def _clock(value: str) -> str | None:
    if not value:
        return None
    if not _TIME.fullmatch(value):
        raise ValueError
    return time.fromisoformat(value).isoformat()


def _quantity(value: str) -> int:
    if not _QUANTITY.fullmatch(value) or not 1 <= int(value) <= 10_000:
        raise ValueError
    return int(value)


def _money(value: str) -> Decimal:
    if not _MONEY.fullmatch(value):
        raise ValueError
    return Decimal(value).quantize(Decimal("0.01"))


def _price(value: str) -> Decimal:
    amount = _money(value)
    if amount > MAX_PRICE:
        raise ValueError
    return amount


def _records(data: bytes) -> tuple[tuple[str, ...], list[tuple[int, list[str]]]]:
    """Decode and tokenize. Returns canonical headers and (data row, cells) pairs."""
    if len(data) > MAX_FILE_BYTES:
        raise SalesImportError("CSV_TOO_LARGE")
    if b"\0" in data:
        raise SalesImportError("CSV_NUL_BYTE")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise SalesImportError("CSV_ENCODING") from None
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    records: list[tuple[int, list[str]]] = []
    try:
        header = next(reader, None)
        if not header:
            raise SalesImportError("CSV_EMPTY")
        try:
            headers = canonical_sales_headers(header)
        except SalesHeaderError as exc:
            raise SalesImportError(str(exc)) from None
        for number, cells in enumerate(reader, start=1):
            if number > MAX_ROWS:
                raise SalesImportError("CSV_ROW_LIMIT")
            if cells:  # A physically empty line has no cells and is not a sales row.
                records.append((number, cells))
    except csv.Error:
        raise SalesImportError("CSV_MALFORMED") from None
    if not records:
        raise SalesImportError("CSV_NO_ROWS")
    return headers, records


class _Issues:
    def __init__(self) -> None:
        self.items: list[RowIssue] = []
        self.count = 0

    def add(self, row_number: int, field: str | None, code: str) -> None:
        self.count += 1
        if len(self.items) < MAX_ISSUES:
            self.items.append(RowIssue(row_number + 1, field, code))

    def raise_if_any(self) -> None:
        if self.count:
            ordered = tuple(sorted(self.items, key=lambda i: (i.row, i.field or "", i.code)))
            raise SalesImportError("CSV_INVALID", ordered, self.count)


def _parse_row(number: int, cells: dict[str, str], issues: _Issues) -> ImportRow | None:
    failed = False

    def check[T](field: str, code: str, convert: Callable[[str], T]) -> T | None:
        nonlocal failed
        try:
            return convert(cells.get(field, ""))
        except (SalesTextError, ValueError):
            failed = True
            issues.add(number, field, code)
            return None

    order_id = check("order_id", "INVALID_IDENTIFIER", clean_identifier)
    line_id = check("line_id", "INVALID_IDENTIFIER", clean_identifier)
    order_date = check("order_date", "INVALID_DATE", lambda v: _day(v.strip(" ")))
    order_time = check("order_time", "INVALID_TIME", lambda v: _clock(v.strip(" ")))
    name = check("product_name", "INVALID_PRODUCT_NAME", clean_product_text)
    sku = check("sku", "INVALID_SKU", clean_sku)
    quantity = check("quantity", "INVALID_QUANTITY", lambda v: _quantity(v.strip(" ")))
    price = check("unit_price", "INVALID_PRICE", lambda v: _price(v.strip(" ")))
    discount = check("discount_amount", "INVALID_DISCOUNT", lambda v: _money(v.strip(" ") or "0"))
    if (failed or order_id is None or line_id is None or order_date is None or name is None
            or quantity is None or price is None or discount is None):
        return None
    if discount > quantity * price:
        issues.add(number, "discount_amount", "DISCOUNT_EXCEEDS_GROSS")
        return None
    raw_name, raw_sku = cells["product_name"], cells.get("sku", "")
    return ImportRow(number, order_id, line_id, order_date, order_time, name, product_key(name, sku),
                     sku, quantity, str(price), str(discount),
                     raw_name if raw_name != name else None,
                     raw_sku if raw_sku != (sku or "") else None)


def _check_across_rows(rows: list[ImportRow], issues: _Issues) -> None:
    """Unique line IDs, and one date and at most one distinct time per order."""
    frame = pd.DataFrame([(r.row_number, r.order_id, r.line_id, r.order_date, r.order_time) for r in rows],
                         columns=["row", "order_id", "line_id", "order_date", "order_time"], dtype=object)
    by_order = frame.groupby("order_id", sort=False)
    first_time = by_order["order_time"].transform("first")  # skips missing times
    problems = (
        (frame["line_id"].duplicated(), "line_id", "DUPLICATE_LINE_ID"),
        (frame["order_date"] != by_order["order_date"].transform("first"), "order_date", "CONFLICTING_ORDER_DATE"),
        (frame["order_time"].notna() & (frame["order_time"] != first_time), "order_time", "CONFLICTING_ORDER_TIME"),
    )
    for mask, field, code in problems:
        for row_number in frame.loc[mask, "row"]:
            issues.add(int(row_number), field, code)


def parse_sales_csv(data: bytes) -> ParsedImport:
    """Return every row normalized, or raise SalesImportError for the whole file."""
    headers, records = _records(data)
    issues = _Issues()
    rows: list[ImportRow] = []
    for number, cells in records:
        if len(cells) != len(headers):
            issues.add(number, None, "WRONG_COLUMN_COUNT")
            continue
        if any(len(cell) > MAX_RAW_TEXT for cell in cells):
            issues.add(number, None, "FIELD_TOO_LONG")
            continue
        row = _parse_row(number, dict(zip(headers, cells)), issues)
        if row is not None:
            rows.append(row)
    if rows:
        _check_across_rows(rows, issues)
    issues.raise_if_any()

    has_discount = "discount_amount" in headers
    discount_at = headers.index("discount_amount") if has_discount else 0
    canonical = json.dumps([row.as_json() for row in rows], ensure_ascii=False,
                           sort_keys=True, separators=(",", ":"))
    return ParsedImport(
        rows=tuple(rows),
        content_hash=hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        transformations=Transformations(
            product_names_normalized=sum(row.source_product_name is not None for row in rows),
            skus_normalized=sum(row.source_sku is not None for row in rows),
            discounts_defaulted=(sum(not cells[discount_at].strip(" ") for _, cells in records)
                                 if has_discount else len(rows)),
            lines_without_time=sum(row.order_time is None for row in rows),
        ),
    )
