"""Feature extraction (DATA_DICTIONARY.md section 5).

Input is a transactions frame with at least `transaction_date`, `transaction_type`, `amount`
(and `category` where needed). Everything is computed as of a cutoff: nothing on or after
`as_of` is used, so features never see the period they are used to predict.
"""

from datetime import date

import numpy as np
import pandas as pd


def monthly_expense(tx: pd.DataFrame, as_of: date) -> pd.Series:
    """Expense per complete calendar month before `as_of`'s month.

    - The first month with any transaction is dropped: it is usually a partial onboarding
      month, and keeping it would look like a spending jump.
    - A month with no transaction at all is NaN (missing history), not 0. A month with
      activity but no expense is a true 0.
    """
    cutoff = pd.Timestamp(as_of).to_period("M")
    df = tx.assign(month=pd.to_datetime(tx["transaction_date"]).dt.to_period("M"))
    df = df[(df["month"] < cutoff) & (df["transaction_type"] != "transfer")]
    if df.empty:
        return pd.Series(dtype=float)
    active = df.groupby("month").size()
    exp = df[df["transaction_type"] == "expense"].groupby("month")["amount"].sum()
    idx = pd.period_range(active.index.min() + 1, cutoff - 1, freq="M")
    s = exp.reindex(idx).astype(float)
    s[s.index.isin(active.index) & s.isna()] = 0.0
    return s


def contiguous_tail(s: pd.Series) -> pd.Series:
    """The longest run of observed months ending at the latest month (gaps break history)."""
    if s.empty or np.isnan(s.iloc[-1]):
        return s.iloc[0:0]
    gaps = np.flatnonzero(s.isna().to_numpy())
    return s.iloc[gaps[-1] + 1:] if len(gaps) else s


def lag_features(values: np.ndarray, t: int) -> list[float]:
    """Features to predict values[t] from values[:t], scale-free (divided by the 3-month mean).

    Matches DATA_DICTIONARY names: expense_lag_1, expense_lag_2, expense_rolling_mean_3,
    expense_rolling_std_3 (here as ratios to the rolling mean so workspaces can be pooled).
    """
    hist = values[:t]
    mean3 = hist[-3:].mean()
    scale = mean3 if mean3 > 0 else 1.0
    return [hist[-1] / scale, hist[-2] / scale, hist[-3] / scale,
            hist[-3:].std() / scale, (hist[-6:].mean() / scale) if t >= 6 else 1.0]
