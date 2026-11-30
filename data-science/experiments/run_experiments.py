"""Reproducible model comparison on synthetic data (TASKS.md section 9).

    uv run python experiments/run_experiments.py

Writes experiments/results/report.md and results.json. Fixed seeds: re-running gives the same
numbers. Synthetic results compare methods under known conditions; they are not real-world
accuracy claims.
"""

import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import adjusted_rand_score, average_precision_score

from pennywise_ml import anomaly, forecasting, segmentation
from pennywise_ml.features import lag_features, monthly_expense
from pennywise_ml.synthetic import SCENARIOS, generate_population

OUT = Path(__file__).parent / "results"
CONFIG = {"workspaces": 60, "months": 24, "seed": 42, "first_origin": 12, "pooled_min_t": 6,
          "anomaly_scan_from_month": 7}


def pooled_model(kind: str):
    if kind == "random_forest":
        return RandomForestRegressor(n_estimators=300, min_samples_leaf=3, random_state=0)
    return GradientBoostingRegressor(n_estimators=200, max_depth=2, learning_rate=0.05,
                                     random_state=0)


def forecast_experiment(pop: pd.DataFrame) -> dict:
    as_of = date(2024 + CONFIG["months"] // 12, CONFIG["months"] % 12 + 1, 1)
    series = {ws: monthly_expense(g, as_of).to_numpy() for ws, g in pop.groupby("workspace_id")}
    scenario = {ws: ws_scenario(int(ws[2:])) for ws in series}
    n = len(next(iter(series.values())))
    origins = range(CONFIG["first_origin"], n)
    preds: dict[str, dict[str, list]] = {}

    for name, model in forecasting.MODELS.items():
        preds[name] = {ws: [(v[t], model(v[:t])) for t in origins] for ws, v in series.items()}
    preds["per_workspace_selection"] = {
        ws: [(v[t], select_by_backtest(v[:t])) for t in origins] for ws, v in series.items()}

    for kind in ("random_forest", "gradient_boosting"):
        preds[kind] = {ws: [] for ws in series}
        for t in origins:
            # Train only on targets strictly before the origin, across all workspaces.
            X, y = [], []
            for v in series.values():
                for u in range(CONFIG["pooled_min_t"], t):
                    X.append(lag_features(v, u))
                    y.append(v[u] / max(v[u - 3:u].mean(), 1.0))
            m = pooled_model(kind).fit(np.array(X), np.array(y))
            for ws, v in series.items():
                scale = max(v[t - 3:t].mean(), 1.0)
                preds[kind][ws].append((v[t], float(m.predict([lag_features(v, t)])[0]) * scale))

    naive_mae = {ws: np.mean([abs(p - a) for a, p in preds["naive"][ws]]) for ws in series}
    table = {}
    for name, by_ws in preds.items():
        pairs = np.array([p for ws in by_ws for p in by_ws[ws]])
        rel = [np.mean([abs(p - a) for a, p in by_ws[ws]]) / naive_mae[ws] for ws in by_ws]
        row = forecasting.metrics(pairs)
        row["mae_vs_naive_geomean"] = float(np.exp(np.mean(np.log(rel))))
        row["beats_naive_share_pct"] = float(np.mean([r < 1 for r in rel]) * 100)
        row["by_scenario_smape_pct"] = {
            sc: forecasting.metrics(np.array(
                [p for ws in by_ws if scenario[ws] == sc for p in by_ws[ws]]))["smape_pct"]
            for sc in sorted(set(scenario.values()))
        }
        table[name] = row

    # Does the served 80% interval (from the workspace's own MA-3 backtest errors) cover
    # the actual next month about 80% of the time?
    covered = []
    for v in series.values():
        for t in origins:
            pairs = forecasting.backtest(v[:t], forecasting.moving_average_3)
            half = np.quantile(np.abs(pairs[:, 1] - pairs[:, 0]), forecasting.INTERVAL_QUANTILE)
            covered.append(abs(v[t] - forecasting.moving_average_3(v[:t])) <= half)
    return {"origins_per_workspace": len(origins), "models": table,
            "interval_coverage_pct": float(np.mean(covered) * 100)}


def select_by_backtest(values: np.ndarray) -> float:
    """Alternative strategy: per workspace, use the local model with the lowest backtest MAE
    (all scored on the same most recent origins)."""
    runs = {k: forecasting.backtest(values, m) for k, m in forecasting.MODELS.items()
            if m(values) is not None and len(forecasting.backtest(values, m))}
    common = min(len(v) for v in runs.values())
    best = min(runs, key=lambda k: forecasting.metrics(runs[k][-common:])["mae"])
    return forecasting.MODELS[best](values)


def ws_scenario(i: int) -> str:
    return list(SCENARIOS)[i % len(SCENARIOS)]  # mirrors generate_population


def anomaly_experiment(pop: pd.DataFrame) -> dict:
    scan_from = date(2024, CONFIG["anomaly_scan_from_month"], 1)
    rz_all, if_all = [], []
    for _, g in pop.groupby("workspace_id"):
        rz = anomaly.robust_z_scores(g)
        rz = rz[rz["transaction_date"] >= pd.Timestamp(scan_from)]
        flagged = (rz["score"] > anomaly.THRESHOLD) & (rz["amount"] >= anomaly.MIN_RATIO
                                                       * rz["typical_amount"])
        iso = anomaly.isolation_forest_scores(g, train_until=scan_from).loc[rz.index]
        # Equal-budget comparison: Isolation Forest flags as many rows as robust-z did.
        k = int(flagged.sum())
        iso_flag = iso.rank(ascending=False, method="first") <= k
        rz_all.append(pd.DataFrame({"y": rz["is_anomaly"], "flag": flagged,
                                    "score": rz["score"].fillna(-np.inf)}))
        if_all.append(pd.DataFrame({"y": rz["is_anomaly"], "flag": iso_flag, "score": iso}))

    def summarize(parts):
        d = pd.concat(parts)
        tp = int((d["flag"] & d["y"]).sum())
        fp = int((d["flag"] & ~d["y"]).sum())
        fn = int((~d["flag"] & d["y"]).sum())
        scores = d["score"].replace(-np.inf, d["score"][np.isfinite(d["score"])].min() - 1)
        return {"rows": len(d), "labeled_anomalies": int(d["y"].sum()), "flags": tp + fp,
                "precision": tp / (tp + fp) if tp + fp else None,
                "recall": tp / (tp + fn) if tp + fn else None,
                "average_precision": float(average_precision_score(d["y"], scores))}

    return {"robust_z": summarize(rz_all), "isolation_forest_equal_budget": summarize(if_all)}


def segmentation_experiment(pop: pd.DataFrame) -> dict:
    as_of = date(2024 + CONFIG["months"] // 12, CONFIG["months"] % 12 + 1, 1)
    X = segmentation.feature_table(pop, as_of)
    fit = segmentation.fit_segments(X)
    desc = segmentation.describe_segments(X, fit)
    truth = [ws_scenario(int(ws[2:])) for ws in X.index]
    crosstab = pd.crosstab(pd.Series(fit["labels"], name="segment"), pd.Series(truth, name="scenario"))
    return {
        "workspaces": len(X), "window_months": segmentation.SEGMENT_MONTHS,
        "features": segmentation.FEATURES, "k": fit["k"], "silhouette": fit["silhouette"],
        "stability_ari": fit["stability_ari"],
        "ari_vs_true_scenario": float(adjusted_rand_score(truth, fit["labels"])),
        "segments": desc.round(3).to_dict(orient="records"),
        "crosstab": crosstab.to_dict(),
    }


def fmt(v, pct=False):
    if v is None:
        return "—"
    return f"{v:.1f}%" if pct else (f"{v:,.0f}" if abs(v) >= 100 else f"{v:.3f}")


def report(res: dict) -> str:
    f = res["forecast"]
    lines = [
        "# Pennywise — Model Comparison (synthetic data)",
        "",
        (f"Config: `{json.dumps(CONFIG)}`. Regenerate with "
         "`uv run python experiments/run_experiments.py`."),
        "",
        ("> Synthetic data compares methods under known, controlled conditions. "
         "These numbers are **not** evidence of accuracy on real users' data."),
        "",
        "## 1. Next-month expense forecast",
        "",
        (f"Rolling-origin, one step ahead, {f['origins_per_workspace']} origins per workspace "
         "(months 13–23). Pooled models are retrained at each origin on targets strictly "
         "before it. Amounts in IDR."),
        "",
        "| Model | MAE | RMSE | sMAPE | MAE vs naive (geo-mean) | Beats naive in |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, r in f["models"].items():
        lines.append(f"| {name} | {fmt(r['mae'])} | {fmt(r['rmse'])} | "
                     f"{fmt(r['smape_pct'], True)} | {r['mae_vs_naive_geomean']:.2f}× | "
                     f"{fmt(r['beats_naive_share_pct'], True)} of workspaces |")
    scenarios = list(next(iter(f["models"].values()))["by_scenario_smape_pct"])
    lines += ["", ("Served: **moving_average_3** (lowest MAE and sMAPE above). Its 80% interval "
                   f"covered the actual month in {fmt(f['interval_coverage_pct'], True)} of "
                   "origins."), "", "sMAPE by scenario:", "",
              "| Model | " + " | ".join(scenarios) + " |", "|---|" + "---:|" * len(scenarios)]
    for name, r in f["models"].items():
        lines.append(f"| {name} | " + " | ".join(
                fmt(v, True) for v in r["by_scenario_smape_pct"].values()) + " |")
    a = res["anomaly"]
    lines += ["", "## 2. Unusual transactions", "",
              ("Label: injected synthetic anomalies (amount × 5–12). Scored from month "
               f"{CONFIG['anomaly_scan_from_month']} on. Isolation Forest is trained on earlier "
               "months and flags the same number of rows as robust-z (equal budget)."), "",
              "| Method | Flags | Precision | Recall | Average precision |",
              "|---|---:|---:|---:|---:|"]
    for name, r in a.items():
        lines.append(f"| {name} | {r['flags']} | {fmt(r['precision'])} | {fmt(r['recall'])} | "
                     f"{fmt(r['average_precision'])} |")
    lines += ["", ("Isolation Forest on raw features (log amount, category code, weekday, day) "
                   "misses category-relative spikes: a 10× food purchase is still smaller than "
                   "rent, so it is not globally isolated. Served: **robust_z**.")]
    lines += ["", (f"Rows scored: {a['robust_z']['rows']}, labeled anomalies: "
                   f"{a['robust_z']['labeled_anomalies']}."), ""]
    s = res["segmentation"]
    sil = ", ".join(f"k={k}: {v:.3f}" for k, v in s["silhouette"].items())
    lines += ["## 3. Spending segments (research only, not served)", "",
              (f"K-Means on {len(s['features'])} standardized, mostly scale-free features of the "
               f"last {s['window_months']} complete months, {s['workspaces']} workspaces. "
               f"k chosen by silhouette ({sil}) → **k = {s['k']}**."), "",
              (f"Stability (refit on 30 random 80% subsamples, adjusted Rand index vs the full "
               f"fit): mean {s['stability_ari']['mean']:.3f}, min {s['stability_ari']['min']:.3f}. "
               f"Agreement with the true synthetic scenario: ARI {s['ari_vs_true_scenario']:.3f}."),
              "", ("| Segment (descriptive) | Workspaces | Savings rate | Income CV | "
                   "Discretionary share | Expense tx / month |"), "|---|---:|---:|---:|---:|---:|"]
    for g in s["segments"]:
        lines.append(f"| {g['description']} | {g['workspaces']} | {g['savings_rate']:.1%} | "
                     f"{g['income_cv']:.2f} | {g['discretionary_share']:.1%} | "
                     f"{g['expense_tx_per_month']:.0f} |")
    lines += ["", "Feature definitions:", ""]
    lines += [f"- `{k}`: {v}" for k, v in s["features"].items()]
    lines += ["", ("Names are interpretations of each centroid's two most distinctive features. "
                   "Recovering the generating scenarios on synthetic data shows the pipeline "
                   "works; it says nothing about how real users would cluster. Serving segments "
                   "would require training on real users' data, which needs consent "
                   "(SECURITY.md section 7), so `/ml/segments` is intentionally not built."), ""]
    return "\n".join(lines)


def main():
    pop = generate_population(CONFIG["workspaces"], CONFIG["months"], CONFIG["seed"])
    res = {"config": CONFIG, "forecast": forecast_experiment(pop),
           "anomaly": anomaly_experiment(pop), "segmentation": segmentation_experiment(pop)}
    OUT.mkdir(exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(res, indent=2, default=str))
    (OUT / "report.md").write_text(report(res))
    print(report(res))


if __name__ == "__main__":
    main()
