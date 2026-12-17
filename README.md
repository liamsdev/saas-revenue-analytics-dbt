# SaaS Revenue Analytics & Modern ELT Platform (dbt + DuckDB)

[![ELT Pipeline & dbt CI](https://github.com/liamsdev/saas-revenue-analytics-dbt/actions/workflows/ci.yml/badge.svg)](https://github.com/liamsdev/saas-revenue-analytics-dbt/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![dbt](https://img.shields.io/badge/dbt--core-DuckDB-FF694B?logo=dbt&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-Warehouse-FFF000?logo=duckdb&logoColor=black)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?logo=streamlit&logoColor=white)

An end-to-end **Analytics Engineering / Modern ELT** project that transforms messy B2B SaaS operational exports (CSV & JSONL) into a **Medallion Architecture** data warehouse (`Bronze → Silver → Gold`) using **Python, Parquet, DuckDB, and dbt-core**, complete with automated data-quality tests, CI/CD, and an interactive **Streamlit + Plotly** executive dashboard.

![SaaS Revenue Analytics Dashboard Preview](assets/dashboard-preview.jpg)

---

## Architecture

```mermaid
flowchart LR
    A["Raw Operational Data<br/>(CSV + JSONL)"] --> B["Python Ingestion Layer<br/>Schema Validation + Parquet"]
    B --> C["Bronze Layer<br/>DuckDB raw.* + _ingestion_audit"]
    C --> D["Silver Layer (dbt Views)<br/>stg_* deduplication & cleaning<br/>int_* date spine & MRR movements"]
    D --> E["Gold Layer (dbt Marts)<br/>fct_mrr_monthly<br/>fct_cohort_retention<br/>dim_customer_health"]
    E --> F["Data Quality Gates<br/>dbt generic + singular tests<br/>pytest integration suite"]
    E --> G["Streamlit + Plotly<br/>Executive SaaS Dashboard"]
```

---

## Key Engineering Highlights

- **Multi-Format Idempotent Ingestion (`src/ingest.py`)**: Validates required schemas across CSV (`accounts`, `subscriptions`, `invoices`) and JSONL (`product_events`), snapshots to Parquet, loads DuckDB `raw.*` tables idempotently, and logs every batch in `raw._ingestion_audit`.
- **Medallion Modeling with dbt-core (`dbt_project/`)**:
  - **Staging (`main_staging`)**: Trims whitespace, standardizes casing (`" pro "` → `"Pro"`), converts cents to USD via a reusable Jinja macro (`cents_to_dollars`), and deduplicates records using `ROW_NUMBER()`.
  - **Intermediate (`main_intermediate`)**: Expands subscription intervals onto a monthly calendar spine (`int_subscription_months`) and classifies every account-month into **New, Expansion, Contraction, Churn, Reactivation, Retained, or Inactive** (`int_mrr_movements`).
  - **Marts (`main_marts`)**:
    - `fct_mrr_monthly`: Full MRR waterfall, ARR, ARPU, Net Revenue Retention (NRR), Gross Revenue Retention (GRR), and Logo Churn Rate.
    - `fct_cohort_retention`: Monthly signup cohort Logo & Net Revenue Retention matrix.
    - `dim_customer_health`: Customer 360 joining account attributes, current MRR, paid LTV, and 60-day product telemetry into health tiers (`Champion`, `Healthy`, `At Risk`, `Churned`).
- **Automated Data Quality & Financial Reconciliation**:
  - Generic dbt tests (`unique`, `not_null`, `accepted_values`, `relationships`) across every layer.
  - Singular accounting test (`assert_mrr_waterfall_reconciles.sql`) proving `beginning_mrr + new + expansion + reactivation - contraction - churned == ending_mrr` for every month.
  - `pytest` suite covering ingestion idempotency, schema rejection, deduplication, and warehouse invariants.
  - **GitHub Actions CI** runs the full pipeline, `dbt build`, and `pytest` on every push and PR.

---

## Project Structure

```text
saas-revenue-analytics-dbt/
├── .github/workflows/ci.yml        # Automated CI: ingest -> dbt build -> pytest
├── src/
│   ├── generate_data.py            # Deterministic 18-month messy SaaS data generator
│   └── ingest.py                   # Schema-validated Bronze loader (Parquet + DuckDB)
├── dbt_project/
│   ├── macros/cents_to_dollars.sql
│   ├── models/
│   │   ├── staging/                # Cleaned & deduplicated views + source/schema tests
│   │   ├── intermediate/           # Monthly date spine & MRR movement classification
│   │   └── marts/                  # Gold tables: MRR waterfall, cohorts, customer 360
│   └── tests/                      # Singular SQL accounting & invariant tests
├── dashboard/app.py                # Interactive Streamlit + Plotly executive dashboard
├── tests/                          # pytest unit & warehouse integration tests
├── run_pipeline.py                 # One-command pipeline runner
└── requirements.txt
```

---

## Quickstart

```bash
# 1. Clone and set up virtual environment
git clone https://github.com/liamsdev/saas-revenue-analytics-dbt.git
cd saas-revenue-analytics-dbt
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the full ELT pipeline (Generate -> Bronze Ingest -> dbt run & dbt test)
python run_pipeline.py

# 4. Run the pytest suite
pytest

# 5. Launch the interactive dashboard
streamlit run dashboard/app.py
```

---

## Author

**William Luvianus** — Informatics Student · Data Engineer & Full-Stack Developer  
[Portfolio](https://liamsdev.github.io) · [GitHub](https://github.com/liamsdev) · [LinkedIn](https://www.linkedin.com/in/william-luvianus)
