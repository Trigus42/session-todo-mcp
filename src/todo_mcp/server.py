"""TODO MCP Server - A session-scoped TODO management server."""

import uuid
from datetime import datetime, timezone, timedelta

from mcp.server.fastmcp import FastMCP
from sqlalchemy import select, and_, or_
from sqlalchemy.orm import selectinload

from .db import init_db, async_session
from .models import Todo, Tag, TodoMetadata, Annotation, Session, todo_tags

mcp = FastMCP(
    "todo-mcp",
    instructions="A TODO management MCP server with session-scoped and global task tracking.",
)


async def _ensure_db():
    """Ensure database is initialized."""
    await init_db()


async def _get_or_create_tag(db_session, tag_name: str) -> Tag:
    """Get existing tag or create new one."""
    result = await db_session.execute(select(Tag).where(Tag.name == tag_name))
    tag = result.scalar_one_or_none()
    if not tag:
        tag = Tag(name=tag_name)
        db_session.add(tag)
        await db_session.flush()
    return tag


# ─── Session Management ───────────────────────────────────────────────────────


@mcp.tool()
async def create_session(name: str | None = None) -> dict:
    """Create a new session and return its UUID. Use this session_id in subsequent calls to scope TODOs to this session.

    Args:
        name: Optional human-readable name for the session.
    """
    await _ensure_db()
    async with async_session() as db:
        session = Session(id=str(uuid.uuid4()), name=name)
        db.add(session)
        await db.commit()
        return session.to_dict()


@mcp.tool()
async def list_sessions() -> list[dict]:
    """List all sessions."""
    await _ensure_db()
    async with async_session() as db:
        result = await db.execute(select(Session).order_by(Session.created_at.desc()))
        sessions = result.scalars().all()
        return [s.to_dict() for s in sessions]


# ─── Session-Scoped TODO Tools ────────────────────────────────────────────────


@mcp.tool()
async def create_todo(
    session_id: str,
    summary: str,
    tags: list[str] | None = None,
    metadata: dict[str, str] | None = None,
    status: str = "pending",
) -> dict:
    """Create a new TODO within a session.

    Args:
        session_id: The session UUID to scope this TODO to.
        summary: Brief description of the task.
        tags: Optional list of tag names for categorization.
        metadata: Optional key/value pairs for additional context.
        status: Initial status (pending, in-progress, blocked, completed). Defaults to pending.
    """
    await _ensure_db()
    if status not in ("pending", "in-progress", "blocked", "completed"):
        return {"error": "Invalid status. Must be one of: pending, in-progress, blocked, completed"}

    async with async_session() as db:
        # Verify session exists
        result = await db.execute(select(Session).where(Session.id == session_id))
        if not result.scalar_one_or_none():
            return {"error": f"Session {session_id} not found. Create a session first."}

        tag_objects = []
        if tags:
            for tag_name in tags:
                tag_objects.append(await _get_or_create_tag(db, tag_name))

        meta_objects = []
        if metadata:
            for key, value in metadata.items():
                meta_objects.append(TodoMetadata(key=key, value=str(value)))

        todo = Todo(
            summary=summary,
            status=status,
            session_id=session_id,
            tags=tag_objects,
            metadata_items=meta_objects,
        )
        db.add(todo)
        await db.commit()
        await db.refresh(todo)
        return todo.to_dict()


@mcp.tool()
async def list_todos(
    session_id: str,
    status: str | None = None,
    tags: list[str] | None = None,
) -> list[dict]:
    """List TODOs within a session, optionally filtered by status and/or tags.

    Args:
        session_id: The session UUID to query TODOs from.
        status: Optional filter by status (pending, in-progress, blocked, completed).
        tags: Optional filter by tag names (returns TODOs with any of the given tags).
    """
    await _ensure_db()
    async with async_session() as db:
        query = select(Todo).where(Todo.session_id == session_id)

        if status:
            query = query.where(Todo.status == status)

        if tags:
            query = query.join(Todo.tags).where(Tag.name.in_(tags))

        query = query.order_by(Todo.created_at.desc())
        result = await db.execute(query)
        todos = result.unique().scalars().all()
        return [t.to_dict() for t in todos]


