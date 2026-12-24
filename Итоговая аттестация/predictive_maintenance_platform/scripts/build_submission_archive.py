"""Build a self-contained archive for final attestation review."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import sys
import zipfile
from datetime import datetime
from importlib import metadata
from pathlib import Path, PurePosixPath


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "dist"

FULL_ONLY_FILES = {
    "data/bronze/manufacturing.tar",
    "data/silver/minute_telemetry.parquet",
    "data/silver/failure_target_hourly.parquet",
    "data/silver/silver.metadata.json",
}
ARCHIVE_ROOT = "predictive_maintenance_platform"

REQUIRED_FILES = [
    "README.md",
    "docs/user_guide.md",
    "docs/runbook.md",
    "scripts/export_silver_dataset.py",
    "artifacts/metrics/sequence_split_indices.npz",
    "artifacts/metrics/sequence_samples_with_split.parquet",
    "artifacts/metrics/walk_forward_predictions.parquet",
    "data/gold/predictive_maintenance_sequences_60m.metadata.json",
    "data/gold/predictive_maintenance_sequences_60m.parquet",
    "data/gold/predictive_maintenance_gold.metadata.json",
    "data/gold/predictive_maintenance_gold.csv",
    "data/silver/silver.metadata.json",
    "data/silver/failure_target_hourly.parquet",
    "data/silver/minute_telemetry.parquet",
    "data/bronze/sensor_type_summary.csv",
    "data/bronze/sensor_interval_summary.csv",
    "data/bronze/manufacturing.tar",
    "app/pages/4_economics.py",
    "app/pages/3_model_quality.py",
    "app/pages/2_machine_card.py",
    "app/pages/1_monitoring.py",
    "SUBMISSION.txt",
    "requirements.txt",
    "requirements-cnn.txt",
    ".env.example",
    "docker-compose.yml",
    "notebooks/01_data_quality_and_split.ipynb",
    "notebooks/02_model_experiments.ipynb",
    "notebooks/03_drift_and_stability.ipynb",
    "notebooks/04_walk_forward_validation.ipynb",
    "notebooks/05_business_threshold.ipynb",
    "notebooks/06_sequence_data_preparation.ipynb",
    "notebooks/07_sequence_model.ipynb",
    "data/gold/predictive_maintenance_gold.parquet",
    "data/gold/predictive_maintenance_sequences_60m.npz",
    "artifacts/models/best_model.joblib",
    "artifacts/models/sequence_logistic.joblib",
    "artifacts/models/maintenance_1d_cnn.pt",
    "artifacts/metrics/selected_model_test_metrics.json",
    "artifacts/metrics/sequence_model_comparison.csv",
    "artifacts/metrics/test_predictions.parquet",
]

EXCLUDED_PARTS = {
    ".git",
    ".venv",
    "venv",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".ipynb_checkpoints",
    ".vscode",
    ".idea",
    "__pycache__",
    "mlruns",
    "dist",
}
EXCLUDED_NAMES = {".env", "mlflow.db", ".DS_Store", "Thumbs.db"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".tar", ".dump", ".backup", ".zip"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_included(path: Path, mode: str = "full") -> bool:
    relative = path.relative_to(PROJECT_ROOT)

    if mode == "minimal" and relative.as_posix() in FULL_ONLY_FILES:
        return False

    if not path.is_file() or path.is_symlink():
        return False

    if any(part in EXCLUDED_PARTS for part in relative.parts):
        return False

    if path.name in EXCLUDED_NAMES:
        return False

    if path.name in {
        "CHECKSUMS.sha256",
        "archive_manifest.json",
        "ENVIRONMENT_VERSIONS.txt",
    }:
        return False

    if path.name.startswith(".env") and path.name != ".env.example":
        return False

    if path.suffix.lower() in {".pem", ".key"}:
        return False

    if relative.parts[:2] in {
        ("data", "bronze"),
        ("data", "silver"),
    }:
        return (
            relative.as_posix() in REQUIRED_FILES
            or path.name == ".gitkeep"
        )

    if path.suffix.lower() in EXCLUDED_SUFFIXES:
        return False

    return True


def validate(mode: str = "full") -> list[str]:
    return [
        name for name in REQUIRED_FILES
        if not (mode == "minimal" and name in FULL_ONLY_FILES)
        and (
            not (PROJECT_ROOT / name).is_file()
            or not is_included(PROJECT_ROOT / name, mode)
        )
    ]


def installed_versions() -> str:
    lines = [
        f"Python=={platform.python_version()}",
        f"Platform={platform.platform()}",
        "",
        "Installed project dependencies:",
    ]
    names: set[str] = set()
    for requirements_name in ("requirements.txt", "requirements-cnn.txt"):
        path = PROJECT_ROOT / requirements_name
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            package = re.split(r"[<>=!~\[]", line, maxsplit=1)[0].strip()
            if package:
                names.add(package)
    for name in sorted(names, key=str.lower):
        try:
            lines.append(f"{name}=={metadata.version(name)}")
        except metadata.PackageNotFoundError:
            lines.append(f"{name}=not installed in archive-building environment")
    return "\n".join(lines) + "\n"


def build(output: Path, mode: str = "full") -> tuple[int, int]:
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(
        (path for path in PROJECT_ROOT.rglob("*") if is_included(path, mode)),
        key=lambda path: path.as_posix(),
    )
    manifest_files = []
    total_size = 0
    for path in files:
        relative = path.relative_to(PROJECT_ROOT).as_posix()
        size = path.stat().st_size
        total_size += size
        manifest_files.append({"path": relative, "size_bytes": size, "sha256": sha256(path)})

    manifest = {
        "project": "predictive-maintenance-platform",
        "archive_mode": mode,
        "excluded_data_files": (
            sorted(FULL_ONLY_FILES) if mode == "minimal" else []
        ),
        "author": "Любовь Шумилова",
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "python": sys.version,
        "files_count": len(files),
        "uncompressed_size_bytes": total_size,
        "files": manifest_files,
    }
    checksums = "\n".join(
        f"{item['sha256']}  {item['path']}" for item in manifest_files
    ) + "\n"

    with zipfile.ZipFile(
        output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True
    ) as archive:
        for path in files:
            relative = PurePosixPath(ARCHIVE_ROOT) / path.relative_to(PROJECT_ROOT).as_posix()
            archive.write(path, relative.as_posix())

        archive.writestr(f"{ARCHIVE_ROOT}/ENVIRONMENT_VERSIONS.txt", installed_versions())
        archive.writestr(
            f"{ARCHIVE_ROOT}/archive_manifest.json",
            json.dumps(manifest, ensure_ascii=False, indent=2),
        )
        archive.writestr(f"{ARCHIVE_ROOT}/CHECKSUMS.sha256", checksums)
    return len(files), total_size


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        choices=("full", "minimal"),
        default="full",
    )
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()

    if args.output is None:
        args.output = OUTPUT_DIR / (
            f"predictive_maintenance_submission_{args.mode}.zip"
        )

    print(f"Режим сборки: {args.mode}")

    missing = validate(args.mode)
    if missing:
        print("Не хватает обязательных файлов:")
        for name in missing:
            print(f"  - {name}")
        raise SystemExit(1)
    print("Проверка обязательных файлов пройдена.")
    if args.check_only:
        return

    count, total_size = build(args.output, args.mode)
    archive_size = args.output.stat().st_size
    print(f"Архив создан: {args.output}")
    print(f"Файлов: {count}")
    print(f"Исходный объём: {total_size / 1024 / 1024:.2f} МБ")
    print(f"Размер архива: {archive_size / 1024 / 1024:.2f} МиБ")
    print(f"Размер в байтах: {archive_size:,}")

    if args.mode == "minimal":
        if archive_size >= 50_000_000:
            raise SystemExit("Минимальный архив превышает лимит 50 МБ.")
        print("Ограничение 50 МБ соблюдено.")


if __name__ == "__main__":
    main()
