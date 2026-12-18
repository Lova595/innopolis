from sqlalchemy import Engine, create_engine, text

from src.config import settings


def get_engine() -> Engine:
    """Create a SQLAlchemy engine using values from the local .env file."""
    return create_engine(settings.database_url, pool_pre_ping=True)


def check_connection() -> bool:
    """Return True when PostgreSQL accepts a simple query."""
    with get_engine().connect() as connection:
        return connection.execute(text("SELECT 1")).scalar_one() == 1
