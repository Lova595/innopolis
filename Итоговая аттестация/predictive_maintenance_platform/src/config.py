from dataclasses import dataclass
from os import getenv
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    db_host: str = getenv("DB_HOST", "localhost")
    db_port: int = int(getenv("DB_PORT", "5432"))
    db_name: str = getenv("DB_NAME", "manufacturing")
    db_user: str = getenv("DB_USER", "postgres")
    db_password: str = getenv("DB_PASSWORD", "")
    source_csv_path: Path = Path(getenv("SOURCE_CSV_PATH", "data/gold/manufacturing_ml_dataset.csv"))
    forecast_results_path: Path = Path(getenv("FORECAST_RESULTS_PATH", "data/gold/forecast_observations.csv"))
    recommendations_path: Path = Path(getenv("RECOMMENDATIONS_PATH", "data/gold/machine_recommendations.csv"))
    model_path: Path = Path(getenv("MODEL_PATH", "artifacts/models/best_model.joblib"))
    mlflow_tracking_uri: str = getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
    mlflow_experiment_name: str = getenv("MLFLOW_EXPERIMENT_NAME", "predictive-maintenance")
    shadow_mode: bool = getenv("SHADOW_MODE", "true").lower() in {"1", "true", "yes", "on"}
    api_url: str = getenv("API_URL", "http://localhost:8000")
    api_timeout_seconds: float = float(getenv("API_TIMEOUT_SECONDS", "5"))

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


settings = Settings()
