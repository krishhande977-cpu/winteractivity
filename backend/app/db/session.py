import logging
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


def _build_engine():
    settings = get_settings()
    db_url = settings.DATABASE_URL

    if db_url.startswith("sqlite"):
        return (
            create_engine(db_url, connect_args={"check_same_thread": False}, pool_pre_ping=True),
            "sqlite",
        )

    try:
        pg_engine = create_engine(
            db_url,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 3},
        )
        with pg_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Connected to PostgreSQL database.")
        return pg_engine, "postgresql"
    except Exception as exc:
        if not settings.AUTO_SQLITE_FALLBACK:
            raise
        logger.warning(
            "PostgreSQL unavailable (%s). Falling back to local SQLite at %s",
            exc,
            settings.SQLITE_FALLBACK_PATH,
        )
        sqlite_url = f"sqlite:///{settings.SQLITE_FALLBACK_PATH}"
        return (
            create_engine(
                sqlite_url,
                connect_args={"check_same_thread": False},
                pool_pre_ping=True,
            ),
            "sqlite_fallback",
        )


engine, ACTIVE_DB_BACKEND = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
