from enum import IntEnum, auto
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum

from openai.types.chat import ChatCompletionContentPartParam
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, Float, UniqueConstraint, func
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass

class Grade(IntEnum):
    GRADE_1 = auto()
    GRADE_2 = auto()
    GRADE_3 = auto()
    GRADE_4 = auto()
    GRADE_5 = auto()
    GRADE_6 = auto()
    GRADE_7 = auto()
    GRADE_8 = auto()
    GRADE_9 = auto()
    SENIOR_1 = auto()
    SENIOR_2 = auto()
    SENIOR_3 = auto()

    @property
    def label(self) -> str:
        if self <= 9:
            return f"{self.value}年级"
        return f"高{['一', '二', '三'][self.value - 10]}"

class TutorMode(StrEnum):
    SOCRATIC = "socratic"      # 启发式讲题
    DIRECT = "direct"          # 直接讲题
    LEARNING = "learning"      # 学习知识点
    TRAINING = "training"      # 专项训练
    CORRECTION = "correction"  # 题目批改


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
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False
    )

    conversation: Mapped[TutorConversation] = relationship(
        back_populates='messages')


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
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    user: Mapped[User] = relationship(back_populates="orders")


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
        server_default=func.now(),
        nullable=False,
    )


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


class Student(Base):
    __tablename__ = 'students'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str | None] = mapped_column(String, nullable=True)
    grade: Mapped[Grade] = mapped_column(SQLEnum(Grade))
    region: Mapped[str] = mapped_column(String)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))

    user: Mapped[User] = relationship(back_populates="students")


class KnowledgePoint(Base):
    __tablename__ = 'knowledge_points'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    subject: Mapped[str] = mapped_column(String)
    student_id: Mapped[int] = mapped_column(
        ForeignKey('students.id')
    )
    mastery: Mapped[float] = mapped_column(Float, nullable=True)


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
    student_id: Mapped[int] = mapped_column(ForeignKey('students.id'))
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
