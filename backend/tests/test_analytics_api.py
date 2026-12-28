"""Analytics over real PostgreSQL, compared with the independently generated golden file."""
from collections.abc import Iterator
from datetime import date, time, timedelta
import json
from time import perf_counter

from httpx2 import Response
import pytest

from backend.app import analytics_api
from backend.app.sales_analytics import SaleRecord, Window, build_overview, covered_history
from backend.app.sales_kpis import SalesLine
from backend.tests.test_import_api import DATA, api, commit, csv, line, owner, upload
from backend.tests.test_private_sales_db import Database, database
from backend.tests.test_verified_auth import Scenario, scenario
from backend.tests.test_workspace_onboarding import add_user, onboard_db

GOLDEN = json.loads((DATA / "sales_expected.json").read_text())


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(analytics_api, "dhaka_today", lambda: date(2026, 11, 30))


def load(api: Scenario, number: int, data: bytes) -> str:
    body = upload(api, number, data).json()
    assert commit(api, number, body).status_code == 200
    return body["import_id"]


def sales(api: Scenario, number: int, **params: str) -> Response:
    return api.client.get("/v1/analytics/sales", params=params, headers=api.headers(number))


@pytest.fixture
def shop(api: Scenario, owner: int) -> int:
    load(api, owner, (DATA / "sales.csv").read_bytes())
    return owner


@pytest.mark.parametrize("params,golden", [
    ({"range": "all"}, GOLDEN["all"]),
    ({"start_date": "2026-11-01", "end_date": "2026-11-30"}, GOLDEN["30"]),
    ({}, GOLDEN["30"]),
    ({"range": "7d"}, GOLDEN["7"]),
])
def test_golden_periods(api: Scenario, shop: int, params: dict[str, str], golden: dict[str, object]) -> None:
    response = sales(api, shop, **params)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    kpis = body["kpis"]
    assert (kpis["net_revenue_bdt"], kpis["orders"], kpis["units_sold"], kpis["average_order_value_bdt"]) == (
        golden["net_revenue"], golden["orders"], golden["units"], golden["aov"])
    assert [(point["bucket"], point["net_revenue_bdt"]) for point in body["series"]] == [
        (day["date"], day["revenue"]) for day in golden["daily"]]
    assert (body["range"]["start_date"], body["range"]["end_date"]) == (golden["start_date"], golden["end_date"])
    assert [(item["name"], item["net_revenue_bdt"], item["units_sold"]) for item in body["products"]] == [
        (item["name"], item["revenue"], item["units"]) for item in golden["products"]]
    for ours, theirs in (("weekdays", "weekday"), ("hours", "hour")):
        assert [(item["value"], item["net_revenue_bdt"]) for item in body[ours]["buckets"]] == [
            (item["bucket"], item["revenue"]) for item in golden[theirs]]
        assert body[ours]["peaks"] == golden[f"peak_{theirs}"]["ties"]
    assert (body["hours"]["lines_covered"], body["hours"]["lines_total"]) == (
        golden["hourly_coverage"]["lines"], golden["lines"])
    if params.get("range") == "all":
        assert body["previous"] is None
    else:
        assert body["previous"]["net_revenue_change_percent"] == golden["revenue_change_pct"]


def test_empty_workspace(api: Scenario, owner: int) -> None:
    body = sales(api, owner).json()
    assert body["kpis"]["net_revenue_bdt"] == "0.00" and len(body["series"]) == 30
    assert (body["products"], body["abc"], body["weekdays"]["peaks"], body["hours"]["peaks"]) == ([], [], [], [])
    assert body["previous"]["net_revenue_change_percent"] is None
    everything = sales(api, owner, range="all").json()
    assert (everything["range"]["start_date"], everything["series"]) == (None, [])
    forecast = api.client.get("/v1/analytics/forecast", headers=api.headers(owner)).json()
    assert (forecast["status"], forecast["reason"]) == ("unavailable", "NO_SALES")


@pytest.mark.parametrize("params", [
    {"range": "31d"}, {"range": "7d", "start_date": "2026-11-01", "end_date": "2026-11-02"},
    {"start_date": "2026-11-01"}, {"start_date": "2026-11-02", "end_date": "2026-11-01"},
    {"start_date": "2025-01-01", "end_date": "2026-01-02"}, {"start_date": "0001-01-01", "end_date": "0001-01-02"},
    {"start_date": "yesterday", "end_date": "2026-01-02"},
])
def test_invalid_ranges_are_rejected(api: Scenario, owner: int, params: dict[str, str]) -> None:
    assert sales(api, owner, **params).status_code == 422


def test_longest_custom_range(api: Scenario, owner: int) -> None:
    assert len(sales(api, owner, start_date="2025-01-01", end_date="2026-01-01").json()["series"]) == 366


def test_isolation_authentication_and_missing_workspace(api: Scenario, shop: int, onboard_db: Database) -> None:
    assert sales(api, 1, range="all").json()["kpis"]["orders"] == 1  # only the base fixture row
    add_user(onboard_db, 900)
    for path in ("sales", "forecast"):
        assert api.client.get(f"/v1/analytics/{path}").status_code == 401
        assert api.client.get(f"/v1/analytics/{path}", headers=api.headers(900)).status_code == 404


