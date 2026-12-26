from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Usage(Base):
    __tablename__ = "usages"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        index=True
    )
    conversation_id: Mapped[int | None] = mapped_column(
        ForeignKey("tutor_conversations.id"),
        nullable=True
    )
    message_id: Mapped[int | None] = mapped_column(
        ForeignKey("messages.id"),
        nullable=True
    )

    type: Mapped[str | None] = mapped_column(String, nullable=True)
    model: Mapped[str] = mapped_column(String)

    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    prompt_cache_hit_tokens: Mapped[int | None] = mapped_column(
        Integer, nullable=True)
    prompt_cache_miss_tokens: Mapped[int | None] = mapped_column(
        Integer, nullable=True)

    completion_tokens: Mapped[int | None] = mapped_column(
        Integer, nullable=True)
    reasoning_tokens: Mapped[int | None] = mapped_column(
        Integer, nullable=True)

    total_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)

    characters: Mapped[int | None] = mapped_column(Integer, nullable=True)

    cost: Mapped[Decimal] = mapped_column(
        Numeric(16, 8),
        nullable=False,
        default=Decimal("0")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
