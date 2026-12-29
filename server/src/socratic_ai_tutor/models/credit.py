from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from socratic_ai_tutor.models.base import Base


class CreditTransactionType(StrEnum):
    REGISTER = "register"                 # 注册赠送
    PURCHASE = "purchase"                 # 购买积分
    CONSUME = "consume"                   # 消耗积分
    MEMBERSHIP_REWARD = "membership_reward"  # 月卡每日领取
    MEMBERSHIP_UPGRADE = "membership_upgrade"  # 升级月卡补偿


class CreditTransaction(Base):
    __tablename__ = "credit_transactions"
    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )

    amount: Mapped[int] = mapped_column(Integer, nullable=False)

    type: Mapped[CreditTransactionType] = mapped_column(
        Enum(CreditTransactionType), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))

    conversation_id: Mapped[int | None] = mapped_column(
        ForeignKey("tutor_conversations.id"),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
