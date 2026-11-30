"""Unusual-transaction detection (DATA_DICTIONARY.md section 7).

Unit: one expense transaction. Score: robust z-score of log(amount) against the same
category's earlier transactions (median / MAD). It is a distance, not a probability.
Every transaction is compared only with transactions strictly before it (no look-ahead).

Isolation Forest is kept as an experiment (`isolation_forest_scores`); see
experiments/results for the comparison that decides which one is served.
"""

from datetime import date, timedelta

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

MODEL_VERSION = "anomaly-robust-z-1.0"
THRESHOLD = 3.5  # Iglewicz & Hoaglin's conventional cut-off for modified z-scores
REFERENCE_DAYS = 180
MIN_REFERENCE = 8  # fewer earlier transactions in the category -> no verdict
MIN_RATIO = 2.0  # never flag something less than 2x the category's typical amount


def robust_z_scores(tx: pd.DataFrame, reference_days: int = REFERENCE_DAYS) -> pd.DataFrame:
    """Score every expense row. Returns rows with `score`, `typical_amount`, `reference_n`;
    score is NaN where the category has too little earlier history."""
    df = tx[tx["transaction_type"] == "expense"].copy()
    df["transaction_date"] = pd.to_datetime(df["transaction_date"])
    df = df.sort_values("transaction_date", kind="stable")
    df["score"], df["typical_amount"], df["reference_n"] = np.nan, np.nan, 0
    for _, g in df.groupby("category", dropna=False, sort=False):
        dates = g["transaction_date"].to_numpy()
        logs = np.log(g["amount"].to_numpy(dtype=float))
        amounts = g["amount"].to_numpy(dtype=float)
        lo = 0
        for i in range(len(g)):
            while dates[lo] < dates[i] - np.timedelta64(reference_days, "D"):
                lo += 1
            ref = slice(lo, np.searchsorted(dates, dates[i]))  # strictly earlier days
            n = ref.stop - ref.start
            if n < MIN_REFERENCE:
                continue
            med = np.median(logs[ref])
            mad = np.median(np.abs(logs[ref] - med))
            mad = max(mad, 0.05)  # fixed costs have ~0 spread; avoid flagging tiny changes
            row = g.index[i]
            df.loc[row, "score"] = 0.6745 * (logs[i] - med) / mad
            df.loc[row, "typical_amount"] = float(np.median(amounts[ref]))
            df.loc[row, "reference_n"] = n
    return df


def detect_unusual_transactions(tx: pd.DataFrame, since: date,
                                reference_days: int = REFERENCE_DAYS) -> pd.DataFrame:
    """Flags for expense transactions dated on/after `since` (earlier rows serve as reference).

    Only unusually HIGH amounts are flagged: an unusually small purchase is not a concern.
    """
    return flag(robust_z_scores(tx, reference_days), since)


def flag(scored: pd.DataFrame, since: date) -> pd.DataFrame:
    """Rows of `robust_z_scores` output dated on/after `since` that cross the threshold."""
    s = scored[scored["transaction_date"] >= pd.Timestamp(since)]
    flagged = s[(s["score"] > THRESHOLD) & (s["amount"] >= MIN_RATIO * s["typical_amount"])]
    return flagged.assign(ratio=flagged["amount"] / flagged["typical_amount"])


def isolation_forest_scores(tx: pd.DataFrame, train_until: date, seed: int = 0) -> pd.Series:
    """Experiment: Isolation Forest on [log amount, category code, weekday, day of month],
    fitted only on rows before `train_until`. Higher = more unusual (sign flipped from sklearn).
    """
    df = tx[tx["transaction_type"] == "expense"].copy()
    d = pd.to_datetime(df["transaction_date"])
    X = np.column_stack([
        np.log(df["amount"].to_numpy(dtype=float)),
        df["category"].astype("category").cat.codes,
        d.dt.weekday, d.dt.day,
    ])
    train = (d < pd.Timestamp(train_until)).to_numpy()
    model = IsolationForest(n_estimators=200, random_state=seed).fit(X[train])
    return pd.Series(-model.score_samples(X), index=df.index)


def default_since(as_of: date, days: int = 90) -> date:
    return as_of - timedelta(days=days)
