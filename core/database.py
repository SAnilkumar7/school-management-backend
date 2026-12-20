from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from core.config import settings
from models.base import Base

is_sqlite = settings.DATABASE_URL.startswith("sqlite")

engine_kwargs = {
    "echo": False,
    "future": True,
}

if is_sqlite:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs.update({
        "pool_size": 10,
        "max_overflow": 20,
        "pool_timeout": 30,
        "pool_recycle": 1800,
        "pool_pre_ping": True,
    })

engine = create_async_engine(settings.DATABASE_URL, **engine_kwargs)

async_session_maker = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def init_db() -> None:
    """Creates tables and seeds initial institutional data if empty."""
    # Import all models so Base.metadata registers every table
    import models.user  # noqa: F401
    import models.academic  # noqa: F401
    import models.result  # noqa: F401
    import models.content  # noqa: F401
    import models.lms  # noqa: F401
    import models.audit  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    from services.seed_service import ensure_initial_seed
    async with async_session_maker() as session:
        await ensure_initial_seed(session)


async def close_db() -> None:
    """Closes all connections in the pool gracefully."""
    await engine.dispose()


async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for yielding an async session within a transaction context."""
    async with async_session_maker() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
