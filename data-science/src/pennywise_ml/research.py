"""Behavioral research measures and tests (TASKS.md section 10, research/PROTOCOL in report).

The unit of analysis is the workspace: each one contributes one number per measure, so
thousands of transactions from one person are never treated as independent evidence
(pseudo-replication). Tests are paired sign-flip permutation tests and bootstrap intervals
over workspaces; no normality assumption.

These functions describe associations in the data they are given. None of them can show a
cause: there is no intervention or comparison group.
"""

import numpy as np
import pandas as pd

LEISURE = {"food", "entertainment", "shopping"}  # discretionary, day-to-day categories
FIXED = {"housing", "utilities", "communication"}  # scheduled payments: calendar, not behavior


def _prep(tx: pd.DataFrame) -> pd.DataFrame:
    return tx.assign(transaction_date=pd.to_datetime(tx["transaction_date"]))


def weekend_ratio(tx: pd.DataFrame) -> pd.Series:
    """Per workspace: log(mean leisure amount on Sat/Sun / mean on weekdays).
    Leisure categories only, so fixed payments on calendar dates cannot drive it."""
    t = _prep(tx)
    t = t[(t["transaction_type"] == "expense") & t["category"].isin(LEISURE)]
    weekend = t["transaction_date"].dt.day_of_week >= 5
    m = t.groupby([t["workspace_id"], weekend])["amount"].mean().unstack()
    return np.log(m[True] / m[False]).rename("log_weekend_ratio")


def payday_ratio(tx: pd.DataFrame, window: int = 7) -> pd.Series:
    """Per workspace: log(leisure spending per day in the `window` days starting on an income
    date / leisure spending per day on all other days). Days without spending count as zero."""
    t = _prep(tx)
    out = {}
    for ws, g in t.groupby("workspace_id"):
        days = pd.date_range(g["transaction_date"].min(), g["transaction_date"].max())
        pay = g.loc[g["transaction_type"] == "income", "transaction_date"]
        post = pd.DatetimeIndex(sorted({d + pd.Timedelta(days=k) for d in pay
                                        for k in range(window)})).intersection(days)
        leisure = g[(g["transaction_type"] == "expense") & g["category"].isin(LEISURE)]
        daily = leisure.groupby("transaction_date")["amount"].sum().reindex(days, fill_value=0)
        in_post = daily.index.isin(post)
        if in_post.all() or not in_post.any():
            continue
        out[ws] = np.log(daily[in_post].mean() / daily[~in_post].mean())
    return pd.Series(out, name="log_payday_ratio")


def monthly_flows(tx: pd.DataFrame) -> pd.DataFrame:
    """Income and expense per workspace and month (months with any activity only)."""
    t = _prep(tx)
    t = t[t["transaction_type"].isin(["income", "expense"])]
    return (t.assign(month=t["transaction_date"].dt.to_period("M"))
            .pivot_table(index=["workspace_id", "month"], columns="transaction_type",
                         values="amount", aggfunc="sum", fill_value=0)
            .reindex(columns=["income", "expense"], fill_value=0))


def regularity_and_saving(tx: pd.DataFrame) -> pd.DataFrame:
    """Per workspace: income CV, share of deficit months (expense > income), savings rate
    (ratio of sums over the whole period)."""
    f = monthly_flows(tx)
    g = f.groupby("workspace_id")
    return pd.DataFrame({
        "income_cv": g["income"].std(ddof=0) / g["income"].mean(),
        "deficit_share": g.apply(lambda m: float((m["expense"] > m["income"]).mean())),
        "savings_rate": 1 - g["expense"].sum() / g["income"].sum(),
    })


