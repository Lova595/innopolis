"""Export the PostgreSQL Gold layer to versionable local data files."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data.database import get_engine  # noqa: E402


OUTPUT_DIR = PROJECT_ROOT / "data" / "gold"
PARQUET_PATH = OUTPUT_DIR / "predictive_maintenance_gold.parquet"
CSV_PATH = OUTPUT_DIR / "predictive_maintenance_gold.csv"
METADATA_PATH = OUTPUT_DIR / "predictive_maintenance_gold.metadata.json"

SOURCE_QUERY = """
SELECT *
FROM public.mv_predictive_maintenance_gold
ORDER BY prediction_time, machine_id
"""

REQUIRED_COLUMNS = {
    "machine_id",
    "prediction_time",
    "machine_type_code",
    "line_id",
    "telemetry_minutes_1h",
    "temperature_avg_1h",
    "power_avg_1h",
    "next_breakdown_at",
    "hours_to_failure",
    "failure_next_6h",
}

NON_FEATURE_COLUMNS = [
    "machine_id",
    "prediction_time",
    "machine_code",
    "next_breakdown_at",
    "hours_to_failure",
    "failure_next_6h",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate(df: pd.DataFrame) -> None:
    missing_columns = REQUIRED_COLUMNS.difference(df.columns)
    if missing_columns:
        raise ValueError(f"В Gold-слое отсутствуют столбцы: {sorted(missing_columns)}")
    if df.empty:
        raise ValueError("Gold-слой пуст")
    if df.duplicated(["machine_id", "prediction_time"]).any():
        raise ValueError("Обнаружены дубли machine_id + prediction_time")
    if not set(df["failure_next_6h"].dropna().unique()).issubset({0, 1}):
        raise ValueError("Таргет содержит значения, отличные от 0 и 1")
    if df["failure_next_6h"].isna().any():
        raise ValueError("Таргет содержит пропуски")
    positive_inconsistency = (
        df["failure_next_6h"].eq(1) & df["next_breakdown_at"].isna()
    ).sum()
    if positive_inconsistency:
        raise ValueError("Положительный таргет без времени поломки")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Чтение public.mv_predictive_maintenance_gold из PostgreSQL...")
    with get_engine().connect() as connection:
        dataset = pd.read_sql_query(SOURCE_QUERY, connection)

    validate(dataset)

    dataset.to_parquet(PARQUET_PATH, index=False, compression="snappy")
    dataset.to_csv(CSV_PATH, index=False)

    positives = int(dataset["failure_next_6h"].sum())
    metadata = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_relation": "public.mv_predictive_maintenance_gold",
        "rows": int(len(dataset)),
        "columns": int(dataset.shape[1]),
        "machines": int(dataset["machine_id"].nunique()),
        "prediction_start": str(dataset["prediction_time"].min()),
        "prediction_end": str(dataset["prediction_time"].max()),
        "positive_samples": positives,
        "positive_percent": round(100 * positives / len(dataset), 4),
        "non_feature_columns": NON_FEATURE_COLUMNS,
        "files": {
            "parquet": {
                "name": PARQUET_PATH.name,
                "bytes": PARQUET_PATH.stat().st_size,
                "sha256": sha256(PARQUET_PATH),
            },
            "csv": {
                "name": CSV_PATH.name,
                "bytes": CSV_PATH.stat().st_size,
                "sha256": sha256(CSV_PATH),
            },
        },
    }
    METADATA_PATH.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"Готово: {len(dataset):,} строк × {dataset.shape[1]} столбцов")
    print(f"Положительный класс: {positives} ({metadata['positive_percent']}%)")
    print(f"Parquet: {PARQUET_PATH} ({PARQUET_PATH.stat().st_size / 1024**2:.2f} МБ)")
    print(f"CSV: {CSV_PATH} ({CSV_PATH.stat().st_size / 1024**2:.2f} МБ)")
    print(f"Метаданные: {METADATA_PATH}")


if __name__ == "__main__":
    main()
