"""Build leakage-safe 60-minute temperature/power sequences for 1D CNN."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data.database import get_engine  # noqa: E402


SEQUENCE_LENGTH_MINUTES = 60
CHANNELS = [
    "temperature_value",
    "power_value",
    "temperature_observed",
    "power_observed",
]

GOLD_PATH = PROJECT_ROOT / "data" / "gold" / "predictive_maintenance_gold.parquet"
OUTPUT_DIR = PROJECT_ROOT / "data" / "gold"
SEQUENCE_PATH = OUTPUT_DIR / "predictive_maintenance_sequences_60m.npz"
SAMPLE_PATH = OUTPUT_DIR / "predictive_maintenance_sequences_60m.parquet"
METADATA_PATH = OUTPUT_DIR / "predictive_maintenance_sequences_60m.metadata.json"

MINUTE_QUERY = """
SELECT
    machine_id,
    reading_minute,
    temperature_avg,
    power_avg
FROM public.mv_sensor_telemetry_minute
ORDER BY machine_id, reading_minute
"""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_targets() -> pd.DataFrame:
    if not GOLD_PATH.exists():
        raise FileNotFoundError(
            f"Не найден {GOLD_PATH}. Сначала выполните scripts/export_gold_dataset.py"
        )
    gold = pd.read_parquet(GOLD_PATH)
    required = {
        "machine_id",
        "machine_code",
        "machine_type_code",
        "line_id",
        "prediction_time",
        "next_breakdown_at",
        "hours_to_failure",
        "failure_next_6h",
    }
    missing = required.difference(gold.columns)
    if missing:
        raise ValueError(f"В Gold-слое отсутствуют столбцы: {sorted(missing)}")
    targets = gold[sorted(required)].copy()
    targets["prediction_time"] = pd.to_datetime(
        targets["prediction_time"], utc=True
    )
    targets["next_breakdown_at"] = pd.to_datetime(
        targets["next_breakdown_at"], utc=True
    )
    targets = targets.sort_values(["prediction_time", "machine_id"]).reset_index(
        drop=True
    )
    if targets.duplicated(["machine_id", "prediction_time"]).any():
        raise ValueError("В таргете есть дубли machine_id + prediction_time")
    return targets


def load_minute_telemetry() -> pd.DataFrame:
    print("Чтение минутной телеметрии из PostgreSQL...")
    with get_engine().connect() as connection:
        telemetry = pd.read_sql_query(MINUTE_QUERY, connection)
    if telemetry.empty:
        raise ValueError("public.mv_sensor_telemetry_minute пуст")
    telemetry["reading_minute"] = pd.to_datetime(
        telemetry["reading_minute"], utc=True
    )
    for column in ["temperature_avg", "power_avg"]:
        telemetry[column] = pd.to_numeric(telemetry[column], errors="coerce")
    if telemetry.duplicated(["machine_id", "reading_minute"]).any():
        raise ValueError("В минутной телеметрии есть дубли machine_id + reading_minute")
    return telemetry


def build_sequences(
    targets: pd.DataFrame, telemetry: pd.DataFrame
) -> tuple[np.ndarray, pd.DataFrame]:
    sample_count = len(targets)
    sequences = np.full(
        (sample_count, SEQUENCE_LENGTH_MINUTES, len(CHANNELS)),
        np.nan,
        dtype=np.float32,
    )
    sequences[:, :, 2:] = 0.0

    telemetry_by_machine = {
        machine_id: part.set_index("reading_minute")[
            ["temperature_avg", "power_avg"]
        ].sort_index()
        for machine_id, part in telemetry.groupby("machine_id", sort=False)
    }

    sequence_start = []
    sequence_end = []
    temperature_coverage = np.zeros(sample_count, dtype=np.float32)
    power_coverage = np.zeros(sample_count, dtype=np.float32)

    for position, row in enumerate(targets.itertuples(index=False)):
        prediction_time = row.prediction_time
        minute_index = pd.date_range(
            end=prediction_time - pd.Timedelta(minutes=1),
            periods=SEQUENCE_LENGTH_MINUTES,
            freq="min",
        )
        machine_telemetry = telemetry_by_machine.get(row.machine_id)
        if machine_telemetry is None:
            window = pd.DataFrame(
                index=minute_index,
                columns=["temperature_avg", "power_avg"],
                dtype=float,
            )
        else:
            window = machine_telemetry.reindex(minute_index)

        temperature = window["temperature_avg"].to_numpy(dtype=np.float32)
        power = window["power_avg"].to_numpy(dtype=np.float32)
        temperature_mask = np.isfinite(temperature)
        power_mask = np.isfinite(power)

        sequences[position, :, 0] = temperature
        sequences[position, :, 1] = power
        sequences[position, :, 2] = temperature_mask.astype(np.float32)
        sequences[position, :, 3] = power_mask.astype(np.float32)
        temperature_coverage[position] = temperature_mask.mean()
        power_coverage[position] = power_mask.mean()
        sequence_start.append(minute_index.min())
        sequence_end.append(minute_index.max())

        if (position + 1) % 2_000 == 0 or position + 1 == sample_count:
            print(f"Последовательности: {position + 1:,}/{sample_count:,}")

    samples = targets.copy()
    samples.insert(0, "sample_id", np.arange(sample_count, dtype=np.int64))
    samples["sequence_start"] = sequence_start
    samples["sequence_end"] = sequence_end
    samples["temperature_coverage_60m"] = temperature_coverage
    samples["power_coverage_60m"] = power_coverage

    if not (samples["sequence_end"] < samples["prediction_time"]).all():
        raise AssertionError("Обнаружена телеметрия из будущего")
    return sequences, samples


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    targets = load_targets()
    telemetry = load_minute_telemetry()
    print(
        f"Минутных строк: {len(telemetry):,}; машин: "
        f"{telemetry['machine_id'].nunique()}"
    )

    sequences, samples = build_sequences(targets, telemetry)
    np.savez_compressed(SEQUENCE_PATH, X=sequences)
    samples.to_parquet(SAMPLE_PATH, index=False, compression="snappy")

    positives = int(samples["failure_next_6h"].sum())
    metadata = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_relations": [
            "public.mv_sensor_telemetry_minute",
            "data/gold/predictive_maintenance_gold.parquet",
        ],
        "sequence_length_minutes": SEQUENCE_LENGTH_MINUTES,
        "channels": CHANNELS,
        "shape": list(sequences.shape),
        "samples": int(len(samples)),
        "machines": int(samples["machine_id"].nunique()),
        "positive_samples": positives,
        "positive_percent": round(100 * positives / len(samples), 4),
        "mean_temperature_coverage": float(samples["temperature_coverage_60m"].mean()),
        "mean_power_coverage": float(samples["power_coverage_60m"].mean()),
        "leakage_rule": "sequence_end < prediction_time",
        "files": {
            "sequences": {
                "name": SEQUENCE_PATH.name,
                "bytes": SEQUENCE_PATH.stat().st_size,
                "sha256": sha256(SEQUENCE_PATH),
            },
            "samples": {
                "name": SAMPLE_PATH.name,
                "bytes": SAMPLE_PATH.stat().st_size,
                "sha256": sha256(SAMPLE_PATH),
            },
        },
    }
    METADATA_PATH.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"Готово: X{sequences.shape}")
    print(f"Положительный класс: {positives} ({metadata['positive_percent']}%)")
    print(
        "Среднее покрытие: "
        f"температура={metadata['mean_temperature_coverage']:.2%}, "
        f"мощность={metadata['mean_power_coverage']:.2%}"
    )
    print(f"Последовательности: {SEQUENCE_PATH}")
    print(f"Описание наблюдений: {SAMPLE_PATH}")
    print(f"Метаданные: {METADATA_PATH}")


if __name__ == "__main__":
    main()
