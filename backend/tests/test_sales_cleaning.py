"""Synthetic Unicode/identifier cases for PRD 8.1."""
import pytest

from backend.app.sales_cleaning import (
    MAX_DISPLAY_CANDIDATES, MAX_RAW_TEXT, SalesTextError, clean_identifier,
    clean_product_text, preferred_product_name, product_key,
)


def test_identifier_preserves_case_and_leading_zeroes() -> None:
    assert clean_identifier("  000AbC  ") == "000AbC"
    assert clean_identifier("000AbC") != clean_identifier("000abc")
    assert clean_identifier("x" * 100) == "x" * 100


@pytest.mark.parametrize("value", [
    "", " ", "x" * 101, "x" * (MAX_RAW_TEXT + 1), "\t001", "001\n",
    "00\x001", "00\u200b1", "00\ud8001", 12, None,
])
def test_identifier_validation(value: object) -> None:
    with pytest.raises(SalesTextError, match="^INVALID_IDENTIFIER$"):
        clean_identifier(value)


def test_product_unicode_whitespace_and_idempotence() -> None:
    original = "  Cafe\u0301\t  Shirt\n"
    normalized = clean_product_text(original)
    assert normalized == "Caf\u00e9 Shirt"
    assert original == "  Cafe\u0301\t  Shirt\n"
    assert clean_product_text(normalized) == normalized
    bangla = "\u09b8\u09c1\u09a4\u09bf \u09aa\u09be\u099e\u09cd\u099c\u09be\u09ac\u09bf"
    assert clean_product_text(f"  {bangla}  ") == bangla
    assert clean_product_text("\u0995\u09cd\u200d\u09b7") == "\u0995\u09cd\u200d\u09b7"


@pytest.mark.parametrize("value", [
    "", "  ", "x" * 201, " " * (MAX_RAW_TEXT + 1), "private\x00text",
    "private\x7ftext", "\ud800", 42, None,
])
def test_invalid_product_text_is_not_echoed(value: object) -> None:
    with pytest.raises(SalesTextError, match="^INVALID_PRODUCT_TEXT$"):
        clean_product_text(value)


def test_product_length_boundaries() -> None:
    assert clean_product_text("x" * 200) == "x" * 200
    assert clean_product_text(" " * (MAX_RAW_TEXT - 1) + "x") == "x"


def test_namespaces_and_unicode_casefold() -> None:
    assert product_key("  T-Shirt ") == "name:t-shirt"
    assert product_key("Other", "  T-SHIRT ") == "sku:t-shirt"
    assert product_key("T-Shirt") != product_key("Other", "T-Shirt")
    assert product_key("Stra\u00dfe") == product_key("STRASSE")
    assert product_key("Cafe\u0301") == product_key("Caf\u00e9")
    assert product_key("Shirt", "001") == "sku:001"
    assert product_key("Shirt", "x" * 100) == "sku:" + "x" * 100


@pytest.mark.parametrize("sku", [None, "", "  ", "\t"])
def test_blank_sku_uses_name_namespace(sku: str | None) -> None:
    assert product_key("Shirt", sku) == "name:shirt"


@pytest.mark.parametrize("sku", ["x" * 101, " " * (MAX_RAW_TEXT + 1), "\x00", 7])
def test_bad_sku_not_silently_treated_as_absent(sku: object) -> None:
    with pytest.raises(SalesTextError, match="^INVALID_PRODUCT_TEXT$"):
        product_key("Shirt", sku)


def test_invalid_name_rejected_even_with_sku() -> None:
    with pytest.raises(SalesTextError):
        product_key("", "sku-1")


def test_display_selection_is_stable() -> None:
    names = ["  cotton Shirt ", "Cotton\tShirt", "Cotton Shirt"]
    assert preferred_product_name(names) == "Cotton Shirt"
    assert preferred_product_name(list(reversed(names))) == "Cotton Shirt"
    assert preferred_product_name(["Caf\u00e9", "Cafe\u0301"]) == "Caf\u00e9"


@pytest.mark.parametrize("names", [[], "Shirt", None, ["x"] * (MAX_DISPLAY_CANDIDATES + 1)])
def test_display_collection_limits(names: object) -> None:
    with pytest.raises(SalesTextError, match="^INVALID_DISPLAY_NAMES$"):
        preferred_product_name(names)


def test_display_candidate_validation() -> None:
    with pytest.raises(SalesTextError, match="^INVALID_PRODUCT_TEXT$"):
        preferred_product_name(["ok", "\x00"])
