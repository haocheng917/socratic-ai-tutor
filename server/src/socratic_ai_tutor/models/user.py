from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Integer, String
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .conversation import TutorConversation
    from .knowledge_gap import KnowledgeGap
    from .membership import Order
    from .student import Student


class UserRole(StrEnum):
    USER = "user"
    ADMIN = "admin"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    phone_number: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False,
    )
    username: Mapped[str] = mapped_column(
        String, unique=True, nullable=True
    )
    password: Mapped[str] = mapped_column(String, nullable=True)

    membership_plan: Mapped[str] = mapped_column(
        String, nullable=False, default="free"
    )
    membership_expire_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    role: Mapped[UserRole] = mapped_column(
        SQLEnum(UserRole),
        default=UserRole.USER,
        nullable=False,
    )

    conversations: Mapped[list[TutorConversation]] = relationship(
        back_populates="user",
        order_by="TutorConversation.updated_at.desc()",
    )
    orders: Mapped[list[Order]] = relationship(
        back_populates="user"
    )
    knowledge_gaps: Mapped[list[KnowledgeGap]] = relationship(
        back_populates="user"
    )
    students: Mapped[list[Student]] = relationship(
        back_populates="user"
    )

    lifetime_conversations: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    daily_conversations: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    daily_reset_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
