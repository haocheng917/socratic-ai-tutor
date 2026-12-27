from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from openai.types.chat import ChatCompletionContentPartParam
from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .user import User


class TutorMode(StrEnum):
    SOCRATIC = "socratic"      # 启发式讲题
    DIRECT = "direct"          # 直接讲题
    LEARNING = "learning"      # 学习知识点
    TRAINING = "training"      # 专项训练
    CORRECTION = "correction"  # 题目批改
    ANALYSIS = "analysis"      # 作业/试卷分析
    CUSTOM = "custom"          # 自定义


class TutorConversation(Base):
    __tablename__ = "tutor_conversations"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str | None] = mapped_column(String, nullable=True)
    subject: Mapped[str | None] = mapped_column(String, nullable=True)
    messages: Mapped[list[Message]] = relationship(
        back_populates='conversation',
        order_by="Message.id",
    )
    tutor_mode: Mapped[TutorMode] = mapped_column(
        SQLEnum(TutorMode),
        default=TutorMode.SOCRATIC,
        nullable=False
    )
    context_tokens: Mapped[int] = mapped_column(
        default=0,
        nullable=False
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id"), nullable=False)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False
    )

    user: Mapped[User] = relationship(back_populates="conversations")


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("tutor_conversations.id"), nullable=False)

    role: Mapped[str] = mapped_column(String, nullable=False)
    content: Mapped[str | list[ChatCompletionContentPartParam]] = mapped_column(
        JSONB, nullable=False
    )
    reasoning_content: Mapped[str | None] = mapped_column(
        JSONB, nullable=True
    )
    tool_calls: Mapped[list[dict] | None] = mapped_column(JSONB, nullable=True)
    tool_call_id: Mapped[str | None] = mapped_column(String, nullable=True)
    event: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False
    )

    conversation: Mapped[TutorConversation] = relationship(
        back_populates='messages')
