from datetime import date

import numpy as np
import pandas as pd
import pytest

from pennywise_ml import anomaly, forecasting
from pennywise_ml.features import contiguous_tail, monthly_expense
from pennywise_ml.synthetic import generate_population, generate_workspace


def tx(rows):
    return pd.DataFrame(rows, columns=["transaction_date", "transaction_type", "amount", "category"])


def test_synthetic_is_deterministic_and_labeled():
    a = generate_workspace("w", "salaried", months=6, seed=1)
    b = generate_workspace("w", "salaried", months=6, seed=1)
    pd.testing.assert_frame_equal(a, b)
    pop = generate_population(n=6, months=12)
    assert pop["workspace_id"].nunique() == 6 and pop["is_anomaly"].any()
    assert (pop["amount"] > 0).all()


def test_monthly_expense_missing_vs_zero_and_partial_first_month():
    s = monthly_expense(tx([
        (date(2026, 1, 20), "expense", 999, "food"),   # partial onboarding month: dropped
        (date(2026, 2, 5), "expense", 100, "food"),
        (date(2026, 2, 9), "transfer", 5000, None),    # transfers never count
        (date(2026, 3, 1), "income", 50, "salary"),    # activity, no expense -> true 0
        # April: nothing at all -> missing
        (date(2026, 5, 3), "expense", 70, "food"),
        (date(2026, 6, 3), "expense", 80, "food"),     # as_of month: excluded
    ]), as_of=date(2026, 6, 15))
    assert list(s.index.astype(str)) == ["2026-02", "2026-03", "2026-04", "2026-05"]
    assert s.iloc[0] == 100 and s.iloc[1] == 0 and np.isnan(s.iloc[2]) and s.iloc[3] == 70
    assert list(contiguous_tail(s)) == [70]  # the gap breaks history


def test_backtest_never_sees_the_future():
    seen = []

    def spy(h):
        seen.append(len(h))
        return float(h[-1])

    pairs = forecasting.backtest(np.arange(8.0), spy)
    assert seen == [3, 4, 5, 6, 7] and list(pairs[:, 0]) == [3, 4, 5, 6, 7]


def test_metrics_skip_double_zero_in_smape():
    m = forecasting.metrics(np.array([[0.0, 0.0], [100.0, 50.0]]))
    assert m["n"] == 2 and m["mae"] == 25 and m["smape_pct"] == pytest.approx(66.667, 0.01)


def _months(values, start=(2025, 1)):
    rows = [(date(start[0], start[1], 1), "income", 1, "salary")]  # dropped onboarding month
    for i, v in enumerate(values):
        y, m = divmod(start[1] + i, 12)
        rows.append((date(start[0] + y, m + 1, 10), "expense", v, "food"))
    return tx(rows)


def test_forecast_requires_six_complete_months():
    r = forecasting.forecast_expenses(_months([100] * 5), as_of=date(2025, 7, 2))
    assert r["status"] == "INSUFFICIENT_HISTORY" and r["months_used"] == 5 and "value" not in r


def test_forecast_ma3_with_interval_and_honest_baseline():
    r = forecasting.forecast_expenses(_months([100, 110, 120, 130, 140, 150, 160, 170]),
                                      as_of=date(2025, 10, 5))
    assert r["status"] == "OK" and r["target_period"] == "2025-10"
    assert r["model_name"] == "moving_average_3" and r["value"] == pytest.approx(160)
    # On a steady upward trend MA-3 lags, and the response says so instead of hiding it.
    assert r["backtest"]["beats_naive"] is False
    assert r["backtest"]["model"]["mae"] == pytest.approx(20)
    assert r["interval"] == {"level_pct": 80, "low": pytest.approx(140), "high": pytest.approx(180)}


def test_robust_z_flags_spike_without_look_ahead():
    rows = [(date(2026, 1, d), "expense", 50_000 + d * 100, "food") for d in range(1, 21)]
    rows.append((date(2026, 1, 21), "expense", 900_000, "food"))  # spike
    rows.append((date(2026, 1, 22), "expense", 52_000, "food"))
    rows += [(date(2026, 1, d), "expense", 30_000, "transportation") for d in (1, 2)]
    flags = anomaly.detect_unusual_transactions(tx(rows), since=date(2026, 1, 1))
    assert list(flags["amount"]) == [900_000] and flags["ratio"].iloc[0] > 10

    scored = anomaly.robust_z_scores(tx(rows))
    # Too little category history -> no verdict, not "normal".
    assert scored[scored["category"] == "transportation"]["score"].isna().all()
    # Adding a later transaction must not change an earlier score.
    later = anomaly.robust_z_scores(tx(rows + [(date(2026, 2, 1), "expense", 10, "food")]))
    pd.testing.assert_series_equal(scored["score"], later["score"].loc[scored.index])