def test_deleting_an_import_recomputes_results(api: Scenario, shop: int) -> None:
    extra = load(api, shop, csv(line("NEW", "NEW", "2026-11-30", price="100.00")))
    before = sales(api, shop, range="all").json()["kpis"]
    assert api.client.delete(f"/v1/imports/{extra}", headers=api.headers(shop)).status_code == 204
    after = sales(api, shop, range="all").json()["kpis"]
    assert (before["net_revenue_bdt"], after["net_revenue_bdt"]) == ("526379.00", "526180.00")


def test_forecast_uses_complete_covered_days(api: Scenario, shop: int) -> None:
    body = api.client.get("/v1/analytics/forecast?horizon=3", headers=api.headers(shop)).json()
    # Today (Nov 30) is incomplete, so history is Oct 1 to Nov 29 including the no-sales day.
    assert (body["status"], body["data_through"], body["history_days"]) == ("available", "2026-11-29", 60)
    assert [item["bucket"] for item in body["predictions"]] == ["2026-11-30", "2026-12-01", "2026-12-02"]
    assert body["backtest"]["holdout_days"] == 7
    assert api.client.get("/v1/analytics/forecast?horizon=15", headers=api.headers(shop)).status_code == 422


def test_short_history_gives_no_prediction(api: Scenario, owner: int) -> None:
    load(api, owner, csv(line("O1", "L1", "2026-11-20"), line("O2", "L2", "2026-11-25")))
    body = api.client.get("/v1/analytics/forecast", headers=api.headers(owner)).json()
    assert (body["status"], body["reason"], body["history_days"], body["predictions"]) == (
        "unavailable", "INSUFFICIENT_HISTORY", 6, [])


def test_covered_history_never_bridges_unknown_days() -> None:
    today = date(2026, 11, 30)

    def interval(first: int, last: int) -> tuple[date, date]:
        return date(2026, 11, first), date(2026, 11, last)
    assert covered_history([interval(1, 10), interval(12, 20)], today) == interval(12, 20)
    assert covered_history([interval(1, 10), interval(11, 20), interval(5, 6)], today) == interval(1, 20)
    assert covered_history([interval(1, 5), interval(6, 8), interval(3, 7), interval(8, 9)], today) == interval(1, 9)
    assert covered_history([interval(1, 30)], today) == interval(1, 29)
    assert covered_history([(today, today)], today) is None
    assert covered_history([(date(2020, 1, 1), today)], today) == (date(2025, 11, 29), date(2026, 11, 29))


def record(item: int, day: date, paisa: int, clock: time | None = None, name: str = "Cap") -> SaleRecord:
    return SaleRecord(SalesLine(f"O{item}", f"L{item}", 1, paisa), day, clock, name, None)


def test_peaks_disclose_ties_and_time_coverage() -> None:
    monday = date(2026, 11, 2)
    rows = [record(1, monday, 500, time(14, 30)), record(2, monday + timedelta(days=1), 500, time(9)),
            record(3, monday + timedelta(days=2), 100)]
    body = build_overview(rows, Window("all", monday, monday + timedelta(days=2)))
    assert (body.weekdays.peaks, body.hours.peaks) == ((0, 1), (9, 14))
    assert (body.hours.lines_covered, body.hours.lines_total) == (2, 3)
    free = build_overview([record(1, monday, 0, time(9))], Window("all", monday, monday))
    assert (free.weekdays.peaks, free.products[0].share_percent, free.abc) == ((), None, ())


def test_long_history_is_monthly_and_totals_match() -> None:
    rows = [record(1, date(2024, 12, 31), 100), record(2, date(2026, 2, 1), 250)]
    body = build_overview(rows, Window("all", date(2024, 12, 31), date(2026, 2, 1)))
    assert (body.range.granularity, len(body.series)) == ("month", 15)
    assert (body.series[0].bucket, body.series[-1].net_revenue_bdt) == (date(2024, 12, 1), "2.50")
    assert body.kpis.net_revenue_bdt == "3.50"
    ancient = build_overview([record(1, date.min, 100), record(2, date.max, 1)], Window("all", date.min, date.max))
    assert len(ancient.series) == 2


def test_products_and_abc_cover_everything_beyond_the_list_limit() -> None:
    day = date(2026, 11, 2)
    rows = [record(n, day, 1000 - n, name=f"Item {n}") for n in range(150)]
    body = build_overview(rows, Window("all", day, day))
    assert (len(body.products), body.product_count) == (100, 150)
    assert sum(group.products for group in body.abc) == 150
    assert body.products[0].name == "Item 0"


def test_capacity_performance(api: Scenario, owner: int, onboard_db: Database) -> None:
    """Generous ceiling, to catch an accidental per-row policy scan rather than to benchmark."""
    data = csv(*[f"O{n // 2},L{n},2026-11-{1 + n // 2 % 28:02d},10:00,Item {n % 300},,2,10.50,1.00" for n in range(10_000)])
    load(api, owner, data)
    started = perf_counter()
    assert sales(api, owner).json()["kpis"]["orders"] == 5000
    assert perf_counter() - started < 3
