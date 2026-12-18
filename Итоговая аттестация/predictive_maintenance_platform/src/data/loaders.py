from pathlib import Path

import pandas as pd


def load_csv(path: str | Path, parse_dates: list[str] | None = None) -> pd.DataFrame:
    """Load a CSV with an explicit and readable missing-file error."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Файл данных не найден: {file_path}")
    return pd.read_csv(file_path, parse_dates=parse_dates)
