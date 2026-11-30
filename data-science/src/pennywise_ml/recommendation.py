"""Explainable rule-based insights and recommendations (PRD FR-10, UI_UX.md 9.8).

`generate_recommendations(metrics, goals, budgets)` is pure: it takes already-aggregated
numbers (Decimal) and returns insight dicts with a stable `key`, a `rule`, a `severity`, the
evidence in `params`, and the period. Wording lives in the client's dictionaries, keyed by
rule, so every insight states its evidence and never labels the person.

Thresholds are product choices, not fitted values; they are named here so they can be
reviewed and changed in one place.
"""

from decimal import ROUND_CEILING, Decimal

CHANGE_MIN_PCT = Decimal(20)  # category change worth mentioning
CHANGE_MIN_SHARE = Decimal("0.05")  # ...and at least 5% of the month's total expense
MAX_CATEGORY_INSIGHTS = 3
PACE_MIN_DAYS = 7  # too early in the month to project a pace before this
SUGGEST_MIN_SHARE = Decimal("0.15")  # suggest a budget for categories this large


def generate_recommendations(metrics: dict, goals: list[dict], budgets: list[dict]) -> list[dict]:
    m = metrics
    out = []
    out += _category_changes(m)
    out += _budget_pace(m, budgets)
    out += _net_flow(m)
    out += _goal_gaps(m, goals)
    out += _budget_suggestion(m, budgets)
    order = {"attention": 0, "info": 1}
    return sorted(out, key=lambda i: order[i["severity"]])


def _insight(m: dict, rule: str, subject: str, severity: str, kind: str, **params) -> dict:
    return {"key": f"{rule}:{m['month']}:{subject}", "rule": rule, "severity": severity,
            "kind": kind, "period": m["month"], "partial_month": _partial(m), "params": params}


def _partial(m: dict) -> bool:
    return m["days_elapsed"] < m["days_in_month"]


def _pct(new: Decimal, old: Decimal) -> Decimal:
    return ((new - old) / old * 100).quantize(Decimal("0.1"))


def _category_changes(m: dict) -> list[dict]:
    """Month vs previous month; for a month in progress both sides cover the same days."""
    if m["expense"] <= 0:  # no spending recorded yet is missing data, not a 100% drop
        return []
    total = max(m["expense"], m["prev_expense"])
    found = []
    for c in m["categories"]:
        cur, prev = c["current"], c["previous"]
        if prev <= 0 or total <= 0:
            continue
        change = _pct(cur, prev)
        if abs(change) >= CHANGE_MIN_PCT and abs(cur - prev) >= CHANGE_MIN_SHARE * total:
            found.append((abs(cur - prev), c, change))
    found.sort(key=lambda f: f[0], reverse=True)
    return [_insight(m, "category_change", str(c["id"]), "info", "observation",
                     category=_cat(c), current=c["current"], previous=c["previous"],
                     change_pct=chg, days=m["days_elapsed"])
            for _, c, chg in found[:MAX_CATEGORY_INSIGHTS]]


def _budget_pace(m: dict, budgets: list[dict]) -> list[dict]:
    out = []
    for b in budgets:
        amount, used = b["amount"], b["used"]
        if amount <= 0:
            continue
        subject = str(b["budget_id"])
        if used > amount:
            out.append(_insight(m, "budget_exceeded", subject, "attention", "observation",
                                category=b.get("category"), amount=amount, used=used,
                                over=used - amount))
        elif _partial(m) and m["days_elapsed"] >= PACE_MIN_DAYS:
            projected = (used / m["days_elapsed"] * m["days_in_month"]).quantize(Decimal(1))
            if projected > amount:
                out.append(_insight(m, "budget_pace", subject, "attention", "observation",
                                    category=b.get("category"), amount=amount, used=used,
                                    projected=projected, days=m["days_elapsed"],
                                    days_in_month=m["days_in_month"]))
    return out


def _net_flow(m: dict) -> list[dict]:
    if m["expense"] <= m["income"] or m["expense"] == 0:
        return []
    return [_insight(m, "negative_net", "all", "attention", "observation",
                     income=m["income"], expense=m["expense"],
                     difference=m["expense"] - m["income"])]


def _goal_gaps(m: dict, goals: list[dict]) -> list[dict]:
    """Compare what a dated goal needs per month with recent average net flow. Skipped when
    recent months are incomplete (no average) rather than guessing."""
    avg = m.get("avg_net_3m")
    if avg is None:
        return []
    out = []
    for g in goals:
        need = g.get("required_monthly_contribution")
        if need and need > 0 and avg < need:
            out.append(_insight(m, "goal_gap", str(g["id"]), "info", "recommendation",
                                goal=g["name"], required=need, avg_net=avg,
                                target_date=g.get("target_date")))
    return out


def _budget_suggestion(m: dict, budgets: list[dict]) -> list[dict]:
    """Largest recent expense category without a budget, if it is a meaningful share."""
    budgeted = {b.get("category_id") for b in budgets}
    if None in budgeted:  # an overall budget already covers everything
        return []
    cats = [c for c in m["categories"] if c.get("avg_3m") and c["id"] not in budgeted]
    total = sum((c["avg_3m"] for c in m["categories"] if c.get("avg_3m")), Decimal(0))
    if not cats or total <= 0:
        return []
    top = max(cats, key=lambda c: c["avg_3m"])
    share = top["avg_3m"] / total
    if share < SUGGEST_MIN_SHARE:
        return []
    return [_insight(m, "suggest_budget", str(top["id"]), "info", "recommendation",
                     category=_cat(top), avg_3m=top["avg_3m"],
                     share_pct=(share * 100).quantize(Decimal("0.1")),
                     suggested=round_up_2sig(top["avg_3m"]))]


def round_up_2sig(v: Decimal) -> Decimal:
    """Round up to two significant digits: 1,234,567 -> 1,300,000; 48,200 -> 49,000."""
    if v <= 0:
        return Decimal(0)
    exp = v.adjusted() - 1
    q = Decimal(1).scaleb(exp)
    return (v / q).to_integral_value(rounding=ROUND_CEILING) * q


def _cat(c: dict) -> dict:
    return {"id": c["id"], "name": c.get("name"), "system_key": c.get("system_key")}
