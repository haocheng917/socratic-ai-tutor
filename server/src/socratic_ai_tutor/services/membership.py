from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.models import Order, User
from socratic_ai_tutor.repository.order import OrderRepository
from socratic_ai_tutor.utils.time import get_next_reset_time

MEMBERSHIP_PLANS = {
    'free': {
        'name': 'Free',
        'price': 0,
        'duration_days': None,
        "conversation_limit": 3,
        "conversation_limit_type": "lifetime",
        "conversation_token_limit": 80,
        'describe': [
            '仅 3 次对话',
            '单对话长度有限'
        ]
    },
    'plus': {
        'name': 'Plus',
        'price': 2400,
        'duration_days': 30,
        "conversation_limit": 10,
        "conversation_limit_type": "daily",
        "conversation_token_limit": 10000,
        'describe': [
            '每日 10 次对话',
            '解锁记录知识薄弱点功能',
            '单对话长度 10000 Token'
        ]
    },
    'pro': {
        'name': 'Pro',
        'price': 4800,
        'duration_days': 30,
        "conversation_limit": 20,
        "conversation_limit_type": "daily",
        "conversation_token_limit": 1000000,
        'describe': [
            '每日 20 次对话',
            '解锁记录知识薄弱点功能',
            '单对话长度 1000000 Token',
            '升级时，当前会员剩余时间将按照原套餐与新套餐的价格比例折算，并计入新会员有效期。'
        ]
    },
}


def list_membership_plans() -> list[dict]:
    """将 MEMBERSHIP_PLANS 展开为带 code 的列表，供接口返回。"""
    return [{'code': code, **plan} for code, plan in MEMBERSHIP_PLANS.items()]


async def create_membership_order(user: User, plan_code: str, db: AsyncSession):
    plan = MEMBERSHIP_PLANS.get(plan_code)

    if plan is None:
        raise HTTPException(status_code=404, detail='套餐不存在')

    order_id = await OrderRepository.create_order(db, plan_code, plan, user.id)
    await db.commit()
    return order_id


async def get_membership_orders(user: User, db: AsyncSession):
    return await OrderRepository.get_orders_by_user(db, user.id)


async def get_order(id: int, db: AsyncSession, user: User):
    order = await OrderRepository.get_order_by_id(db, id, user.id)
    if order is None:
        raise HTTPException(status_code=404, detail='订单不存在')

    return order


def convert_membership_time(
    remaining: timedelta,
    old_price: int,
    old_duration: int,
    new_price: int,
    new_duration: int
) -> timedelta:

    old_daily_price = Decimal(old_price) / old_duration
    new_daily_price = Decimal(new_price) / new_duration

    ratio = old_daily_price / new_daily_price

    return remaining * float(ratio)


async def activate_membership(user: User, order: Order):
    now = datetime.now(UTC)
    plan_code = order.plan_code
    plan = MEMBERSHIP_PLANS.get(plan_code)

    if plan is None or plan_code == 'free':
        raise HTTPException(status_code=404, detail='套餐不存在')

    new_duration_days = plan['duration_days']
    if not new_duration_days:
        raise HTTPException(status_code=400, detail='套餐有效期配置异常')

    if user.membership_expire_at is None or user.membership_expire_at < now:
        user.membership_expire_at = now + timedelta(days=new_duration_days)
    else:

        if user.membership_plan == 'pro' and plan_code == 'plus':
            raise HTTPException(400, '不允许降级会员')

        old_plan = MEMBERSHIP_PLANS.get(user.membership_plan)

        if old_plan is None or not old_plan['duration_days']:
            raise HTTPException(500, '当前会员套餐配置异常')

        remaining = user.membership_expire_at - now
        user.membership_expire_at = (
            now
            + timedelta(days=new_duration_days)
            + convert_membership_time(
                remaining,
                old_plan['price'],
                old_plan['duration_days'],
                plan['price'],
                new_duration_days
            )
        )

    user.membership_plan = plan_code
    order.status = 'completed'


def get_effective_membership(user: User) -> str:
    now = datetime.now(UTC)

    if (
        user.membership_plan == "free"
        or user.membership_expire_at is None
        or user.membership_expire_at <= now
    ):
        return "free"

    return user.membership_plan


def get_conversation_limit(user: User):
    plan_code = get_effective_membership(user)
    plan = MEMBERSHIP_PLANS[plan_code]

    return plan["conversation_limit"], plan["conversation_limit_type"]


def get_conversation_token_limit(user: User) -> int:
    plan_code = get_effective_membership(user)
    return int(MEMBERSHIP_PLANS[plan_code]["conversation_token_limit"])


def get_conversation_quota(user: User) -> dict:
    """返回当前套餐的对话额度使用情况，供用户信息接口展示。"""
    plan_code = get_effective_membership(user)
    plan = MEMBERSHIP_PLANS[plan_code]
    limit = int(plan["conversation_limit"])
    limit_type = plan["conversation_limit_type"]
    now = datetime.now(UTC)

    if limit_type == "daily":
        # 与 check_conversation_quota 保持一致：跨过重置时间后已用次数视为 0
        if user.daily_reset_at is None or now >= user.daily_reset_at:
            used = 0
            reset_at = get_next_reset_time(now)
        else:
            used = user.daily_conversations
            reset_at = user.daily_reset_at
    else:
        used = user.lifetime_conversations
        reset_at = None

    return {
        "used": used,
        "limit": limit,
        "remaining": max(limit - used, 0),
        "limit_type": limit_type,
        "reset_at": reset_at,
    }