@mcp.tool()
async def update_todo_status(
    session_id: str,
    todo_id: str,
    status: str,
) -> dict:
    """Update the status of a TODO within a session.

    Args:
        session_id: The session UUID the TODO belongs to.
        todo_id: The TODO UUID to update.
        status: New status (pending, in-progress, blocked, completed).
    """
    await _ensure_db()
    if status not in ("pending", "in-progress", "blocked", "completed"):
        return {"error": "Invalid status. Must be one of: pending, in-progress, blocked, completed"}

    async with async_session() as db:
        result = await db.execute(
            select(Todo).where(and_(Todo.id == todo_id, Todo.session_id == session_id))
        )
        todo = result.scalar_one_or_none()
        if not todo:
            return {"error": f"TODO {todo_id} not found in session {session_id}"}

        todo.status = status
        todo.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(todo)
        return todo.to_dict()


@mcp.tool()
async def add_annotation(
    session_id: str,
    todo_id: str,
    content: str,
) -> dict:
    """Add a timestamped annotation/note to a TODO within a session.

    Args:
        session_id: The session UUID the TODO belongs to.
        todo_id: The TODO UUID to annotate.
        content: The annotation text.
    """
    await _ensure_db()
    async with async_session() as db:
        result = await db.execute(
            select(Todo).where(and_(Todo.id == todo_id, Todo.session_id == session_id))
        )
        todo = result.scalar_one_or_none()
        if not todo:
            return {"error": f"TODO {todo_id} not found in session {session_id}"}

        annotation = Annotation(todo_id=todo_id, content=content)
        db.add(annotation)
        await db.commit()
        await db.refresh(todo)
        return todo.to_dict()


@mcp.tool()
async def add_tags(
    session_id: str,
    todo_id: str,
    tags: list[str],
) -> dict:
    """Add tags to an existing TODO within a session.

    Args:
        session_id: The session UUID the TODO belongs to.
        todo_id: The TODO UUID to tag.
        tags: List of tag names to add.
    """
    await _ensure_db()
    async with async_session() as db:
        result = await db.execute(
            select(Todo)
            .options(selectinload(Todo.tags), selectinload(Todo.metadata_items), selectinload(Todo.annotations))
            .where(and_(Todo.id == todo_id, Todo.session_id == session_id))
        )
        todo = result.scalar_one_or_none()
        if not todo:
            return {"error": f"TODO {todo_id} not found in session {session_id}"}

        existing_tag_names = {t.name for t in todo.tags}
        for tag_name in tags:
            if tag_name not in existing_tag_names:
                tag = await _get_or_create_tag(db, tag_name)
                todo.tags.append(tag)

        await db.commit()
        await db.refresh(todo)
        return todo.to_dict()


@mcp.tool()
async def add_metadata(
    session_id: str,
    todo_id: str,
    metadata: dict[str, str],
) -> dict:
    """Add or update metadata key/value pairs on a TODO within a session.

    Args:
        session_id: The session UUID the TODO belongs to.
        todo_id: The TODO UUID to update.
        metadata: Key/value pairs to add or update.
    """
    await _ensure_db()
    async with async_session() as db:
        result = await db.execute(
            select(Todo)
            .options(selectinload(Todo.tags), selectinload(Todo.metadata_items), selectinload(Todo.annotations))
            .where(and_(Todo.id == todo_id, Todo.session_id == session_id))
        )
        todo = result.scalar_one_or_none()
        if not todo:
            return {"error": f"TODO {todo_id} not found in session {session_id}"}

        existing_keys = {m.key: m for m in todo.metadata_items}
        for key, value in metadata.items():
            if key in existing_keys:
                existing_keys[key].value = str(value)
            else:
                todo.metadata_items.append(TodoMetadata(key=key, value=str(value)))

        todo.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(todo)
        return todo.to_dict()


@mcp.tool()
async def get_todo(session_id: str, todo_id: str) -> dict:
    """Get a single TODO by ID within a session.

    Args:
        session_id: The session UUID the TODO belongs to.
        todo_id: The TODO UUID.
    """
    await _ensure_db()
    async with async_session() as db:
        result = await db.execute(
            select(Todo).where(and_(Todo.id == todo_id, Todo.session_id == session_id))
        )
        todo = result.scalar_one_or_none()
        if not todo:
            return {"error": f"TODO {todo_id} not found in session {session_id}"}
        return todo.to_dict()


