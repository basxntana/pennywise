import numpy as np
import pandas as pd
import pytest

from pennywise_ml import research as r
from pennywise_ml.synthetic import generate_workspace


def test_sign_flip_detects_a_shift_and_not_noise():
    rng = np.random.default_rng(0)
    assert r.sign_flip_test(pd.Series(rng.normal(0.3, 0.2, 40)))["p"] < 0.001
    null = r.sign_flip_test(pd.Series(rng.normal(0, 0.2, 40)))
    assert null["p"] > 0.05 and null["ci95"][0] < 0 < null["ci95"][1]


def test_holm_is_monotone_and_capped():
    adj = r.holm({"a": 0.01, "b": 0.04, "c": 0.5})
    assert adj == {"a": 0.03, "b": 0.08, "c": 0.5}


def test_weekend_lift_recovered_and_no_payday_effect():
    tx = pd.concat([generate_workspace(f"w{i}", "salaried", 24, seed=i) for i in range(6)])
    assert abs(r.weekend_ratio(tx).mean() - np.log(1.25)) < 0.08
    assert abs(r.payday_ratio(tx).mean()) < 0.08


def test_household_rate_is_ratio_of_sums_and_transfers_inflate_totals():
    a = pd.DataFrame({"workspace_id": "a", "transaction_date": ["2026-01-05", "2026-01-06"],
                      "transaction_type": ["income", "expense"], "amount": [1000.0, 500.0],
                      "category": ["salary", "food"]})
    b = a.assign(workspace_id="b", amount=[100.0, 90.0])
    hh = r.household_view({"a": a, "b": b}, internal_transfer=50)
    assert hh["member_savings_rates"] == pytest.approx({"a": 0.5, "b": 0.1})
    assert hh["mean_of_member_rates"] == pytest.approx(0.3)
    assert abs(hh["household_rate_ratio_of_sums"] - 510 / 1100) < 1e-12
    assert hh["household_income_if_transfer_counted"] == 1150
