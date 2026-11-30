# Pennywise — Model Comparison (synthetic data)

Config: `{"workspaces": 60, "months": 24, "seed": 42, "first_origin": 12, "pooled_min_t": 6, "anomaly_scan_from_month": 7}`. Regenerate with `uv run python experiments/run_experiments.py`.

> Synthetic data compares methods under known, controlled conditions. These numbers are **not** evidence of accuracy on real users' data.

## 1. Next-month expense forecast

Rolling-origin, one step ahead, 11 origins per workspace (months 13–23). Pooled models are retrained at each origin on targets strictly before it. Amounts in IDR.

| Model | MAE | RMSE | sMAPE | MAE vs naive (geo-mean) | Beats naive in |
|---|---:|---:|---:|---:|---:|
| naive | 1,304,978 | 1,976,825 | 17.1% | 1.00× | 0.0% of workspaces |
| seasonal_naive | 1,264,887 | 1,786,413 | 17.3% | 0.94× | 50.0% of workspaces |
| moving_average_3 | 1,205,205 | 1,915,187 | 15.8% | 0.94× | 60.0% of workspaces |
| linear_trend | 1,292,280 | 2,009,842 | 17.0% | 1.02× | 53.3% of workspaces |
| per_workspace_selection | 1,268,288 | 1,904,428 | 16.7% | 0.97× | 50.0% of workspaces |
| random_forest | 1,244,977 | 1,824,820 | 16.4% | 0.98× | 53.3% of workspaces |
| gradient_boosting | 1,218,714 | 1,808,849 | 16.2% | 0.97× | 61.7% of workspaces |

Served: **moving_average_3** (lowest MAE and sMAPE above). Its 80% interval covered the actual month in 73.5% of origins.

sMAPE by scenario:

| Model | freelancer | salaried | student |
|---|---:|---:|---:|
| naive | 18.5% | 15.5% | 17.4% |
| seasonal_naive | 18.2% | 16.7% | 17.2% |
| moving_average_3 | 15.8% | 15.0% | 16.5% |
| linear_trend | 16.9% | 16.3% | 17.8% |
| per_workspace_selection | 17.4% | 16.1% | 16.5% |
| random_forest | 16.3% | 15.6% | 17.2% |
| gradient_boosting | 15.7% | 15.2% | 17.6% |

## 2. Unusual transactions

Label: injected synthetic anomalies (amount × 5–12). Scored from month 7 on. Isolation Forest is trained on earlier months and flags the same number of rows as robust-z (equal budget).

| Method | Flags | Precision | Recall | Average precision |
|---|---:|---:|---:|---:|
| robust_z | 655 | 0.885 | 0.806 | 0.855 |
| isolation_forest_equal_budget | 655 | 0.029 | 0.026 | 0.042 |

Isolation Forest on raw features (log amount, category code, weekday, day) misses category-relative spikes: a 10× food purchase is still smaller than rent, so it is not globally isolated. Served: **robust_z**.

Rows scored: 76016, labeled anomalies: 720.

## 3. Spending segments (research only, not served)

K-Means on 8 standardized, mostly scale-free features of the last 6 complete months, 60 workspaces. k chosen by silhouette (k=2: 0.264, k=3: 0.301, k=4: 0.278, k=5: 0.263, k=6: 0.265) → **k = 3**.

Stability (refit on 30 random 80% subsamples, adjusted Rand index vs the full fit): mean 0.941, min 0.404. Agreement with the true synthetic scenario: ARI 0.898.

| Segment (descriptive) | Workspaces | Savings rate | Income CV | Discretionary share | Expense tx / month |
|---|---:|---:|---:|---:|---:|
| lower log monthly expense, lower discretionary share | 19 | -1.3% | 0.07 | 10.7% | 83 |
| higher housing share, lower income cv | 22 | 11.0% | 0.03 | 19.3% | 70 |
| higher income cv, higher discretionary share | 19 | -3.1% | 0.45 | 23.9% | 67 |

Feature definitions:

- `log_monthly_expense`: log of mean monthly expense
- `savings_rate`: (income - expense) / income over the window
- `weekend_expense_share`: share of expense on Saturday/Sunday
- `discretionary_share`: share of expense in entertainment + shopping
- `housing_share`: share of expense in housing
- `expense_tx_per_month`: expense transactions per month
- `income_cv`: coefficient of variation of monthly income
- `expense_cv`: coefficient of variation of monthly expense

Names are interpretations of each centroid's two most distinctive features. Recovering the generating scenarios on synthetic data shows the pipeline works; it says nothing about how real users would cluster. Serving segments would require training on real users' data, which needs consent (SECURITY.md section 7), so `/ml/segments` is intentionally not built.
