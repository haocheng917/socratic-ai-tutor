from decimal import Decimal
from enum import Enum
from datetime import datetime, timezone
from typing import List, Union

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, func
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import JSONB
from openai.types.chat import ChatCompletionContentPartParam


class Base(DeclarativeBase):
    pass


class TutorMode(str, Enum):
    SOCRATIC = "socratic"
    DIRECT = "direct"


class TutorConversation(Base):
    __tablename__ = "tutor_conversations"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str | None] = mapped_column(String, nullable=True)
    subject: Mapped[str | None] = mapped_column(String, nullable=True)
    messages: Mapped[list["Message"]] = relationship(
        back_populates='conversation'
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
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="conversations")


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("tutor_conversations.id"), nullable=False)

    role: Mapped[str] = mapped_column(String, nullable=False)
    content: Mapped[Union[str, List[ChatCompletionContentPartParam]]
                    ] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    conversation: Mapped['TutorConversation'] = relationship(
        back_populates='messages')


class UserRole(str, Enum):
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

    conversations: Mapped[list["TutorConversation"]] = relationship(
        back_populates="user"
    )
    orders: Mapped[list["Order"]] = relationship(
        back_populates="user"
    )
    knowledge_gaps: Mapped[list["KnowledgeGap"]] = relationship(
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

    # tutor_mode: Mapped[TutorMode] = mapped_column(
    #     SQLEnum(TutorMode),
    #     default=TutorMode.SOCRATIC,
    #     nullable=False
    # )


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False
    )

    plan_code: Mapped[str] = mapped_column(String, nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)

    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)

    status: Mapped[str] = mapped_column(
        String, default="pending", nullable=False
    )

    payment_provider: Mapped[str | None] = mapped_column(
        String, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )

    user: Mapped["User"] = relationship(back_populates="orders")


class Usage(Base):
    __tablename__ = "usages"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        index=True
    )
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("tutor_conversations.id"),
        nullable=True
    )
    message_id: Mapped[int] = mapped_column(
        ForeignKey("messages.id"),
        nullable=True
    )

    type: Mapped[str] = mapped_column(String)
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
        server_default=func.now()
    )


class KnowledgeGap(Base):
    __tablename__ = 'knowledge_gaps'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        index=True
    )
    occurrences: Mapped[list["KnowledgeGapOccurrence"]] = relationship(
        back_populates="knowledge_gap"
    )
    subject: Mapped[str] = mapped_column(String)

    description: Mapped[str] = mapped_column(String, nullable=False)

    user: Mapped["User"] = relationship(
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

    knowledge_gap: Mapped["KnowledgeGap"] = relationship(
        back_populates="occurrences"
    )
