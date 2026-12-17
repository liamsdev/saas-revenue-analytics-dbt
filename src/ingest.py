"""Idempotent Bronze ingestion layer: Raw CSV/JSONL -> Parquet archive -> DuckDB `raw` schema.

Every ingestion run is tracked in `raw._ingestion_audit` with batch ID, source file,
row count, and UTC timestamp so downstream pipelines have full lineage and observability.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

EXPECTED_SOURCES: dict[str, tuple[str, list[str]]] = {
    "accounts": (
        "accounts.csv",
        [
            "account_id",
            "company_name",
            "segment",
            "industry",
            "acquisition_channel",
            "region",
            "created_at",
            "updated_at",
        ],
    ),
    "subscriptions": (
        "subscriptions.csv",
        [
            "subscription_id",
            "account_id",
            "plan_name",
            "mrr_cents",
            "start_date",
            "end_date",
            "status",
        ],
    ),
    "invoices": (
        "invoices.csv",
        [
            "invoice_id",
            "account_id",
            "subscription_id",
            "invoice_date",
            "amount_cents",
            "currency",
            "status",
        ],
    ),
    "product_events": (
        "product_events.jsonl",
        ["event_id", "account_id", "event_type", "event_timestamp"],
    ),
}


def _read_source(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Expected raw source file not found: {path}")
    if path.suffix == ".csv":
        return pd.read_csv(path, dtype=str)
    if path.suffix == ".jsonl":
        return pd.read_json(path, lines=True, dtype=str)
    raise ValueError(f"Unsupported file format: {path.suffix}")


def ingest_to_bronze(
    raw_dir: str | Path = "data/raw",
    bronze_dir: str | Path = "data/bronze",
    db_path: str | Path = "data/warehouse.duckdb",
) -> dict[str, int]:
    """Validate raw schemas, write Parquet Bronze snapshots, and load DuckDB `raw.*` tables."""
    raw_path = Path(raw_dir)
    bronze_path = Path(bronze_dir)
    db_file = Path(db_path)

    bronze_path.mkdir(parents=True, exist_ok=True)
    db_file.parent.mkdir(parents=True, exist_ok=True)

    batch_id = uuid.uuid4().hex[:12]
    loaded_at = datetime.now(timezone.utc).isoformat()
    row_counts: dict[str, int] = {}

    con = duckdb.connect(str(db_file))
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS raw;")
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS raw._ingestion_audit (
                batch_id VARCHAR,
                table_name VARCHAR,
                source_file VARCHAR,
                row_count INTEGER,
                loaded_at VARCHAR
            );
            """
        )

        for table_name, (filename, required_cols) in EXPECTED_SOURCES.items():
            src_file = raw_path / filename
            df = _read_source(src_file)

            missing = [c for c in required_cols if c not in df.columns]
            if missing:
                raise ValueError(
                    f"Source '{filename}' is missing required columns: {missing}"
                )

            df["_ingested_at"] = loaded_at
            df["_batch_id"] = batch_id

            parquet_file = bronze_path / f"{table_name}.parquet"
            df.to_parquet(parquet_file, index=False)

            # Idempotent replace of the Bronze table from the Parquet snapshot
            parquet_posix = parquet_file.resolve().as_posix()
            con.execute(
                f"CREATE OR REPLACE TABLE raw.{table_name} AS SELECT * FROM read_parquet('{parquet_posix}');"
            )
            con.execute(
                """
                INSERT INTO raw._ingestion_audit
                VALUES (?, ?, ?, ?, ?);
                """,
                [batch_id, table_name, filename, len(df), loaded_at],
            )
            row_counts[table_name] = len(df)
    finally:
        con.close()

    return row_counts


if __name__ == "__main__":
    summary = ingest_to_bronze()
    print("Loaded Bronze tables into DuckDB:", summary)
