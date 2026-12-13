"""Synthetic forecasting regressions; no live data or provider."""
from datetime import date, datetime, timedelta

import pytest

from backend.app.sales_forecast import (
    MAX_DAILY_PAISA, MAX_HISTORY, DailyRevenue, ForecastError, ForecastResult, forecast_daily_revenue,
)

START = date(2026, 1, 1)


def series(values: list[int]) -> tuple[DailyRevenue, ...]:
    return tuple(DailyRevenue(START + timedelta(days=i), value) for i, value in enumerate(values))


def run(values: list[int], horizon: int = 7) -> ForecastResult:
    rows = series(values)
    cutoff = rows[-1].day if rows else START
    return forecast_daily_revenue(rows, cutoff, horizon)


@pytest.mark.parametrize("value", [0, 1, 100_001, MAX_DAILY_PAISA])
def test_constant_and_zero_history(value: int) -> None:
    result = run([value] * 14)
    assert result.status == "available"
    assert result.reason is None
    assert len(result.predictions) == 7
    assert all(row.net_paisa == value for row in result.predictions)
    assert result.predictions[0].day == START + timedelta(days=14)
    assert result.backtest is not None
    assert result.backtest.moving_average_mae_paisa == 0
    assert result.backtest.naive_mae_paisa == 0


def test_chronological_holdout_does_not_leak_future_values() -> None:
    result = run([0, 0, 0, 0, 0, 0, 700] + [1000] * 7)
    assert result.backtest is not None
    assert result.backtest.holdout_start == START + timedelta(days=7)
    assert result.backtest.holdout_days == 7
    # Only the training days yield mean=100 and naive=700. Holdout=1000.
    assert result.backtest.moving_average_mae_paisa == 900
    assert result.backtest.naive_mae_paisa == 300
    assert all(row.net_paisa == 1000 for row in result.predictions)


def test_integer_rounding_and_determinism() -> None:
    values = [0] * 7 + [1, 1, 1, 1, 0, 0, 0]
    first = run(values, 14)
    assert first == run(values, 14)
    assert first.backtest is not None
    assert first.backtest.moving_average_mae_paisa == 1
    assert len(first.predictions) == 14
    assert first.predictions[-1].day == START + timedelta(days=27)
    assert all(row.net_paisa == 1 for row in first.predictions)


@pytest.mark.parametrize("length", [0, 1, 7, 13])
def test_insufficient_history_is_unavailable(length: int) -> None:
    result = run([10] * length)
    assert result.status == "unavailable"
    assert result.reason == "INSUFFICIENT_HISTORY"
    assert result.predictions == () and result.backtest is None


def test_sparse_and_incomplete_days_are_not_silently_zero_filled() -> None:
    rows = series([100] * 16)
    gap = forecast_daily_revenue(rows[:5] + rows[6:], rows[-1].day)
    trailing = forecast_daily_revenue(rows[:-1], rows[-1].day)
    for result in (gap, trailing):
        assert result.status == "unavailable"
        assert result.reason == "INCOMPLETE_DATES"
        assert result.predictions == ()


@pytest.mark.parametrize("horizon", [0, 15, True, 1.5])
def test_horizon_rejected(horizon: object) -> None:
    with pytest.raises(ForecastError, match="^INVALID_HORIZON$"):
        run([1] * 14, horizon)


@pytest.mark.parametrize("value", [-1, True, 1.0, MAX_DAILY_PAISA + 1])
def test_invalid_revenue(value: object) -> None:
    with pytest.raises(ForecastError, match="^INVALID_REVENUE$"):
        forecast_daily_revenue((DailyRevenue(START, value),), START)


def test_cutoff_and_order_rejected() -> None:
    rows = series([1] * 14)
    with pytest.raises(ForecastError, match="^AFTER_CUTOFF$"):
        forecast_daily_revenue(rows, rows[-2].day)
    with pytest.raises(ForecastError, match="^UNORDERED_HISTORY$"):
        forecast_daily_revenue(rows[:2] + rows[1:], rows[-1].day)
    with pytest.raises(ForecastError, match="^UNORDERED_HISTORY$"):
        forecast_daily_revenue(tuple(reversed(rows)), rows[-1].day)
    with pytest.raises(ForecastError, match="^INVALID_CUTOFF$"):
        forecast_daily_revenue((), date.max)
    with pytest.raises(ForecastError, match="^INVALID_CUTOFF$"):
        forecast_daily_revenue((), datetime(2026, 1, 1))


def test_history_limits_and_invalid_row() -> None:
    assert run([0] * MAX_HISTORY).status == "available"
    with pytest.raises(ForecastError, match="^INVALID_HISTORY$"):
        run([0] * (MAX_HISTORY + 1))
    with pytest.raises(ForecastError, match="^INVALID_HISTORY_ROW$"):
        forecast_daily_revenue((DailyRevenue(datetime(2026, 1, 1), 1),), START)
