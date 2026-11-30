# pennywise-ml

Forecasting, anomaly detection and synthetic data for Pennywise (ARCHITECTURE.md section 6).
The backend imports this package directly; notebooks and experiments only call into it.

```bash
uv sync
uv run pytest                                  # unit tests
uv run python experiments/run_experiments.py   # regenerates experiments/results/report.md
uv run python research/run_research.py         # regenerates research/results/report.md
uv run python -m ipykernel install --sys-prefix --name pennywise-ml  # once, for notebooks
```

| Module | What it does |
|---|---|
| `synthetic.py` | Seeded synthetic workspaces (salaried / freelancer / student) with labeled anomalies |
| `features.py` | Monthly expense series as of a cutoff (missing months stay NaN), lag features |
| `forecasting.py` | Baselines, rolling-origin backtest, served next-month forecast (MA-3) |
| `anomaly.py` | Robust z-score per category (served) and an Isolation Forest experiment |
| `profiling.py` | Data-quality counts: missing, duplicates, outliers, category/type consistency |
| `segmentation.py` | K-Means spending segments with silhouette and bootstrap stability (research only) |
| `research.py` | Per-workspace behavioral measures, sign-flip/Spearman permutation tests, Holm correction, household aggregation checks |

Notebooks: [`notebooks/01_eda.ipynb`](notebooks/01_eda.ipynb) — EDA of the synthetic population.

Current results and why each served model was chosen: [`experiments/results/report.md`](experiments/results/report.md).

Limitations: synthetic data only shows how methods compare under known conditions; it does
not show accuracy on real users. The 80% forecast interval covered 73.5% of synthetic
months, so treat it as approximate.
