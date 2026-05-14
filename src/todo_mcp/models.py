"""SQLAlchemy models for the TODO MCP server."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    ForeignKey,
    String,
    Text,
    Table,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


todo_tags = Table(
    "todo_tags",
    Base.metadata,
    Column("todo_id", String(36), ForeignKey("todos.id"), primary_key=True),
    Column("tag_id", String(36), ForeignKey("tags.id"), primary_key=True),
)


class Todo(Base):
    __tablename__ = "todos"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String(36), ForeignKey("sessions.id"), nullable=True)
    summary = Column(Text, nullable=False)
    status = Column(
        Enum("pending", "in-progress", "blocked", "completed", name="todo_status"),
        nullable=False,
        default="pending",
    )
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    tags = relationship("Tag", secondary=todo_tags, back_populates="todos", lazy="selectin")
    metadata_items = relationship("TodoMetadata", back_populates="todo", lazy="selectin", cascade="all, delete-orphan")
    annotations = relationship("Annotation", back_populates="todo", lazy="selectin", cascade="all, delete-orphan")
    session = relationship("Session", back_populates="todos")

    def to_dict(self):
        return {
            "id": self.id,
            "session_id": self.session_id,
            "summary": self.summary,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "tags": [t.name for t in self.tags],
            "metadata": {m.key: m.value for m in self.metadata_items},
            "annotations": [a.to_dict() for a in self.annotations],
        }


class Tag(Base):
    __tablename__ = "tags"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(100), unique=True, nullable=False)

    todos = relationship("Todo", secondary=todo_tags, back_populates="tags")


class TodoMetadata(Base):
    __tablename__ = "todo_metadata"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    todo_id = Column(String(36), ForeignKey("todos.id"), nullable=False)
    key = Column(String(100), nullable=False)
    value = Column(Text, nullable=False)

    todo = relationship("Todo", back_populates="metadata_items")


class Annotation(Base):
    __tablename__ = "annotations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    todo_id = Column(String(36), ForeignKey("todos.id"), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    todo = relationship("Todo", back_populates="annotations")

    def to_dict(self):
        return {
            "id": self.id,
            "content": self.content,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Session(Base):
    __tablename__ = "sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(200), nullable=True)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    todos = relationship("Todo", back_populates="session", lazy="selectin")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
