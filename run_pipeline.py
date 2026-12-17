"""End-to-end ELT pipeline runner: Generate -> Bronze Ingest -> dbt build (run + test)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from src.generate_data import generate_saas_dataset
from src.ingest import ingest_to_bronze

ROOT = Path(__file__).resolve().parent
DBT_DIR = ROOT / "dbt_project"


def run_dbt_build() -> None:
    """Invoke `dbt build` using the dbt CLI in the active Python environment."""
    dbt_exe = Path(sys.executable).parent / ("dbt.exe" if sys.platform == "win32" else "dbt")
    cmd = [str(dbt_exe) if dbt_exe.exists() else "dbt", "build", "--profiles-dir", "."]
    print(f"[3/3] Running dbt build in {DBT_DIR} ...")
    result = subprocess.run(cmd, cwd=str(DBT_DIR), check=False)
    if result.returncode != 0:
        raise RuntimeError(f"dbt build failed with exit code {result.returncode}")


def main() -> None:
    print("[1/3] Generating synthetic SaaS raw dataset (CSV + JSONL)...")
    gen_counts = generate_saas_dataset(output_dir=ROOT / "data" / "raw")
    for name, count in gen_counts.items():
        print(f"      - {name}: {count:,} raw rows")

    print("[2/3] Loading Bronze layer (Parquet + DuckDB raw schema)...")
    bronze_counts = ingest_to_bronze(
        raw_dir=ROOT / "data" / "raw",
        bronze_dir=ROOT / "data" / "bronze",
        db_path=ROOT / "data" / "warehouse.duckdb",
    )
    for name, count in bronze_counts.items():
        print(f"      - raw.{name}: {count:,} rows loaded")

    run_dbt_build()
    print("\nPipeline completed successfully! Warehouse ready at data/warehouse.duckdb")


if __name__ == "__main__":
    main()
