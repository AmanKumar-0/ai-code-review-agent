"""Database configuration and session management."""

from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import StaticPool
import structlog

from app.core.config import settings

logger = structlog.get_logger(__name__)

# SQLAlchemy Base
Base = declarative_base()

# Synchronous engine for Celery and migrations
sync_engine = create_engine(
    settings.database_url_sync,
    pool_pre_ping=True,
    echo=settings.DEBUG,
)

# Asynchronous engine for FastAPI
async_engine = create_async_engine(
    settings.database_url_async,
    pool_pre_ping=True,
    echo=settings.DEBUG,
)

# Session makers
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=sync_engine
)

AsyncSessionLocal = async_sessionmaker(
    async_engine,
    class_=AsyncSession,
    expire_on_commit=False
)

@event.listens_for(sync_engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Set SQLite pragmas for better performance (if using SQLite)."""
    if "sqlite" in settings.DATABASE_URL:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

async def init_db():
    """Initialize database tables."""
    try:
        async with async_engine.begin() as conn:
            # Import all models here to ensure they are registered
            from app.models import database  # noqa
            
            # Create all tables
            await conn.run_sync(Base.metadata.create_all)
            logger.info("Database initialized successfully")
    except Exception as e:
        logger.error("Failed to initialize database", error=str(e))
        raise

async def get_db():
    """Dependency to get async database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

def get_sync_db():
    """Get synchronous database session for Celery tasks."""
    db = SessionLocal()
    try:
        return db
    finally:
        db.close()
