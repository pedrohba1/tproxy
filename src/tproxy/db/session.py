from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from .models import Base

_engine = None
_session_factory = None


def get_engine(db_url: str = "sqlite+aiosqlite:///./tproxy.db"):
    global _engine
    if _engine is None:
        _engine = create_async_engine(db_url, echo=False)
    return _engine


def get_session_factory(db_url: str = "sqlite+aiosqlite:///./tproxy.db") -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        engine = get_engine(db_url)
        _session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return _session_factory


async def init_db(db_url: str = "sqlite+aiosqlite:///./tproxy.db") -> None:
    engine = get_engine(db_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_session(db_url: str = "sqlite+aiosqlite:///./tproxy.db"):
    session_factory = get_session_factory(db_url)
    async with session_factory() as session:
        yield session