def frequency_profile(tx: pd.DataFrame) -> pd.DataFrame:
    """Per workspace: expense transactions per month, share of days with any expense, and the
    share of non-fixed spending in each third of the month."""
    t = _prep(tx)
    e = t[t["transaction_type"] == "expense"]
    rows = {}
    for ws, g in e.groupby("workspace_id"):
        span = pd.date_range(t.loc[t["workspace_id"] == ws, "transaction_date"].min(),
                             t.loc[t["workspace_id"] == ws, "transaction_date"].max())
        var = g[~g["category"].isin(FIXED)]
        third = pd.cut(var["transaction_date"].dt.day, [0, 10, 20, 31], labels=["d1_10", "d11_20",
                                                                                  "d21_end"])
        share = var.groupby(third, observed=False)["amount"].sum() / var["amount"].sum()
        rows[ws] = {"tx_per_month": len(g) / (len(span) / 30.4375),
                    "active_day_share": g["transaction_date"].nunique() / len(span),
                    **share.to_dict()}
    return pd.DataFrame(rows).T


def sign_flip_test(d: pd.Series, rounds: int = 20_000, seed: int = 0) -> dict:
    """H0: per-workspace differences are symmetric around 0. Two-sided p-value from random
    sign flips; 95% bootstrap interval for the mean."""
    x = np.asarray(d.dropna(), dtype=float)
    rng = np.random.default_rng(seed)
    obs = x.mean()
    flips = rng.choice([-1.0, 1.0], size=(rounds, len(x)))
    p = (np.sum(np.abs((flips * x).mean(axis=1)) >= abs(obs)) + 1) / (rounds + 1)
    boot = rng.choice(x, size=(rounds, len(x))).mean(axis=1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return {"n": len(x), "mean": float(obs), "ci95": [float(lo), float(hi)], "p": float(p)}


def spearman_test(x: pd.Series, y: pd.Series, rounds: int = 20_000, seed: int = 0) -> dict:
    """Spearman correlation with a permutation p-value and a bootstrap 95% interval."""
    df = pd.concat([x, y], axis=1).dropna()
    rx, ry = df.iloc[:, 0].rank().to_numpy(), df.iloc[:, 1].rank().to_numpy()
    rng = np.random.default_rng(seed)
    rho = float(np.corrcoef(rx, ry)[0, 1])
    perm = np.array([np.corrcoef(rx, rng.permutation(ry))[0, 1] for _ in range(rounds // 10)])
    p = (np.sum(np.abs(perm) >= abs(rho)) + 1) / (len(perm) + 1)
    boot = []
    for _ in range(rounds // 10):
        i = rng.integers(0, len(df), len(df))
        sub = df.iloc[i]
        boot.append(np.corrcoef(sub.iloc[:, 0].rank(), sub.iloc[:, 1].rank())[0, 1])
    lo, hi = np.nanpercentile(boot, [2.5, 97.5])
    return {"n": len(df), "rho": rho, "ci95": [float(lo), float(hi)], "p": float(p)}


def holm(pvalues: dict[str, float]) -> dict[str, float]:
    """Holm-Bonferroni adjusted p-values (family-wise error over the pre-specified tests)."""
    items = sorted(pvalues.items(), key=lambda kv: kv[1])
    out, running = {}, 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min(1.0, p * (len(items) - i)))
        out[k] = running
    return out


def household_view(members: dict[str, pd.DataFrame], internal_transfer: float) -> dict:
    """Aggregate individual ledgers into one household, `internal_transfer` per month moving
    from the first member to the second.

    Shows two aggregation traps: (1) the household savings rate is a ratio of sums, not the
    mean of members' rates; (2) recording the internal transfer as expense for one member and
    income for the other inflates household income and expense by the same amount (Pennywise
    records it as a transfer, which analytics exclude)."""
    flows = {name: monthly_flows(df).groupby("month").sum() for name, df in members.items()}
    months = len(next(iter(flows.values())))
    rates = {n: float(1 - f["expense"].sum() / f["income"].sum()) for n, f in flows.items()}
    inc = sum(f["income"].sum() for f in flows.values())
    exp = sum(f["expense"].sum() for f in flows.values())
    moved = internal_transfer * months
    return {
        "member_savings_rates": rates,
        "mean_of_member_rates": float(np.mean(list(rates.values()))),
        "household_rate_ratio_of_sums": float(1 - exp / inc),
        "household_income_correct": float(inc),
        "household_income_if_transfer_counted": float(inc + moved),
        "household_expense_if_transfer_counted": float(exp + moved),
        "household_rate_if_transfer_counted": float(1 - (exp + moved) / (inc + moved)),
    }
