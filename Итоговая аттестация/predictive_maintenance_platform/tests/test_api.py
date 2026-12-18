from fastapi.testclient import TestClient

from services.api import main as api_main
from src.models.predict import PredictionResult


client = TestClient(api_main.app)


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["shadow_mode"] is True
    assert "model_ready" in payload


def test_model_info_is_safe_without_model() -> None:
    response = client.get("/model-info")
    assert response.status_code == 200
    assert "model_ready" in response.json()
    assert response.json()["shadow_mode"] is True


def test_prediction_contract_with_stub(monkeypatch) -> None:
    class StubService:
        def predict_one(self, features):
            assert features["temperature_avg_1h"] == 88.0
            return PredictionResult(
                probability=0.8,
                threshold=0.6,
                alert=True,
                risk_level="Высокий",
                recommendation="Проверить оборудование инженером в приоритетном порядке.",
                missing_features=[],
                shadow_mode=True,
            )

    monkeypatch.setattr(api_main, "model_service", StubService())
    response = client.post(
        "/predict",
        json={
            "machine_id": 7,
            "prediction_time": "2025-06-01T10:00:00+11:00",
            "features": {"temperature_avg_1h": 88.0},
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["alert"] is True
    assert payload["risk_level"] == "Высокий"
    assert payload["shadow_mode"] is True
