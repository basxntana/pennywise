"""Data-quality profile of a transactions frame (TASKS.md section 8, DATA_DICTIONARY.md 8).

Counts only; it never drops or edits rows, so the caller decides what to do with findings.
"""

import numpy as np
import pandas as pd

REQUIRED = ["transaction_date", "transaction_type", "amount"]


def profile_transactions(tx: pd.DataFrame) -> dict:
    n = len(tx)
    missing = {c: int(tx[c].isna().sum()) for c in tx.columns}
    exp = tx[tx["transaction_type"] == "expense"]
    key = ["transaction_date", "transaction_type", "amount", "category"]
    keys = [c for c in key if c in tx.columns]
    logs = np.log(exp["amount"].clip(lower=1e-9).to_numpy(dtype=float))
    med = np.median(logs) if len(logs) else 0.0
    mad = np.median(np.abs(logs - med)) if len(logs) else 0.0
    z = 0.6745 * (logs - med) / mad if mad > 0 else np.zeros_like(logs)
    return {
        "rows": n,
        "date_range": [str(tx["transaction_date"].min()), str(tx["transaction_date"].max())]
        if n else None,
        "missing_required": {c: missing.get(c, n) for c in REQUIRED},
        "missing_category_share_pct": _pct(tx["category"].isna().sum(), n)
        if "category" in tx else None,
        "non_positive_amounts": int((tx["amount"] <= 0).sum()),
        "unknown_types": int((~tx["transaction_type"].isin(["income", "expense", "transfer"])).sum()),
        # Same date/type/amount/category: possible double entry, not proof of one.
        "possible_duplicate_rows": int(tx.duplicated(subset=keys, keep="first").sum()),
        # Global outliers (all categories pooled); category-relative ones are the anomaly task.
        "expense_outliers_global": int((np.abs(z) > 3.5).sum()),
        "type_mix": tx["transaction_type"].value_counts().to_dict(),
    }


def category_consistency(tx: pd.DataFrame) -> pd.DataFrame:
    """Categories used with more than one transaction type (e.g. 'refund' as an expense)."""
    g = tx.dropna(subset=["category"]).groupby("category")["transaction_type"].nunique()
    bad = g[g > 1].index
    return (tx[tx["category"].isin(bad)].groupby(["category", "transaction_type"]).size()
            .rename("rows").reset_index())


def _pct(part, whole) -> float | None:
    return round(float(part) / whole * 100, 2) if whole else None
