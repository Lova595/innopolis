import pandas as pd

from src.monitoring.data_quality import basic_quality_report, validate_feature_contract


def test_basic_quality_report() -> None:
    frame = pd.DataFrame(
        {"machine_id": [1, 1, 2], "prediction_time": [1, 1, 2], "value": [1.0, None, 3.0]}
    )
    report = basic_quality_report(frame, ["machine_id", "prediction_time"])
    assert report["rows"] == 3
    assert report["duplicate_keys"] == 1
    assert report["missing_by_column"]["value"] == 1


def test_feature_contract_detects_missing_column() -> None:
    frame = pd.DataFrame({"temperature": [1.0, 2.0]})
    report = validate_feature_contract(frame, ["temperature", "power"])
    assert report["passed"] is False
    assert report["missing_columns"] == ["power"]


def test_feature_contract_passes_clean_batch() -> None:
    frame = pd.DataFrame(
        {"machine_id": [1, 2], "prediction_time": [1, 2], "temperature": [80.0, 81.0]}
    )
    report = validate_feature_contract(
        frame,
        ["temperature"],
        key_columns=["machine_id", "prediction_time"],
    )
    assert report["passed"] is True
