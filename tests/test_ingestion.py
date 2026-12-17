"""Tests for raw data generation and idempotent Bronze DuckDB ingestion."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from src.generate_data import generate_saas_dataset
from src.ingest import ingest_to_bronze


def test_generate_and_ingest_idempotent(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    bronze_dir = tmp_path / "bronze"
    db_path = tmp_path / "warehouse.duckdb"

    counts = generate_saas_dataset(output_dir=raw_dir, seed=7, num_accounts=40)
    assert counts["accounts"] == 45  # 40 unique + 5 intentional duplicates
    assert counts["subscriptions"] > 40
    assert counts["invoices"] > 40
    assert counts["product_events"] > 100

    first_run = ingest_to_bronze(raw_dir=raw_dir, bronze_dir=bronze_dir, db_path=db_path)
    second_run = ingest_to_bronze(raw_dir=raw_dir, bronze_dir=bronze_dir, db_path=db_path)
    assert first_run == second_run

    con = duckdb.connect(str(db_path), read_only=True)
    try:
        # Tables are replaced idempotently (no double-counting on reload)
        acc_count = con.execute("SELECT COUNT(*) FROM raw.accounts").fetchone()[0]
        assert acc_count == counts["accounts"]

        # Audit table records both ingestion runs (4 tables * 2 runs = 8 entries)
        audit_count = con.execute("SELECT COUNT(*) FROM raw._ingestion_audit").fetchone()[0]
        assert audit_count == 8
    finally:
        con.close()


def test_ingest_rejects_missing_required_columns(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    (raw_dir / "accounts.csv").write_text("account_id,company_name\nACC-0001,Test\n", encoding="utf-8")

    with pytest.raises(ValueError, match="missing required columns"):
        ingest_to_bronze(
            raw_dir=raw_dir,
            bronze_dir=tmp_path / "bronze",
            db_path=tmp_path / "warehouse.duckdb",
        )
