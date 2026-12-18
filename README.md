# Product Analytics: E-commerce Case Study

**English** · [Русский](README.ru.md)

[![Product analytics case study: month-1 retention 0.48%](docs/cover.png)](https://daniilganiev.github.io/product-analytics/reports/dashboard.html)

[![Dashboard](https://img.shields.io/badge/dashboard-live-7d8bff)](https://daniilganiev.github.io/product-analytics/)
![SQL](https://img.shields.io/badge/SQL-DuckDB%20%7C%20PostgreSQL--compatible-4a4a4a)
![Python](https://img.shields.io/badge/Python-pandas%20%C2%B7%20SciPy%20%C2%B7%20statsmodels-4a4a4a)

An end-to-end product analytics project on public data:

1. **Olist marketplace analysis** — ~99k orders, ~96k buyers (Brazil, 2017–2018): cohort retention, order funnel,
   cumulative LTV, ARPU, and a tested hypothesis about delivery delays and review scores.
2. **A/B test analysis** — 290k users on a landing-page experiment: data cleaning, SRM check, MDE and power,
   z-test, confidence intervals, bootstrap, segment analysis with multiple-testing correction, and a decision memo.

📊 **Live dashboard:** [daniilganiev.github.io/product-analytics](https://daniilganiev.github.io/product-analytics/)

- **DataLens:** BI-ready CSV extracts, metric definitions and dashboard layout for Yandex DataLens are in [`datalens/`](datalens/README.md).

## Key findings

| Question | Result | So what |
|---|---|---|
| Do buyers come back? | Month-1 retention ≈ **0.5%** | Growth is pure acquisition; repeat purchase is the main lever |
| Where does the funnel leak? | Only **3.4%** of satisfied customers buy again | Operations are fine (97% delivered); retention is the gap |
| How much is a buyer worth? | 12-month LTV adds **1–3%** to the first order | Judge acquisition payback on the first order |
| Does late delivery hurt? | **61%** of reviews are 1–2★ when late vs **9%** on time (χ², p < 0.001) | Strong association; causality needs an experiment |
| Ship the new landing page? | Lift **−1.3%**, p = 0.19, MDE 2.8% | **No.** See the [decision memo](ab/memo.md) |

## Dashboard

Interactive, with hover tooltips and a RU/EN switch: [open the live dashboard](https://daniilganiev.github.io/product-analytics/reports/dashboard.html). Click a screenshot to open that tab.

**Overview:** monthly revenue, ARPU and average order value

[![Overview tab](docs/screens/en/overview.png)](https://daniilganiev.github.io/product-analytics/reports/dashboard.html#overview)

**Retention:** cohort heatmap, order funnel, cumulative LTV

[![Retention tab](docs/screens/en/retention.png)](https://daniilganiev.github.io/product-analytics/reports/dashboard.html#retention)

**Hypotheses & A/B:** delivery delays vs reviews, daily conversion, confidence intervals, decision

[![Hypotheses and A/B tab](docs/screens/en/ab.png)](https://daniilganiev.github.io/product-analytics/reports/dashboard.html#ab)

## What's inside

```
sql/
  00_load.sql               load CSVs, build fct_orders (buyer = customer_unique_id)
  01_cohort_retention.sql   cohorts by first-purchase month (ROW_NUMBER, date_diff)
  02_order_funnel.sql       post-purchase funnel (FILTER, LEAD, FIRST_VALUE, LAG)
  03_ltv_arpu.sql           cumulative cohort LTV (MIN OVER, running SUM OVER)
  04_monthly_kpi.sql        revenue, ARPU, AOV, new-buyer share, MoM (LAG), 3-month rolling sum
  05_delivery_vs_review.sql delivery delay vs review score and repeat rate
ab/
  ab_test.py                full A/B analysis
  memo.md                   decision memo (RU)
scripts/
  download_data.sh          fetch the public datasets
  run_sql.py                run SQL in DuckDB → reports/*.csv
  build_dashboard.py        static PNG charts and the interactive dashboards (EN + RU)
  dashboard_template.html   dashboard layout, styles and chart code
  export_datalens.py        CSV extracts for Yandex DataLens → datalens/
  cover.html                repository cover (render at 1280×640)
reports/                    query results, charts, dashboards
docs/                       cover and dashboard screenshots for this README
```

SQL uses standard CTEs and window functions and ports to PostgreSQL almost as-is
(only `date_diff` differs; the alternative is noted in the file).

## Methods at a glance

- **Cohorts** by first-purchase month using `customer_unique_id` (Olist's `customer_id` is unique per order — a common trap that makes retention look like zero).
- **LTV** = cumulative cohort revenue ÷ cohort size, via a running `SUM() OVER (PARTITION BY cohort ORDER BY month)`.
- **A/B test:** remove users who saw the wrong page for their group; χ² SRM check; MDE at α = 0.05, power = 0.8;
  two-proportion z-test with a 95% CI; bootstrap CI for relative lift; per-country tests with Holm correction;
  daily conversion to check for novelty effects.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./scripts/download_data.sh
python scripts/run_sql.py
python ab/ab_test.py
python scripts/build_dashboard.py
```

## Limitations

- Olist has no site events (views, cart), so the funnel is post-purchase: from order placed to repeat purchase.
- LTV is revenue-based (GMV); margin data is not available.
- Delivery delay and reviews are correlated, not proven causal: remote regions and bulky items are late more often.
- The A/B dataset is a teaching dataset with one metric (conversion) and no revenue for guardrail metrics.

## Data

- Olist: [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), CC BY-NC-SA 4.0.
- A/B test: Udacity "Analyze A/B Test Results" teaching dataset (`ab_data.csv`, `countries.csv`).

Raw data is not stored in the repo; `scripts/download_data.sh` fetches it. The prepared CSV extracts for BI are in [`datalens/`](datalens/README.md).
