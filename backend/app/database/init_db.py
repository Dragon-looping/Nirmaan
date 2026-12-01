"""Database initialization and lightweight SQLite schema migration helpers."""

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.database.base import Base
from app.database.session import engine as default_engine

_SQLITE_MIGRATIONS: dict[str, list[tuple[str, str]]] = {
    "team_members": [
        ("experience_level", "VARCHAR(32) NOT NULL DEFAULT 'intermediate'"),
        ("preferred_technologies", "JSON NOT NULL DEFAULT '[]'"),
        ("availability_hours", "INTEGER NOT NULL DEFAULT 24"),
    ],
    "tasks": [
        ("task_key", "VARCHAR(80)"),
        ("related_component", "VARCHAR(120)"),
        ("estimated_hours", "FLOAT NOT NULL DEFAULT 2.0"),
        ("complexity", "VARCHAR(24) NOT NULL DEFAULT 'medium'"),
        ("dependencies", "JSON NOT NULL DEFAULT '[]'"),
        ("recommended_tools", "JSON NOT NULL DEFAULT '[]'"),
        ("start_hour", "FLOAT"),
        ("end_hour", "FLOAT"),
        ("is_critical", "BOOLEAN NOT NULL DEFAULT 0"),
    ],
}


def _ensure_sqlite_columns(target_engine: Engine) -> None:
    """Add any newly introduced columns to existing SQLite tables idempotently."""
    if target_engine.dialect.name != "sqlite":
        return

    with target_engine.begin() as conn:
        for table_name, columns in _SQLITE_MIGRATIONS.items():
            rows = conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
            existing = {row[1] for row in rows}
            for col_name, col_ddl in columns:
                if col_name not in existing:
                    conn.execute(
                        text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_ddl}")
                    )


def init_db(target_engine: Engine | None = None) -> None:
    """Import all models, create missing tables, and apply lightweight SQLite migrations."""
    import app.models  # noqa: F401

    resolved = target_engine or default_engine
    Base.metadata.create_all(bind=resolved)
    _ensure_sqlite_columns(resolved)
