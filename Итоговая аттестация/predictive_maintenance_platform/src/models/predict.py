"""Safe inference utilities for the tabular predictive-maintenance model."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from threading import Lock
from typing import Any

import joblib
import numpy as np
import pandas as pd

from src.config import settings


PROJECT_ROOT = Path(__file__).resolve().parents[2]
KNOWN_CATEGORICAL = {"machine_type_code", "line_id", "hour_of_day", "day_of_week"}


@dataclass(frozen=True)
class PredictionResult:
    probability: float
    threshold: float
    alert: bool
    risk_level: str
    recommendation: str
    missing_features: list[str]
    shadow_mode: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def resolve_model_path(configured_path: str | Path | None = None) -> Path:
    """Resolve configured and backward-compatible model locations."""
    configured = Path(configured_path or settings.model_path)
    candidates = [configured]
    if not configured.is_absolute():
        candidates.append(PROJECT_ROOT / configured)
    candidates.extend(
        [
            PROJECT_ROOT / "artifacts" / "models" / "best_model.joblib",
            PROJECT_ROOT / "artifacts" / "models" / "model.joblib",
        ]
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()
    first = candidates[1] if len(candidates) > 1 else candidates[0]
    return first.resolve()


def risk_level(probability: float, threshold: float) -> str:
    if probability >= threshold:
        return "Высокий"
    if probability >= threshold * 0.5:
        return "Средний"
    return "Низкий"


def recommendation(level: str) -> str:
    messages = {
        "Высокий": "Проверить оборудование инженером в приоритетном порядке.",
        "Средний": "Усилить наблюдение и проверить динамику телеметрии.",
        "Низкий": "Продолжить штатный мониторинг.",
    }
    return messages[level]


class ModelService:
    """Lazy, thread-safe loader for the joblib model bundle."""

    def __init__(self, model_path: str | Path | None = None) -> None:
        self.model_path = resolve_model_path(model_path)
        self._bundle: dict[str, Any] | None = None
        self._lock = Lock()
        self._load_error: str | None = None

    @property
    def ready(self) -> bool:
        return self._bundle is not None or self.model_path.exists()

    def load(self, force: bool = False) -> dict[str, Any]:
        if self._bundle is not None and not force:
            return self._bundle
        with self._lock:
            if self._bundle is not None and not force:
                return self._bundle
            if not self.model_path.exists():
                raise FileNotFoundError(f"Файл модели не найден: {self.model_path}")
            try:
                bundle = joblib.load(self.model_path)
            except Exception as error:  # pragma: no cover - external artifact
                self._load_error = f"{type(error).__name__}: {error}"
                raise RuntimeError(f"Не удалось загрузить модель: {self._load_error}") from error
            required = {"model", "features", "threshold"}
            missing = required.difference(bundle)
            if missing:
                raise ValueError(f"Артефакт модели не содержит поля: {sorted(missing)}")
            self._bundle = bundle
            self._load_error = None
            return bundle

    def info(self) -> dict[str, Any]:
        bundle = None
        if self.model_path.exists():
            try:
                bundle = self.load()
            except Exception:
                bundle = None
        return {
            "model_ready": bundle is not None,
            "model_path": str(self.model_path),
            "model_name": bundle.get("model_name") if bundle else None,
            "model_kind": bundle.get("kind") if bundle else None,
            "features_count": len(bundle.get("features", [])) if bundle else 0,
            "features": list(bundle.get("features", [])) if bundle else [],
            "threshold": float(bundle["threshold"]) if bundle else None,
            "training_end": bundle.get("training_end") if bundle else None,
            "shadow_mode": settings.shadow_mode,
            "load_error": self._load_error,
        }

    def _frame(self, feature_values: dict[str, Any]) -> tuple[pd.DataFrame, list[str]]:
        bundle = self.load()
        features = list(bundle["features"])
        missing_features = [name for name in features if name not in feature_values]
        row = {name: feature_values.get(name, np.nan) for name in features}
        frame = pd.DataFrame([row], columns=features)
        categorical = set(bundle.get("categorical", [])) | KNOWN_CATEGORICAL
        for column in categorical.intersection(features):
            frame[column] = frame[column].astype("string").fillna("UNKNOWN").astype(str)
        return frame, missing_features

    def predict_one(self, feature_values: dict[str, Any]) -> PredictionResult:
        bundle = self.load()
        frame, missing_features = self._frame(feature_values)
        model = bundle["model"]
        if bundle.get("kind", "logistic") == "dummy":
            probability = float(model.predict_proba(np.zeros((1, 1)))[:, 1][0])
        else:
            probability = float(model.predict_proba(frame)[:, 1][0])
        probability = float(np.clip(probability, 0.0, 1.0))
        threshold = float(bundle["threshold"])
        level = risk_level(probability, threshold)
        return PredictionResult(
            probability=probability,
            threshold=threshold,
            alert=probability >= threshold,
            risk_level=level,
            recommendation=recommendation(level),
            missing_features=missing_features,
            shadow_mode=settings.shadow_mode,
        )

    def predict_many(self, rows: list[dict[str, Any]]) -> list[PredictionResult]:
        return [self.predict_one(row) for row in rows]
