"""Deterministic sales text normalization; never silently drop a sales row."""
from collections.abc import Sequence
import unicodedata

MAX_RAW_TEXT = 4096
MAX_DISPLAY_CANDIDATES = 100_000


class SalesTextError(ValueError):
    """Safe machine-readable validation code, without customer text."""


def clean_identifier(value: str) -> str:
    """Trim order/line IDs; retain case and leading zeros, reject controls."""
    if not isinstance(value, str) or len(value) > MAX_RAW_TEXT:
        raise SalesTextError("INVALID_IDENTIFIER")
    if any(unicodedata.category(char) in {"Cc", "Cf", "Cs"} for char in value):
        raise SalesTextError("INVALID_IDENTIFIER")
    cleaned = value.strip()
    if not 1 <= len(cleaned) <= 100:
        raise SalesTextError("INVALID_IDENTIFIER")
    return cleaned


def _normalize_text(value: str, limit: int, *, allow_blank: bool = False) -> str:
    """Bound raw text before NFC/whitespace normalization; retain Bangla joiners."""
    if not isinstance(value, str) or len(value) > MAX_RAW_TEXT:
        raise SalesTextError("INVALID_PRODUCT_TEXT")
    if any(
        unicodedata.category(char) == "Cs"
        or (unicodedata.category(char) == "Cc" and not char.isspace())
        for char in value
    ):
        raise SalesTextError("INVALID_PRODUCT_TEXT")
    cleaned = " ".join(unicodedata.normalize("NFC", value).split())
    if (not cleaned and not allow_blank) or len(cleaned) > limit:
        raise SalesTextError("INVALID_PRODUCT_TEXT")
    return cleaned


def clean_product_text(value: str) -> str:
    """Return a normalized display name, without discarding the caller's original."""
    return _normalize_text(value, 200)


def clean_sku(value: str) -> str | None:
    """Return a normalized SKU, or None when the optional value is blank."""
    return _normalize_text(value, 100, allow_blank=True) or None


def product_key(product_name: str, sku: str | None = None) -> str:
    """Return a canonical, casefolded key in disjoint SKU/name namespaces."""
    name = clean_product_text(product_name)
    normalized_sku = "" if sku is None else _normalize_text(sku, 100, allow_blank=True)
    namespace, text = ("sku", normalized_sku) if normalized_sku else ("name", name)
    return f"{namespace}:{unicodedata.normalize('NFC', text.casefold())}"


def preferred_product_name(names: Sequence[str]) -> str:
    """Choose the lexicographically smallest normalized display name for a key."""
    if (
        isinstance(names, (str, bytes)) or not isinstance(names, Sequence)
        or not 1 <= len(names) <= MAX_DISPLAY_CANDIDATES
    ):
        raise SalesTextError("INVALID_DISPLAY_NAMES")
    return min(clean_product_text(name) for name in names)
