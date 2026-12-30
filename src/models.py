"""
Copyleft 2026, Germano Castanho
Licensed under the GNU GPL v3.0
"""

from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db import db


def current_time() -> datetime:
    """Returns the current datetime in UTC, used as the default creation and update timestamp for all model records."""

    return datetime.now(UTC)


class Board(db.Model):
    """Represents the single Kanban board that contains all columns and cards, tracking creation and update timestamps and managing cascading relationships with its contents."""

    __tablename__ = "boards"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=current_time, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=current_time,
        onupdate=current_time,
        nullable=False,
    )
    columns: Mapped[list[BoardColumn]] = relationship(
        back_populates="board",
        cascade="all, delete-orphan",
        order_by="BoardColumn.position",
    )
    cards: Mapped[list[Card]] = relationship(
        back_populates="board",
        cascade="all, delete-orphan",
    )


class BoardColumn(db.Model):
    """Represents a board column that holds ordered cards and can be marked as done."""

    __tablename__ = "columns"
    __table_args__ = (Index("ix_columns_board_position", "board_id", "position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    board_id: Mapped[int] = mapped_column(
        ForeignKey("boards.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    position: Mapped[int] = mapped_column(nullable=False, default=1024)
    is_done: Mapped[bool] = mapped_column(nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=current_time, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=current_time,
        onupdate=current_time,
        nullable=False,
    )
    board: Mapped[Board] = relationship(back_populates="columns")
    cards: Mapped[list[Card]] = relationship(
        back_populates="column",
        cascade="all, delete-orphan",
        order_by="(Card.position, Card.id)",
    )


class Card(db.Model):
    """Represents a task card with title, markdown description, priority, assignee, optional due date, position, archive state, and timestamps, belonging to a specific board and column."""

    __tablename__ = "cards"
    __table_args__ = (
        Index(
            "ix_cards_column_archived_position",
            "column_id",
            "archived_at",
            "position",
        ),
        Index(
            "ix_cards_board_archived_due",
            "board_id",
            "archived_at",
            "due_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    board_id: Mapped[int] = mapped_column(
        ForeignKey("boards.id", ondelete="CASCADE"),
        nullable=False,
    )
    column_id: Mapped[int] = mapped_column(
        ForeignKey("columns.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description_markdown: Mapped[str] = mapped_column(Text, nullable=False, default="")
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    assignee_text: Mapped[str | None] = mapped_column(String(120), nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    position: Mapped[int] = mapped_column(nullable=False, default=1024)
    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=current_time,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=current_time,
        onupdate=current_time,
        nullable=False,
    )
    board: Mapped[Board] = relationship(back_populates="cards")
    column: Mapped[BoardColumn] = relationship(back_populates="cards")

    @property
    def is_overdue(self) -> bool:
        """Returns True when an active card outside done columns is past its due date.

        Due dates are local wall-clock times, unlike the UTC timestamps.
        """

        if self.due_at is None or self.archived_at is not None or self.column.is_done:
            return False
        return datetime.now() > self.due_at

    @property
    def version(self) -> str:
        """Identifies the editable content, which moving the card does not change."""

        content = (
            self.title,
            self.description_markdown,
            self.priority,
            self.assignee_text,
            self.due_at,
        )
        return sha256(repr(content).encode()).hexdigest()


class Preference(db.Model):
    """Stores one interface preference, such as the theme, by name."""

    __tablename__ = "preferences"

    name: Mapped[str] = mapped_column(String(20), primary_key=True)
    value: Mapped[str] = mapped_column(String(20), nullable=False)
