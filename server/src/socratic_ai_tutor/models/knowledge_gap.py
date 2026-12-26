from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .user import User


class KnowledgeGap(Base):
    __tablename__ = 'knowledge_gaps'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        index=True
    )
    occurrences: Mapped[list[KnowledgeGapOccurrence]] = relationship(
        back_populates="knowledge_gap"
    )
    subject: Mapped[str] = mapped_column(String, nullable=False)

    description: Mapped[str] = mapped_column(String, nullable=False)

    user: Mapped[User] = relationship(
        back_populates="knowledge_gaps"
    )


class KnowledgeGapOccurrence(Base):
    __tablename__ = 'knowledge_gap_occurrences'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    knowledge_gap_id: Mapped[int] = mapped_column(
        ForeignKey("knowledge_gaps.id")
    )
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("tutor_conversations.id")
    )
    message_id: Mapped[int] = mapped_column(
        ForeignKey("messages.id")
    )

    knowledge_gap: Mapped[KnowledgeGap] = relationship(
        back_populates="occurrences"
    )
