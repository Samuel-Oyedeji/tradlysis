"""Async database engine and session factory."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.config.settings import Settings

# Every statement gives up after this long. Without it a connection that died while idle (dropped
# by the pooler or the network without a reset) hangs the query, and whatever waits on it, forever.
COMMAND_TIMEOUT_SECONDS = 30
CONNECT_TIMEOUT_SECONDS = 15
# Pooled connections older than this are replaced on checkout instead of trusted after a long idle.
POOL_RECYCLE_SECONDS = 300


class Database:
    def __init__(self, settings: Settings) -> None:
        settings.require_database()
        connect_args: dict[str, Any] = {
            "command_timeout": COMMAND_TIMEOUT_SECONDS,
            "timeout": CONNECT_TIMEOUT_SECONDS,
        }
        if settings.database_uses_transaction_pooler:
            # Transaction poolers (e.g. Supabase on port 6543) hand each transaction to any server
            # connection, so asyncpg's prepared statement caches and numbered names must be off.
            connect_args |= {
                "statement_cache_size": 0,
                "prepared_statement_cache_size": 0,
                "prepared_statement_name_func": lambda: f"__asyncpg_{uuid4()}__",
            }
        self.engine: AsyncEngine = create_async_engine(
            settings.sqlalchemy_database_url,
            pool_pre_ping=True,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            # Wait for a free connection instead of failing when this process is busy.
            pool_timeout=60,
            pool_recycle=POOL_RECYCLE_SECONDS,
            connect_args=connect_args,
        )
        self.connect_args = connect_args
        self.sessionmaker = async_sessionmaker(self.engine, expire_on_commit=False)

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        """Session that commits on success and rolls back on error."""
        async with self.sessionmaker() as session:
            try:
                yield session
                await session.commit()
            except BaseException:
                await session.rollback()
                raise

    async def dispose(self) -> None:
        await self.engine.dispose()
