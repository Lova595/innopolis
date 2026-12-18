import pandas as pd


def basic_quality_report(df: pd.DataFrame, key_columns: list[str]) -> dict[str, object]:
    """Return basic completeness, duplicate and shape indicators."""
    missing = df.isna().sum().sort_values(ascending=False)
    return {
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "duplicate_rows": int(df.duplicated().sum()),
        "duplicate_keys": int(df.duplicated(subset=key_columns).sum()),
        "missing_by_column": missing[missing > 0].to_dict(),
    }


def validate_feature_contract(
    df: pd.DataFrame,
    required_columns: list[str],
    key_columns: list[str] | None = None,
    maximum_missing_share: float = 0.95,
) -> dict[str, object]:
    """Validate a small batch before inference without mutating it."""
    missing_columns = sorted(set(required_columns).difference(df.columns))
    present = [column for column in required_columns if column in df.columns]
    missing_share = df[present].isna().mean().to_dict() if present else {}
    excessive_missing = {
        column: float(share)
        for column, share in missing_share.items()
        if share > maximum_missing_share
    }
    duplicate_keys = 0
    if key_columns and set(key_columns).issubset(df.columns):
        duplicate_keys = int(df.duplicated(key_columns).sum())
    passed = not missing_columns and not excessive_missing and duplicate_keys == 0
    return {
        "passed": passed,
        "rows": int(len(df)),
        "missing_columns": missing_columns,
        "excessive_missing": excessive_missing,
        "duplicate_keys": duplicate_keys,
    }
