from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class KnowledgePoint(Base):
    __tablename__ = 'knowledge_points'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    subject: Mapped[str] = mapped_column(String)
    student_id: Mapped[int] = mapped_column(
        ForeignKey('students.id')
    )
    mastery: Mapped[float | None] = mapped_column(Float, nullable=True)
    mastery_description: Mapped[str | None] = mapped_column(
        String, nullable=True)


class KnowledgeRelation(Base):
    __tablename__ = 'knowledge_relations'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    point_a_id: Mapped[int] = mapped_column(
        ForeignKey('knowledge_points.id'), nullable=False)
    point_b_id: Mapped[int] = mapped_column(
        ForeignKey('knowledge_points.id'), nullable=False)
    __table_args__ = (
        CheckConstraint("point_a_id < point_b_id"),
        UniqueConstraint("point_a_id", "point_b_id"),
    )


class Mistake(Base):
    __tablename__ = 'mistakes'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    description: Mapped[str] = mapped_column(String, nullable=False)
    point_id: Mapped[int | None] = mapped_column(
        ForeignKey('knowledge_points.id'))
    # 历史错误没有关联到对话消息，因此允许为空；新记录都会带上来源消息
    message_id: Mapped[int | None] = mapped_column(ForeignKey('messages.id'))
    student_id: Mapped[int] = mapped_column(ForeignKey('students.id'))
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )


class ConversationKnowledgePoint(Base):
    __tablename__ = "conversation_knowledge_points"

    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("tutor_conversations.id", ondelete="CASCADE"),
        primary_key=True,
    )

    knowledge_point_id: Mapped[int] = mapped_column(
        ForeignKey("knowledge_points.id", ondelete="CASCADE"),
        primary_key=True,
    )
