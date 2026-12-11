"""Sales CSV header contract (PRD 8.1); byte/row parsing is a separate gate."""
from collections.abc import Sequence

SALES_HEADERS = (
    "order_id", "line_id", "order_date", "order_time", "product_name",
    "sku", "quantity", "unit_price", "discount_amount",
)
_REQUIRED = frozenset(SALES_HEADERS) - {"order_time", "sku", "discount_amount"}
_ALIASES = {
    "order_number": "order_id", "line_number": "line_id", "date": "order_date",
    "time": "order_time", "product": "product_name", "qty": "quantity",
    "price": "unit_price", "discount": "discount_amount",
}
MAX_HEADER_LENGTH = 100


class SalesHeaderError(ValueError):
    """A bounded error code with no uploaded text in its message."""


def canonical_sales_headers(headers: Sequence[str]) -> tuple[str, ...]:
    """Validate decoded headers and preserve order for subsequent row mapping.

    UTF-8/BOM decoding belongs to the bounded upload parser. Only ASCII header
    names and surrounding spaces are accepted here; controls are not trimmed.
    """
    if isinstance(headers, (str, bytes)) or not isinstance(headers, Sequence):
        raise SalesHeaderError("CSV_HEADER_CONTAINER")
    if not 1 <= len(headers) <= len(SALES_HEADERS):
        raise SalesHeaderError("CSV_HEADER_COUNT")
    canonical: list[str] = []
    for header in headers:
        if (
            not isinstance(header, str) or len(header) > MAX_HEADER_LENGTH
            or not header.isascii()
            or any(ord(char) < 32 or ord(char) == 127 for char in header)
        ):
            raise SalesHeaderError("CSV_INVALID_HEADER")
        key = header.strip().casefold()
        key = _ALIASES.get(key, key)
        if key not in SALES_HEADERS:
            raise SalesHeaderError("CSV_UNKNOWN_HEADER")
        if key in canonical:
            raise SalesHeaderError("CSV_DUPLICATE_HEADER")
        canonical.append(key)
    if not _REQUIRED.issubset(canonical):
        raise SalesHeaderError("CSV_MISSING_HEADER")
    return tuple(canonical)
