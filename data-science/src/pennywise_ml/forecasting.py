"""Next-month expense forecasting (DATA_DICTIONARY.md section 7).

Target: total expense of the next calendar month. Cutoff: the last instant before it starts.

Served model: 3-month moving average. In the synthetic comparison
(experiments/results/report.md) it had the lowest MAE and sMAPE, beating per-workspace model
selection (too few backtest points to choose reliably) and pooled RandomForest/GBM. Every
forecast also reports the workspace's own backtest against the naive baseline.
"""

from collections.abc import Callable
from datetime import date

import numpy as np
import pandas as pd

from pennywise_ml.features import contiguous_tail, monthly_expense

MODEL_VERSION = "forecast-ma3-1.0"
SERVED_MODEL = "moving_average_3"
MIN_MONTHS = 6  # PRD.md section 10: six complete monthly periods
MIN_TRAIN = 3  # first backtest origin
INTERVAL_QUANTILE = 0.8

Model = Callable[[np.ndarray], float | None]


def naive(h: np.ndarray) -> float:
    return float(h[-1])


def seasonal_naive(h: np.ndarray) -> float | None:
    return float(h[-12]) if len(h) >= 12 else None


def moving_average_3(h: np.ndarray) -> float:
    return float(h[-3:].mean())


def linear_trend(h: np.ndarray) -> float:
    """OLS line through the last (up to) 12 months, extrapolated one step; never negative."""
    y = h[-12:]
    x = np.arange(len(y))
    slope, intercept = np.polyfit(x, y, 1)
    return max(0.0, float(intercept + slope * len(y)))


MODELS: dict[str, Model] = {
    "naive": naive,
    "seasonal_naive": seasonal_naive,
    "moving_average_3": moving_average_3,
    "linear_trend": linear_trend,
}


def backtest(values: np.ndarray, model: Model, min_train: int = MIN_TRAIN):
    """Rolling-origin, one step ahead: for each t >= min_train fit on values[:t], predict t."""
    pairs = []
    for t in range(min_train, len(values)):
        p = model(values[:t])
        if p is not None:
            pairs.append((values[t], p))
    return np.array(pairs).reshape(-1, 2)


def metrics(pairs: np.ndarray) -> dict | None:
    if len(pairs) == 0:
        return None
    a, p = pairs[:, 0], pairs[:, 1]
    err = p - a
    denom = np.abs(a) + np.abs(p)
    ok = denom > 0  # sMAPE is undefined when actual and forecast are both 0: skip those
    return {
        "n": len(pairs),
        "mae": float(np.abs(err).mean()),
        "rmse": float(np.sqrt((err**2).mean())),
        "smape_pct": float((2 * np.abs(err[ok]) / denom[ok]).mean() * 100) if ok.any() else None,
    }


def forecast_expenses(tx: pd.DataFrame, as_of: date) -> dict:
    """Forecast for the month containing `as_of`, from complete months before it."""
    series = contiguous_tail(monthly_expense(tx, as_of))
    target = pd.Timestamp(as_of).to_period("M")
    base = {
        "task": "expense_forecast", "model_version": MODEL_VERSION,
        "target_period": str(target), "months_used": len(series),
        "min_months": MIN_MONTHS,
        "history_window": [str(series.index[0]), str(series.index[-1])] if len(series) else None,
    }
    if len(series) < MIN_MONTHS:
        return {**base, "status": "INSUFFICIENT_HISTORY"}

    values = series.to_numpy()
    pairs = backtest(values, moving_average_3)
    baseline = metrics(backtest(values, naive))
    value = moving_average_3(values)
    half = float(np.quantile(np.abs(pairs[:, 1] - pairs[:, 0]), INTERVAL_QUANTILE))
    model = metrics(pairs)
    return {
        **base,
        "status": "OK",
        "model_name": SERVED_MODEL,
        "value": round(value, 2),
        "interval": {"level_pct": int(INTERVAL_QUANTILE * 100),
                     "low": round(max(0.0, value - half), 2), "high": round(value + half, 2)},
        # This workspace's own history: does the served model beat "same as last month"?
        "backtest": {"model": model, "naive_baseline": baseline,
                     "beats_naive": model["mae"] < baseline["mae"]},
        "last_actual": round(float(values[-1]), 2),
    }
