"""Spending segmentation experiment (DATA_DICTIONARY.md section 7).

Unit: one workspace over its last SEGMENT_MONTHS complete months. Features are scale-free
where possible so a student and a salaried worker are compared on habits, not income size.
Cluster names are descriptive interpretations of centroids, not labels the model knows.

Research only: segmenting real users needs a population of real users' data, which
SECURITY.md section 7 forbids without consent. It is not served by the API.
"""

from datetime import date

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

SEGMENT_MONTHS = 6
DISCRETIONARY = {"entertainment", "shopping"}
FEATURES = {
    "log_monthly_expense": "log of mean monthly expense",
    "savings_rate": "(income - expense) / income over the window",
    "weekend_expense_share": "share of expense on Saturday/Sunday",
    "discretionary_share": "share of expense in entertainment + shopping",
    "housing_share": "share of expense in housing",
    "expense_tx_per_month": "expense transactions per month",
    "income_cv": "coefficient of variation of monthly income",
    "expense_cv": "coefficient of variation of monthly expense",
}


def workspace_features(tx: pd.DataFrame, as_of: date, months: int = SEGMENT_MONTHS) -> dict | None:
    """Feature vector, or None when the window is incomplete (a gap month) or has no
    income/expense: missing history is never turned into a fake zero."""
    d = pd.to_datetime(tx["transaction_date"])
    end = pd.Timestamp(as_of).to_period("M")
    win = tx.assign(month=d.dt.to_period("M"), weekday=d.dt.day_of_week)
    win = win[(win["month"] >= end - months) & (win["month"] < end)]
    span = pd.period_range(end - months, end - 1, freq="M")
    if win.empty or set(span) - set(win["month"]):
        return None
    exp = win[win["transaction_type"] == "expense"]
    inc = win[win["transaction_type"] == "income"]
    total_exp, total_inc = exp["amount"].sum(), inc["amount"].sum()
    if total_exp <= 0 or total_inc <= 0:
        return None
    m_exp = exp.groupby("month")["amount"].sum().reindex(span, fill_value=0)
    m_inc = inc.groupby("month")["amount"].sum().reindex(span, fill_value=0)
    return {
        "log_monthly_expense": float(np.log(m_exp.mean())),
        "savings_rate": float((total_inc - total_exp) / total_inc),
        "weekend_expense_share": float(exp.loc[exp["weekday"] >= 5, "amount"].sum() / total_exp),
        "discretionary_share": float(exp.loc[exp["category"].isin(DISCRETIONARY), "amount"].sum()
                                     / total_exp),
        "housing_share": float(exp.loc[exp["category"] == "housing", "amount"].sum() / total_exp),
        "expense_tx_per_month": len(exp) / months,
        "income_cv": float(m_inc.std(ddof=0) / m_inc.mean()),
        "expense_cv": float(m_exp.std(ddof=0) / m_exp.mean()),
    }


def feature_table(pop: pd.DataFrame, as_of: date) -> pd.DataFrame:
    rows = {ws: workspace_features(g, as_of) for ws, g in pop.groupby("workspace_id")}
    return pd.DataFrame({k: v for k, v in rows.items() if v is not None}).T[list(FEATURES)]


def fit_segments(X: pd.DataFrame, k_range=range(2, 7), seed: int = 0) -> dict:
    """Standardize, pick k by silhouette, and measure stability with bootstrap ARI."""
    scaler = StandardScaler().fit(X)
    Z = scaler.transform(X)
    sil = {k: float(silhouette_score(Z, KMeans(k, n_init=20, random_state=seed).fit_predict(Z)))
           for k in k_range}
    k = max(sil, key=sil.get)
    model = KMeans(k, n_init=20, random_state=seed).fit(Z)
    return {"k": k, "silhouette": sil, "labels": model.labels_, "scaler": scaler, "model": model,
            "stability_ari": stability(X, k, model.labels_, seed)}


def stability(X: pd.DataFrame, k: int, labels: np.ndarray, seed: int = 0, rounds: int = 30,
              frac: float = 0.8) -> dict:
    """Refit on random 80% subsamples and compare the subsample's labels with the full fit
    (ARI is invariant to cluster numbering). Near 1 = the segments are not a fluke."""
    rng = np.random.default_rng(seed)
    scores = []
    for r in range(rounds):
        idx = rng.choice(len(X), int(len(X) * frac), replace=False)
        sub = X.iloc[idx]
        Z = StandardScaler().fit(sub).transform(sub)
        sub_labels = KMeans(k, n_init=10, random_state=r).fit_predict(Z)
        scores.append(adjusted_rand_score(labels[idx], sub_labels))
    return {"mean": float(np.mean(scores)), "min": float(np.min(scores)), "rounds": rounds}


def describe_segments(X: pd.DataFrame, fit: dict) -> pd.DataFrame:
    """Centroids in original units plus a descriptive name from the two most distinctive
    features (largest |standardized centroid|)."""
    centers = pd.DataFrame(fit["model"].cluster_centers_, columns=X.columns)
    original = pd.DataFrame(fit["scaler"].inverse_transform(centers), columns=X.columns)
    names = []
    for _, c in centers.iterrows():
        top = c.abs().sort_values(ascending=False).index[:2]
        names.append(", ".join(f"{'higher' if c[f] > 0 else 'lower'} {f.replace('_', ' ')}"
                               for f in top))
    original.insert(0, "workspaces", np.bincount(fit["labels"], minlength=fit["k"]))
    original.insert(0, "description", names)
    return original
