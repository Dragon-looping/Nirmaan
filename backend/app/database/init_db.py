"""Database initialization utilities."""

from sqlalchemy.engine import Engine

from app.database.base import Base
from app.database.session import engine as default_engine


def init_db(target_engine: Engine | None = None) -> None:
    """Import all models and create database tables if they do not exist."""
    # Ensure all SQLAlchemy models are registered on Base.metadata before create_all.
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=target_engine or default_engine)
