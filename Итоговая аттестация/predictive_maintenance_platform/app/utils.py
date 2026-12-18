"""Shared loaders and API helpers for the Streamlit application."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pandas as pd
import requests


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
METRICS_DIR = ARTIFACTS_DIR / "metrics"
DATA_DIR = PROJECT_ROOT / "data" / "gold"
API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
API_TIMEOUT = float(os.getenv("API_TIMEOUT_SECONDS", "5"))


def read_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def api_get(endpoint: str) -> dict[str, Any] | None:
    try:
        response = requests.get(
            f"{API_URL}/{endpoint.lstrip('/')}", timeout=API_TIMEOUT
        )
        response.raise_for_status()
        return response.json()
    except requests.RequestException:
        return None


def load_test_predictions() -> pd.DataFrame | None:
    path = METRICS_DIR / "test_predictions.parquet"
    if not path.exists():
        return None
    frame = pd.read_parquet(path)
    if "prediction_time" in frame:
        frame["prediction_time"] = pd.to_datetime(frame["prediction_time"])
    return frame


def load_gold(columns: list[str] | None = None) -> pd.DataFrame | None:
    path = DATA_DIR / "predictive_maintenance_gold.parquet"
    if not path.exists():
        return None
    frame = pd.read_parquet(path, columns=columns)
    if "prediction_time" in frame:
        frame["prediction_time"] = pd.to_datetime(frame["prediction_time"])
    return frame


def risk_category(probability: pd.Series, threshold: float) -> pd.Series:
    return pd.cut(
        probability,
        bins=[-float("inf"), threshold * 0.5, threshold, float("inf")],
        labels=["Низкий", "Средний", "Высокий"],
        right=False,
    )
