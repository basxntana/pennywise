"""Synthetic workspaces for pipeline tests and controlled experiments.

Synthetic data proves the pipeline works and lets models be compared under known conditions.
It is NOT evidence of real-world accuracy (PRD.md section 10).

Each scenario is a documented generative process: recurring income, per-category spending
with a weekend effect, a slow monthly trend, a December lift, and a small share of injected
anomalies (`is_anomaly`, the only ground-truth label).
"""

from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np
import pandas as pd

COLUMNS = ["workspace_id", "transaction_date", "transaction_type", "amount", "category",
           "description", "is_anomaly"]


@dataclass(frozen=True)
class Scenario:
    name: str
    income_category: str
    monthly_income: float  # calibrated so typical months save ~5-20% of income
    income_cv: float  # month-to-month variation of income
    income_payments: int  # payments per month (1 = salary, >1 = gigs)
    # category -> (median amount, expected transactions per month)
    spending: dict[str, tuple[float, float]] = field(default_factory=dict)
    weekend_lift: float = 1.25  # more and larger leisure spending on Sat/Sun


SCENARIOS = {
    "salaried": Scenario("salaried", "salary", 11_000_000, 0.02, 1, {
        "housing": (2_500_000, 1), "food": (60_000, 30), "transportation": (25_000, 22),
        "utilities": (450_000, 2), "communication": (150_000, 1), "entertainment": (120_000, 4),
        "shopping": (250_000, 3), "health": (150_000, 0.5)}),
    "freelancer": Scenario("freelancer", "freelance", 10_000_000, 0.45, 3, {
        "housing": (2_000_000, 1), "food": (55_000, 32), "transportation": (30_000, 15),
        "utilities": (400_000, 2), "communication": (200_000, 1), "entertainment": (150_000, 5),
        "shopping": (300_000, 2), "education": (400_000, 0.3)}),
    "student": Scenario("student", "allowance", 3_600_000, 0.08, 1, {
        "housing": (800_000, 1), "food": (25_000, 40), "transportation": (12_000, 25),
        "communication": (60_000, 1), "entertainment": (40_000, 5), "education": (150_000, 1)}),
}

LEISURE = {"food", "entertainment", "shopping"}
FIXED = {"housing", "utilities", "communication"}


def generate_workspace(workspace_id: str, scenario: str, months: int = 24,
                       start: date = date(2024, 1, 1), anomaly_rate: float = 0.01,
                       seed: int = 0) -> pd.DataFrame:
    sc = SCENARIOS[scenario]
    rng = np.random.default_rng(seed)
    trend = rng.normal(0.004, 0.004)  # monthly drift in spending
    rows = []
    for m in range(months):
        first = _month_add(start, m)
        days = (_month_add(start, m + 1) - first).days
        income_level = sc.monthly_income * max(0.05, rng.normal(1, sc.income_cv))
        for p in range(sc.income_payments):
            day = 25 if sc.income_payments == 1 else int(rng.integers(1, days + 1))
            rows.append((workspace_id, first + timedelta(days=min(day, days) - 1), "income",
                         income_level / sc.income_payments, sc.income_category, None, False))
        lift = (1 + trend) ** m * (1.3 if first.month == 12 else 1.0)
        for cat, (median, per_month) in sc.spending.items():
            n = per_month if cat in FIXED else rng.poisson(per_month * lift)
            for _ in range(round(n) if cat in FIXED else n):
                day = 1 if cat == "housing" else int(rng.integers(1, days + 1))
                d = first + timedelta(days=day - 1)
                amt = median * lift * rng.lognormal(0, 0.05 if cat in FIXED else 0.45)
                if cat in LEISURE and d.weekday() >= 5:
                    amt *= sc.weekend_lift
                anomaly = cat not in FIXED and rng.random() < anomaly_rate
                if anomaly:
                    amt *= rng.uniform(5, 12)
                rows.append((workspace_id, d, "expense", amt, cat, None, anomaly))
    df = pd.DataFrame(rows, columns=COLUMNS)
    df["amount"] = df["amount"].round(-2).clip(lower=100)  # whole rupiah hundreds
    return df.sort_values("transaction_date", kind="stable").reset_index(drop=True)


def generate_population(n: int = 60, months: int = 24, seed: int = 42) -> pd.DataFrame:
    """n workspaces spread evenly over the scenarios, each with its own seed."""
    names = list(SCENARIOS)
    return pd.concat(
        [generate_workspace(f"ws{i:03d}", names[i % len(names)], months, seed=seed + i)
         for i in range(n)],
        ignore_index=True,
    )


def _month_add(d: date, n: int) -> date:
    m = d.year * 12 + d.month - 1 + n
    return date(m // 12, m % 12 + 1, 1)
