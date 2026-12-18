"""Register completed notebook experiments in the running MLflow server.

The notebooks save reproducible metrics and models under ``artifacts``.  This
script transfers those results to the Docker MLflow tracking server without
retraining the models.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
from pathlib import Path

import mlflow
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]

METRIC_NAMES = {
    "ROC-AUC": "roc_auc",
    "ROC_AUC": "roc_auc",
    "PR-AUC": "pr_auc",
    "PR_AUC": "pr_auc",
    "Precision": "precision",
    "Recall": "recall",
    "F1": "f1",
    "F2": "f2",
    "Balanced accuracy": "balanced_accuracy",
    "Threshold": "threshold",
    "Порог": "threshold",
    "Предупреждений": "alerts",
    "Alerts": "alerts",
    "Доля предупреждений, %": "alert_share_pct",
}

OPERATIONAL_NAMES = {
    "Событий": "events",
    "Обнаружено": "detected_events",
    "Event recall": "event_recall",
    "Принято предупреждений": "accepted_alerts",
    "Ложных предупреждений": "false_alerts",
    "Операционная precision": "operational_precision",
    "Ложных на 100 машино-дней": "false_alerts_per_100_machine_days",
    "Медианное упреждение, ч": "median_lead_time_hours",
}


def numeric(value: object) -> float | None:
    """Return a finite numeric value accepted by MLflow."""
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def slug(value: object) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")
    return text or "run"


def collect_metrics(row: pd.Series, mapping: dict[str, str], prefix: str) -> dict[str, float]:
    result: dict[str, float] = {}
    for column, metric_name in mapping.items():
        if column not in row:
            continue
        value = numeric(row[column])
        if value is not None:
            result[f"{prefix}_{metric_name}"] = value
    return result


def already_registered(experiment_id: str, registration_key: str) -> bool:
    escaped = registration_key.replace("'", "\\'")
    runs = mlflow.search_runs(
        experiment_ids=[experiment_id],
        filter_string=f"tags.registration_key = '{escaped}'",
        max_results=1,
    )
    return not runs.empty


def log_sequence_runs(
    metrics_dir: Path,
    models_dir: Path,
    experiment_id: str,
    force: bool,
) -> int:
    comparison_path = metrics_dir / "sequence_model_comparison.csv"
    if not comparison_path.exists():
        return 0

    comparison = pd.read_csv(comparison_path)
    operational_path = metrics_dir / "sequence_operational_comparison.csv"
    operational = pd.read_csv(operational_path) if operational_path.exists() else pd.DataFrame()
    logged = 0

    for model_name, model_rows in comparison.groupby("Модель", sort=False):
        registration_key = f"sequence-{slug(model_name)}"
        if not force and already_registered(experiment_id, registration_key):
            print(f"Пропуск: {model_name} уже зарегистрирована")
            continue

        parameters = {
            "model": str(model_name),
            "dataset": "60-minute sequences",
            "sequence_length": 60,
            "channels": 4,
            "selection_metric": "validation_pr_auc",
            "split_strategy": "chronological_with_6h_purge",
        }
        metrics: dict[str, float] = {}
        for _, row in model_rows.iterrows():
            split = "validation" if str(row["Выборка"]).lower().startswith("вал") else "test"
            metrics.update(collect_metrics(row, METRIC_NAMES, split))

        if not operational.empty:
            selected = operational[operational["Модель"] == model_name]
            for _, row in selected.iterrows():
                split = "validation" if str(row["Выборка"]).lower().startswith("вал") else "test"
                metrics.update(collect_metrics(row, OPERATIONAL_NAMES, split))

        with mlflow.start_run(run_name=f"Sequence — {model_name}"):
            mlflow.set_tags({
                "registration_key": registration_key,
                "stage": "research",
                "source": "notebook-07",
                "decision": "rejected" if str(model_name) == "1D CNN" else "baseline",
            })
            mlflow.log_params(parameters)
            mlflow.log_metrics(metrics)
            mlflow.log_artifact(str(comparison_path), artifact_path="metrics")
            if operational_path.exists():
                mlflow.log_artifact(str(operational_path), artifact_path="metrics")

            if str(model_name) == "1D CNN":
                model_path = models_dir / "maintenance_1d_cnn.pt"
                history_path = metrics_dir / "sequence_cnn_training_history.csv"
            else:
                model_path = models_dir / "sequence_logistic.joblib"
                history_path = None
            if model_path.exists():
                mlflow.log_artifact(str(model_path), artifact_path="model")
            if history_path and history_path.exists():
                mlflow.log_artifact(str(history_path), artifact_path="training")

        print(f"Зарегистрирован запуск: Sequence — {model_name}")
        logged += 1
    return logged


def log_hourly_runs(metrics_dir: Path, models_dir: Path, experiment_id: str, force: bool) -> int:
    comparison_path = metrics_dir / "validation_model_comparison.csv"
    if not comparison_path.exists():
        return 0

    comparison = pd.read_csv(comparison_path)
    logged = 0
    for _, row in comparison.iterrows():
        model_name = row.get("Модель", "Model")
        feature_set = row.get("Набор признаков", "unknown")
        registration_key = f"hourly-{slug(model_name)}-{slug(feature_set)}"
        if not force and already_registered(experiment_id, registration_key):
            continue
        metrics = collect_metrics(row, METRIC_NAMES, "validation")
        with mlflow.start_run(run_name=f"Hourly — {model_name} — {feature_set}"):
            mlflow.set_tags({
                "registration_key": registration_key,
                "stage": "research",
                "source": "notebook-02",
            })
            mlflow.log_params({"model": str(model_name), "feature_set": str(feature_set)})
            mlflow.log_metrics(metrics)
            mlflow.log_artifact(str(comparison_path), artifact_path="metrics")
        logged += 1

    selected_metrics = metrics_dir / "selected_model_test_metrics.json"
    selected_model = models_dir / "best_model.joblib"
    if selected_metrics.exists() or selected_model.exists():
        # Attach final artifacts to a separate, clearly identified deployment-candidate run.
        registration_key = "hourly-selected-model"
        if force or not already_registered(experiment_id, registration_key):
            with mlflow.start_run(run_name="Hourly — selected model — test"):
                mlflow.set_tags({"registration_key": registration_key, "stage": "shadow"})
                if selected_metrics.exists():
                    payload = json.loads(selected_metrics.read_text(encoding="utf-8"))
                    mlflow.log_params({
                        "model": str(payload.get("model_name", "selected model")),
                        "threshold": payload.get("threshold", "unknown"),
                    })
                    test_metrics = pd.Series(payload.get("test_metrics", {}))
                    mlflow.log_metrics(collect_metrics(test_metrics, METRIC_NAMES, "test"))
                    mlflow.log_artifact(str(selected_metrics), artifact_path="metrics")
                if selected_model.exists():
                    mlflow.log_artifact(str(selected_model), artifact_path="model")
            logged += 1
    return logged


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tracking-uri",
        default=os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000"),
    )
    parser.add_argument(
        "--experiment",
        default=os.getenv("MLFLOW_EXPERIMENT_NAME", "predictive-maintenance"),
    )
    parser.add_argument("--metrics-dir", type=Path, default=PROJECT_ROOT / "artifacts" / "metrics")
    parser.add_argument("--models-dir", type=Path, default=PROJECT_ROOT / "artifacts" / "models")
    parser.add_argument("--force", action="store_true", help="Create new runs even if they already exist")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    mlflow.set_tracking_uri(args.tracking_uri)
    experiment = mlflow.set_experiment(args.experiment)
    logged = log_hourly_runs(args.metrics_dir, args.models_dir, experiment.experiment_id, args.force)
    logged += log_sequence_runs(args.metrics_dir, args.models_dir, experiment.experiment_id, args.force)
    if logged == 0:
        expected = [
            args.metrics_dir / "validation_model_comparison.csv",
            args.metrics_dir / "sequence_model_comparison.csv",
        ]
        if not any(path.exists() for path in expected):
            raise SystemExit(
                "Не найдены таблицы метрик. Сначала выполните notebooks/02_model_experiments.ipynb "
                "и notebooks/07_sequence_model.ipynb."
            )
        print("Новых запусков нет: результаты уже зарегистрированы. Используйте --force для повторной записи.")
    else:
        print(f"Готово: зарегистрировано запусков — {logged}")
        print(f"MLflow: {args.tracking_uri} / эксперимент {args.experiment}")


if __name__ == "__main__":
    main()
