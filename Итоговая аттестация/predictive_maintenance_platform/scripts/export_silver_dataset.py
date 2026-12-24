"""Export PostgreSQL Silver layer to local Parquet files."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import text

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data.database import get_engine

OUTPUT_DIR = PROJECT_ROOT / "data" / "silver"
METADATA_PATH = OUTPUT_DIR / "silver.metadata.json"

DATASETS = [
    {
        "relation": "public.mv_sensor_telemetry_minute",
        "filename": "minute_telemetry.parquet",
        "keys": ["machine_id", "reading_minute"],
    },
    {
        "relation": "public.mv_failure_target_hourly",
        "filename": "failure_target_hourly.parquet",
        "keys": ["machine_id", "prediction_time"],
    },
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for chunk in iter(
            lambda: stream.read(1024 * 1024), b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


def validate(
    df: pd.DataFrame,
    keys: list[str],
    expected_rows: int,
) -> None:

    if df.empty:
        raise ValueError("Датасет пуст")

    missing = set(keys).difference(df.columns)

    if missing:
        raise ValueError(
            f"Отсутствуют столбцы: {sorted(missing)}"
        )

    if len(df) != expected_rows:
        raise ValueError(
            "Количество выгруженных строк не совпадает с БД"
        )

    if df[keys].isna().any().any():
        raise ValueError("Обнаружены пропуски в ключах")

    if df.duplicated(keys).any():
        raise ValueError("Обнаружены дубли ключей")

    if "failure_next_6h" in df.columns:
        target = df["failure_next_6h"]

        if target.isna().any():
            raise ValueError("Пропуски в целевой переменной")

        if not set(target.unique()).issubset({0, 1}):
            raise ValueError("Некорректные значения таргета")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    metadata = {
        "layer": "silver",
        "created_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "datasets": [],
    }

    engine = get_engine()

    try:
        with engine.connect().execution_options(
            isolation_level="REPEATABLE READ"
        ) as connection:

            for config in DATASETS:
                relation = config["relation"]
                keys = config["keys"]

                output_path = (
                    OUTPUT_DIR / config["filename"]
                )

                print(f"\nЭкспорт {relation}...")

                expected_rows = connection.execute(
                    text(f"SELECT COUNT(*) FROM {relation}")
                ).scalar_one()

                order_by = ", ".join(keys)

                df = pd.read_sql_query(
                    text(
                        f"SELECT * FROM {relation} "
                        f"ORDER BY {order_by}"
                    ),
                    connection,
                )

                validate(df, keys, expected_rows)

                df.to_parquet(
                    output_path,
                    index=False,
                    compression="snappy",
                )

                info = {
                    "source_relation": relation,
                    "filename": output_path.name,
                    "rows": int(len(df)),
                    "columns": int(df.shape[1]),
                    "machines": int(
                        df["machine_id"].nunique()
                    ),
                    "unique_keys": keys,
                    "column_types": {
                        name: str(dtype)
                        for name, dtype in df.dtypes.items()
                    },
                    "bytes": output_path.stat().st_size,
                    "sha256": sha256(output_path),
                }

                if "failure_next_6h" in df.columns:
                    info["positive_samples"] = int(
                        df["failure_next_6h"].sum()
                    )

                    info["positive_percent"] = round(
                        100 * df["failure_next_6h"].mean(),
                        4,
                    )

                metadata["datasets"].append(info)

                print(
                    f"Строк: {len(df):,}; "
                    f"столбцов: {df.shape[1]}"
                )

                print(
                    f"Размер: "
                    f"{output_path.stat().st_size / 1024**2:.2f} МБ"
                )

                print(f"Сохранено: {output_path.name}")

                del df

    finally:
        engine.dispose()

    METADATA_PATH.write_text(
        json.dumps(
            metadata,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\nЭкспорт Silver успешно завершён.")
    print(f"Метаданные: {METADATA_PATH}")


if __name__ == "__main__":
    main()
