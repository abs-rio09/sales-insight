"""SI-11: bounded, deterministic daily net-sales forecast in integer paisa.

The caller supplies an authorized, complete Asia/Dhaka daily snapshot ending at
the last complete day. No database access, probability interval or AI provider.
"""
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

MAX_HISTORY = 366
MAX_HORIZON = 14
WINDOW = 7
MAX_DAILY_PAISA = 10**20  # 100k sales lines at the existing quantity/price caps


class ForecastError(ValueError):
    """Safe validation code; no input data echoed."""


@dataclass(frozen=True, slots=True)
class DailyRevenue:
    day: date
    net_paisa: int


@dataclass(frozen=True, slots=True)
class Backtest:
    holdout_start: date
    holdout_days: int
    moving_average_mae_paisa: int
    naive_mae_paisa: int


@dataclass(frozen=True, slots=True)
class ForecastResult:
    status: Literal["available", "unavailable"]
    reason: Literal["INSUFFICIENT_HISTORY", "INCOMPLETE_DATES"] | None
    predictions: tuple[DailyRevenue, ...]
    backtest: Backtest | None


def _mean_paisa(total: int, count: int) -> int:
    """Round an exact nonnegative mean half up to the nearest paisa."""
    return (2 * total + count) // (2 * count)


def forecast_daily_revenue(
    history: tuple[DailyRevenue, ...],
    last_complete_day: date,
    horizon: int = 7,
) -> ForecastResult:
    """Forecast a constant trailing-7-day mean, with a fixed chronological holdout.

    The last seven observed days are excluded from backtest training. MAE is an
    absolute error in paisa, defined even when actual revenue is zero. The final
    forecast then uses all observed data up to the explicit cutoff.
    """
    if type(horizon) is not int or not 1 <= horizon <= MAX_HORIZON:
        raise ForecastError("INVALID_HORIZON")
    if type(last_complete_day) is not date or (
        date.max - last_complete_day
    ).days < horizon:
        raise ForecastError("INVALID_CUTOFF")
    if not isinstance(history, tuple) or len(history) > MAX_HISTORY:
        raise ForecastError("INVALID_HISTORY")
    for row in history:
        if not isinstance(row, DailyRevenue) or type(row.day) is not date:
            raise ForecastError("INVALID_HISTORY_ROW")
        if type(row.net_paisa) is not int or not 0 <= row.net_paisa <= MAX_DAILY_PAISA:
            raise ForecastError("INVALID_REVENUE")
        if row.day > last_complete_day:
            raise ForecastError("AFTER_CUTOFF")
    for previous, current in zip(history, history[1:]):
        if current.day <= previous.day:
            raise ForecastError("UNORDERED_HISTORY")
        if (current.day - previous.day).days != 1:
            return ForecastResult("unavailable", "INCOMPLETE_DATES", (), None)
    if history and history[-1].day != last_complete_day:
        return ForecastResult("unavailable", "INCOMPLETE_DATES", (), None)
    if len(history) < 2 * WINDOW:
        return ForecastResult("unavailable", "INSUFFICIENT_HISTORY", (), None)

    training, holdout = history[:-WINDOW], history[-WINDOW:]
    baseline = _mean_paisa(sum(row.net_paisa for row in training[-WINDOW:]), WINDOW)
    naive = training[-1].net_paisa
    score = Backtest(
        holdout[0].day,
        WINDOW,
        _mean_paisa(sum(abs(row.net_paisa - baseline) for row in holdout), WINDOW),
        _mean_paisa(sum(abs(row.net_paisa - naive) for row in holdout), WINDOW),
    )
    prediction = _mean_paisa(sum(row.net_paisa for row in history[-WINDOW:]), WINDOW)
    predictions = tuple(
        DailyRevenue(last_complete_day + timedelta(days=offset), prediction)
        for offset in range(1, horizon + 1)
    )
    return ForecastResult("available", None, predictions, score)