@mcp.tool()
async def session_report(
    session_id: str,
    period: str = "today",
) -> dict:
    """Generate an activity report for a session.

    Args:
        session_id: The session UUID to report on.
        period: Report period - 'today' or 'yesterday'.
    """
    await _ensure_db()
    now = datetime.now(timezone.utc)
    if period == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = now
    elif period == "yesterday":
        start = (now - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        end = now.replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        return {"error": "Invalid period. Must be 'today' or 'yesterday'."}

    async with async_session() as db:
        # TODOs created in period
        created_result = await db.execute(
            select(Todo).where(
                and_(
                    Todo.session_id == session_id,
                    Todo.created_at >= start,
                    Todo.created_at < end if period == "yesterday" else Todo.created_at <= end,
                )
            )
        )
        created_todos = created_result.unique().scalars().all()

        # TODOs updated in period
        updated_result = await db.execute(
            select(Todo).where(
                and_(
                    Todo.session_id == session_id,
                    Todo.updated_at >= start,
                    Todo.updated_at < end if period == "yesterday" else Todo.updated_at <= end,
                    Todo.updated_at != Todo.created_at,
                )
            )
        )
        updated_todos = updated_result.unique().scalars().all()

        # Annotations created in period
        ann_result = await db.execute(
            select(Annotation)
            .join(Todo)
            .where(
                and_(
                    Todo.session_id == session_id,
                    Annotation.created_at >= start,
                    Annotation.created_at < end if period == "yesterday" else Annotation.created_at <= end,
                )
            )
        )
        annotations = ann_result.scalars().all()

        return {
            "period": period,
            "session_id": session_id,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "created": [t.to_dict() for t in created_todos],
            "updated": [t.to_dict() for t in updated_todos],
            "annotations_added": len(annotations),
            "summary": {
                "todos_created": len(created_todos),
                "todos_updated": len(updated_todos),
                "annotations_added": len(annotations),
            },
        }


# ─── Global TODO Tools ────────────────────────────────────────────────────────


@mcp.tool()
async def global_create_todo(
    summary: str,
    tags: list[str] | None = None,
    metadata: dict[str, str] | None = None,
    status: str = "pending",
    session_id: str | None = None,
) -> dict:
    """Create a TODO globally (not scoped to any session, unless session_id is explicitly provided).

    Args:
        summary: Brief description of the task.
        tags: Optional list of tag names for categorization.
        metadata: Optional key/value pairs for additional context.
        status: Initial status (pending, in-progress, blocked, completed). Defaults to pending.
        session_id: Optional session UUID to associate this TODO with a session.
    """
    await _ensure_db()
    if status not in ("pending", "in-progress", "blocked", "completed"):
        return {"error": "Invalid status. Must be one of: pending, in-progress, blocked, completed"}

    async with async_session() as db:
        if session_id:
            result = await db.execute(select(Session).where(Session.id == session_id))
            if not result.scalar_one_or_none():
                return {"error": f"Session {session_id} not found."}

        tag_objects = []
        if tags:
            for tag_name in tags:
                tag_objects.append(await _get_or_create_tag(db, tag_name))

        meta_objects = []
        if metadata:
            for key, value in metadata.items():
                meta_objects.append(TodoMetadata(key=key, value=str(value)))

        todo = Todo(
            summary=summary,
            status=status,
            session_id=session_id,
            tags=tag_objects,
            metadata_items=meta_objects,
        )
        db.add(todo)
        await db.commit()
        await db.refresh(todo)
        return todo.to_dict()


@mcp.tool()
async def global_list_todos(
    status: str | None = None,
    tags: list[str] | None = None,
) -> list[dict]:
    """List all TODOs across all sessions (global view), optionally filtered.

    Args:
        status: Optional filter by status (pending, in-progress, blocked, completed).
        tags: Optional filter by tag names (returns TODOs with any of the given tags).
    """
    await _ensure_db()
    async with async_session() as db:
        query = select(Todo)

        if status:
            query = query.where(Todo.status == status)

        if tags:
            query = query.join(Todo.tags).where(Tag.name.in_(tags))

        query = query.order_by(Todo.created_at.desc())
        result = await db.execute(query)
        todos = result.unique().scalars().all()
        return [t.to_dict() for t in todos]


@mcp.tool()
async def global_get_todo(todo_id: str) -> dict:
    """Get a single TODO by ID (global, any session).

    Args:
        todo_id: The TODO UUID.
    """
    await _ensure_db()
    async with async_session() as db:
        result = await db.execute(select(Todo).where(Todo.id == todo_id))
        todo = result.scalar_one_or_none()
        if not todo:
            return {"error": f"TODO {todo_id} not found"}
        return todo.to_dict()


@mcp.tool()
async def global_update_todo_status(todo_id: str, status: str) -> dict:
    """Update the status of any TODO (global, any session).

    Args:
        todo_id: The TODO UUID to update.
        status: New status (pending, in-progress, blocked, completed).
    """
    await _ensure_db()
    if status not in ("pending", "in-progress", "blocked", "completed"):
        return {"error": "Invalid status. Must be one of: pending, in-progress, blocked, completed"}

    async with async_session() as db:
        result = await db.execute(select(Todo).where(Todo.id == todo_id))
        todo = result.scalar_one_or_none()
        if not todo:
            return {"error": f"TODO {todo_id} not found"}

        todo.status = status
        todo.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(todo)
        return todo.to_dict()


@mcp.tool()
async def global_add_annotation(todo_id: str, content: str) -> dict:
    """Add a timestamped annotation/note to any TODO (global, any session).

    Args:
        todo_id: The TODO UUID to annotate.
        content: The annotation text.
    """
    await _ensure_db()
    async with async_session() as db:
        result = await db.execute(select(Todo).where(Todo.id == todo_id))
        todo = result.scalar_one_or_none()
        if not todo:
            return {"error": f"TODO {todo_id} not found"}

        annotation = Annotation(todo_id=todo_id, content=content)
        db.add(annotation)
        await db.commit()
        await db.refresh(todo)
        return todo.to_dict()


@mcp.tool()
async def global_report(period: str = "today") -> dict:
    """Generate a global activity report across all sessions.

    Args:
        period: Report period - 'today' or 'yesterday'.
    """
    await _ensure_db()
    now = datetime.now(timezone.utc)
    if period == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = now
    elif period == "yesterday":
        start = (now - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        end = now.replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        return {"error": "Invalid period. Must be 'today' or 'yesterday'."}

    async with async_session() as db:
        created_result = await db.execute(
            select(Todo).where(
                and_(
                    Todo.created_at >= start,
                    Todo.created_at < end if period == "yesterday" else Todo.created_at <= end,
                )
            )
        )
        created_todos = created_result.unique().scalars().all()

        updated_result = await db.execute(
            select(Todo).where(
                and_(
                    Todo.updated_at >= start,
                    Todo.updated_at < end if period == "yesterday" else Todo.updated_at <= end,
                    Todo.updated_at != Todo.created_at,
                )
            )
        )
        updated_todos = updated_result.unique().scalars().all()

        ann_result = await db.execute(
            select(Annotation).where(
                and_(
                    Annotation.created_at >= start,
                    Annotation.created_at < end if period == "yesterday" else Annotation.created_at <= end,
                )
            )
        )
        annotations = ann_result.scalars().all()

        return {
            "period": period,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "created": [t.to_dict() for t in created_todos],
            "updated": [t.to_dict() for t in updated_todos],
            "annotations_added": len(annotations),
            "summary": {
                "todos_created": len(created_todos),
                "todos_updated": len(updated_todos),
                "annotations_added": len(annotations),
            },
        }


@mcp.tool()
async def delete_todo(todo_id: str, session_id: str | None = None) -> dict:
    """Delete a TODO by ID. If session_id is provided, only deletes if it belongs to that session.

    Args:
        todo_id: The TODO UUID to delete.
        session_id: Optional session UUID to scope the deletion.
    """
    await _ensure_db()
    async with async_session() as db:
        query = select(Todo).where(Todo.id == todo_id)
        if session_id:
            query = query.where(Todo.session_id == session_id)

        result = await db.execute(query)
        todo = result.scalar_one_or_none()
        if not todo:
            return {"error": f"TODO {todo_id} not found"}

        await db.delete(todo)
        await db.commit()
        return {"deleted": todo_id}
