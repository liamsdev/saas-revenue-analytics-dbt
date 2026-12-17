"""Integration tests verifying dbt Gold mart invariants inside data/warehouse.duckdb."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "warehouse.duckdb"


@pytest.mark.skipif(not DB_PATH.exists(), reason="Run `python run_pipeline.py` before warehouse tests.")
def test_mrr_waterfall_reconciles_every_month() -> None:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        df = con.execute("SELECT * FROM main_marts.fct_mrr_monthly ORDER BY revenue_month").df()
    finally:
        con.close()

    assert len(df) == 18
    for _, row in df.iterrows():
        expected = round(row["beginning_mrr_usd"] + row["net_new_mrr_usd"], 2)
        assert abs(expected - row["ending_mrr_usd"]) <= 0.01
        assert abs(row["ending_mrr_usd"] * 12 - row["arr_usd"]) <= 0.01


@pytest.mark.skipif(not DB_PATH.exists(), reason="Run `python run_pipeline.py` before warehouse tests.")
def test_staging_deduplication_and_customer_health_completeness() -> None:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        raw_accounts = con.execute("SELECT COUNT(*) FROM raw.accounts").fetchone()[0]
        stg_accounts = con.execute("SELECT COUNT(*) FROM main_staging.stg_accounts").fetchone()[0]
        dim_customers = con.execute("SELECT COUNT(*) FROM main_marts.dim_customer_health").fetchone()[0]
        latest_mrr = con.execute(
            "SELECT ending_mrr_usd FROM main_marts.fct_mrr_monthly ORDER BY revenue_month DESC LIMIT 1"
        ).fetchone()[0]
        sum_customer_mrr = con.execute(
            "SELECT ROUND(SUM(current_mrr_usd), 2) FROM main_marts.dim_customer_health"
        ).fetchone()[0]
    finally:
        con.close()

    # Raw has intentional duplicates; Silver & Gold must be deduplicated 1:1
    assert raw_accounts > stg_accounts
    assert stg_accounts == dim_customers
    # Sum of active customer MRR in Customer 360 must equal latest month Ending MRR
    assert abs(latest_mrr - sum_customer_mrr) <= 0.01


@pytest.mark.skipif(not DB_PATH.exists(), reason="Run `python run_pipeline.py` before warehouse tests.")
def test_cohort_month_zero_is_100_percent() -> None:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        bad_rows = con.execute(
            """
            SELECT COUNT(*)
            FROM main_marts.fct_cohort_retention
            WHERE months_since_signup = 0
              AND (logo_retention_pct <> 100.0 OR revenue_retention_pct <> 100.0)
            """
        ).fetchone()[0]
    finally:
        con.close()

    assert bad_rows == 0
