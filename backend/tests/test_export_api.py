"""Exports: exact rows, formula safety, round trip into a new import, and isolation."""
import csv as csv_module
from decimal import Decimal
import io
import json

from httpx2 import Response
import pytest

from backend.app.export_api import csv_chunks, safe_text
from backend.app.sales_import import parse_sales_csv
from backend.tests.test_analytics_api import DATA, fixed_today, load, shop
from backend.tests.test_import_api import api, csv, owner
from backend.tests.test_private_sales_db import database
from backend.tests.test_verified_auth import Scenario, scenario
from backend.tests.test_workspace_onboarding import onboard_db


def export(api: Scenario, number: int, kind: str = "sales", **params: str) -> Response:
    return api.client.get(f"/v1/exports/{kind}", params={"range": "all", **params}, headers=api.headers(number))


def table(response: Response) -> list[dict[str, str]]:
    return list(csv_module.DictReader(io.StringIO(response.content.decode("utf-8-sig"), newline="")))


def test_csv_round_trips_into_the_importer(api: Scenario, shop: int) -> None:
    response = export(api, shop)
    assert response.headers["content-disposition"] == 'attachment; filename="sales-2026-10-01-to-2026-11-30.csv"'
    assert response.headers["cache-control"] == "no-store"
    assert response.content.startswith(b"\xef\xbb\xbf")
    exported, original = parse_sales_csv(response.content), parse_sales_csv((DATA / "sales.csv").read_bytes())

    def comparable(rows: tuple) -> list[tuple]:
        return sorted((r.line_id, r.order_id, r.order_date, r.product_name, r.sku, r.quantity, r.unit_price,
                       r.discount_amount) for r in rows)
    assert comparable(exported.rows) == comparable(original.rows)


def test_json_rows_and_metadata(api: Scenario, shop: int) -> None:
    body = json.loads(export(api, shop, format="json").content)
    assert (body["row_count"], len(body["rows"]), body["currency"], body["timezone"]) == (500, 500, "BDT", "Asia/Dhaka")
    net = sum(row["quantity"] * Decimal(row["unit_price"]) - Decimal(row["discount_amount"]) for row in body["rows"])
    assert str(net) == "526180.00"


def test_formulas_are_neutralized_in_csv_and_kept_in_json(api: Scenario, owner: int) -> None:
    load(api, owner, csv('+88,-1,2026-11-01,,"=HYPERLINK(""x"",""লাল, শাড়ি"")",@sku,1,5,0', "O2,L2,2026-11-01,,  ＝1+1,,1,5,0"))
    rows = table(export(api, owner))
    assert rows[0]["order_id"] == "'+88" and rows[0]["line_id"] == "'-1" and rows[0]["sku"] == "'@sku"
    assert rows[0]["product_name"] == '\'=HYPERLINK("x","লাল, শাড়ি")'
    assert (rows[0]["unit_price"], rows[1]["product_name"]) == ("5.00", "'＝1+1")
    kept = json.loads(export(api, owner, format="json").content)["rows"]
    assert (kept[0]["order_id"], kept[1]["source_product_name"]) == ("+88", "  ＝1+1")
    products = {row["item"] for row in table(export(api, owner, "report")) if row["section"] == "products" and row["item"]}
    assert products == {'\'=HYPERLINK("x","লাল, শাড়ি")', "'＝1+1"}


@pytest.mark.parametrize("value,expected", [
    (None, ""), ("Cap", "Cap"), ("T-shirt", "T-shirt"), ("=1", "'=1"), (" \t=1", "' \t=1"), ("\u200b@x", "'\u200b@x"),
    ("\tCap", "'\tCap"), ("＋1", "'＋1"), ("  ", "  "), ("শাড়ি", "শাড়ি"),
])
def test_safe_text(value: str | None, expected: str) -> None:
    assert safe_text(value) == expected


def test_chunks_keep_every_row() -> None:
    rows = [(str(number), "a,b") for number in range(1201)]
    chunks = list(csv_chunks(rows))
    assert len(chunks) == 3
    parsed = list(csv_module.reader(io.StringIO(b"".join(chunks).decode("utf-8-sig"), newline="")))
    assert [tuple(row) for row in parsed] == rows


def test_report_separates_actual_sales_from_estimates(api: Scenario, shop: int) -> None:
    rows = table(export(api, shop, "report", range="30d"))
    actual = {row["metric"]: row["value"] for row in rows if row["section"] == "summary"}
    screen = api.client.get("/v1/analytics/sales", headers=api.headers(shop)).json()
    assert actual["net_revenue_bdt"] == screen["kpis"]["net_revenue_bdt"]
    estimates = [row for row in rows if row["kind"] == "estimate"]
    assert len(estimates) == 7 and {row["section"] for row in estimates} == {"forecast"}
    assert sum(row["section"] == "net_revenue_by_day" for row in rows) == 30
    body = json.loads(export(api, shop, "report", range="30d", format="json").content)
    assert body["actual"] == screen and body["estimate"]["status"] == "available"


def test_empty_workspace_exports_headers_only(api: Scenario, owner: int) -> None:
    response = export(api, owner)
    assert table(response) == [] and response.content.decode("utf-8-sig").startswith("order_id,line_id")
    assert json.loads(export(api, owner, format="json").content)["rows"] == []
    assert any(row["value"] == "NO_SALES" for row in table(export(api, owner, "report")))


@pytest.mark.parametrize("kind", ["sales", "report"])
def test_access_and_validation(api: Scenario, shop: int, kind: str) -> None:
    assert api.client.get(f"/v1/exports/{kind}").status_code == 401
    assert "Cotton Panjabi" not in export(api, 1, kind).text
    assert export(api, shop, kind, format="xlsx").status_code == 422
    assert export(api, shop, kind, start_date="2026-11-01", end_date="2026-11-02").status_code == 422
