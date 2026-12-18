from src.evaluation.metrics import ErrorCosts, expected_error_cost
from src.models.predict import recommendation, risk_level


def test_risk_levels() -> None:
    assert risk_level(0.8, 0.6) == "Высокий"
    assert risk_level(0.4, 0.6) == "Средний"
    assert risk_level(0.2, 0.6) == "Низкий"


def test_recommendation_never_requests_automatic_stop() -> None:
    text = recommendation("Высокий").lower()
    assert "останов" not in text
    assert "инженер" in text


def test_expected_error_cost() -> None:
    costs = ErrorCosts(false_positive=10.0, false_negative=100.0, true_positive_action=5.0)
    assert expected_error_cost(3, 2, 1, costs) == 235.0
