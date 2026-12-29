from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.models.credit import CreditTransactionType
from socratic_ai_tutor.models.membership import Order
from socratic_ai_tutor.models.user import User
from socratic_ai_tutor.repository.credit_transaction import CreditTransactionRepository
from socratic_ai_tutor.services.membership import MEMBERSHIP_PLANS
from socratic_ai_tutor.utils.time import get_next_reset_time

CREDIT_PACKAGES = [
    {"price": 600, "credits": 6000},
    {"price": 1800, "credits": 18000},
    {"price": 3600, "credits": 40000},
    {"price": 6400, "credits": 80000},
]


async def get_credits(user: User, db: AsyncSession | None = None):
    now = datetime.now(UTC)
    plan_code = user.membership_plan
    plan = MEMBERSHIP_PLANS.get(plan_code)
    if plan and user.membership_expire_at is not None and now <= user.membership_expire_at:
        if user.daily_reset_at is None or now >= user.daily_reset_at:
            reward = plan['daily_credits']
            user.credits += reward
            user.daily_reset_at = get_next_reset_time(now)
            if db is not None:
                await CreditTransactionRepository.create(
                    db,
                    user_id=user.id,
                    amount=reward,
                    type=CreditTransactionType.MEMBERSHIP_REWARD,
                    description='会员每日赠送积分',
                )
    return user.credits


async def consume_credits(user: User, amount: int, coversation_id: int, db: AsyncSession):
    amount = int(amount)
    if amount <= 0:
        return

    user.credits -= amount
    await CreditTransactionRepository.create(
        db,
        user_id=user.id,
        amount=amount,
        type=CreditTransactionType.CONSUME,
        description='对话消耗积分',
        conversation_id=coversation_id
    )


async def activate(user: User, order: Order, db: AsyncSession):
    if not order.credits:
        return

    user.credits += order.credits
    await CreditTransactionRepository.create(
        db,
        user_id=user.id,
        amount=order.credits,
        type=CreditTransactionType.PURCHASE,
        description='购买积分',
    )
    order.status = 'completed'


async def get_transactions(
    user: User,
    db: AsyncSession,
    page: int = 1,
    page_size: int = 20,
):
    offset = (page - 1) * page_size
    transactions = await CreditTransactionRepository.get_by_user(
        db,
        user.id,
        limit=page_size,
        offset=offset,
    )
    total = await CreditTransactionRepository.count_by_user(db, user.id)
    return {
        'transactions': transactions,
        'total': total,
        'page': page,
        'page_size': page_size,
        'has_more': offset + len(transactions) < total,
    }
