"""FastAPI service for shadow-mode predictive-maintenance inference."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from src.config import settings
from src.models.predict import ModelService, PredictionResult


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    machine_id: int | str | None = None
    prediction_time: datetime | None = None
    features: dict[str, Any] = Field(
        ..., description="Значения признаков Gold-слоя, известные на момент прогноза."
    )


class PredictionResponse(BaseModel):
    machine_id: int | str | None
    prediction_time: datetime
    probability: float
    threshold: float
    alert: bool
    risk_level: str
    recommendation: str
    missing_features: list[str]
    shadow_mode: bool


class BatchPredictionRequest(BaseModel):
    rows: list[PredictionRequest] = Field(..., min_length=1, max_length=1000)


model_service = ModelService()
app = FastAPI(
    title="Predictive Maintenance API",
    version="1.0.0",
    description=(
        "Оценка риска поломки оборудования в следующие 6 часов. "
        "Сервис работает в shadow mode и не управляет оборудованием."
    ),
)


def response_from_result(
    request: PredictionRequest, result: PredictionResult
) -> PredictionResponse:
    return PredictionResponse(
        machine_id=request.machine_id,
        prediction_time=request.prediction_time or datetime.now(timezone.utc),
        **result.to_dict(),
    )


@app.get("/")
def root() -> dict[str, str | bool]:
    return {
        "service": "predictive-maintenance-api",
        "docs": "/docs",
        "shadow_mode": settings.shadow_mode,
    }


@app.get("/health")
def health() -> dict[str, str | bool]:
    return {
        "status": "ok",
        "model_ready": model_service.info()["model_ready"],
        "shadow_mode": settings.shadow_mode,
    }


@app.get("/model-info")
def model_info() -> dict[str, Any]:
    return model_service.info()


@app.post("/predict", response_model=PredictionResponse)
def predict(request: PredictionRequest) -> PredictionResponse:
    try:
        result = model_service.predict_one(request.features)
    except FileNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(error)
        ) from error
    except (ValueError, RuntimeError) as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(error)
        ) from error
    return response_from_result(request, result)


@app.post("/predict-batch", response_model=list[PredictionResponse])
def predict_batch(request: BatchPredictionRequest) -> list[PredictionResponse]:
    try:
        results = model_service.predict_many([row.features for row in request.rows])
    except FileNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(error)
        ) from error
    except (ValueError, RuntimeError) as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(error)
        ) from error
    return [
        response_from_result(row, result)
        for row, result in zip(request.rows, results)
    ]
