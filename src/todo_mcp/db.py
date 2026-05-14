"""Database setup for the TODO MCP server."""

import os
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from .models import Base

# Store database in a well-known location
DB_DIR = Path(os.environ.get("TODO_MCP_DB_DIR", Path.home() / ".todo-mcp"))
DB_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DB_DIR / "todos.db"

DATABASE_URL = f"sqlite+aiosqlite:///{DB_PATH}"

engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    connect_args={"timeout": 30},  # SQLite busy timeout - waits up to 30s for locks
)

async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_db():
    """Create all tables if they don't exist."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_session() -> AsyncSession:
    """Get a new async session."""
    async with async_session() as session:
        yield session
