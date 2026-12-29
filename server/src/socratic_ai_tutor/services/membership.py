from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.models import CreditTransactionType, Order, User
from socratic_ai_tutor.repository.credit_transaction import CreditTransactionRepository
from socratic_ai_tutor.repository.order import OrderRepository

MEMBERSHIP_PLANS = {
    'plus': {
        'name': 'Plus',
        'price': 2400,
        'duration_days': 30,
        'daily_credits': 1000,
        'describe': [
            '每日领取 1000 积分',
            '积分价值相当于充值 8 折',
        ]
    },
    'pro': {
        'name': 'Pro',
        'price': 4800,
        'duration_days': 30,
        'daily_credits': 2400,
        'describe': [
            '每日领取 2400 积分',
            '积分价值相当于充值 6.7 折',
        ]
    },
}


def list_membership_plans() -> list[dict]:
    """将 MEMBERSHIP_PLANS 展开为带 code 的列表，供接口返回。"""
    return [{'code': code, **plan} for code, plan in MEMBERSHIP_PLANS.items()]


async def get_membership_orders(user: User, db: AsyncSession):
    return await OrderRepository.get_orders_by_user(db, user.id)


async def get_order(id: int, db: AsyncSession, user: User):
    order = await OrderRepository.get_order_by_id(db, id, user.id)
    if order is None:
        raise HTTPException(status_code=404, detail='订单不存在')

    return order


async def activate(user: User, order: Order, db: AsyncSession):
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

        if user.membership_plan == plan_code:
            user.membership_expire_at += timedelta(days=new_duration_days)
        else:
            # 升级时补发本周期内尚未领取的每日积分
            reset_base = user.daily_reset_at or now
            upgrade_bonus = max(
                0,
                (user.membership_expire_at.date() - reset_base.date()).days - 1,
            ) * old_plan['daily_credits']
            if upgrade_bonus > 0:
                user.credits += upgrade_bonus
                await CreditTransactionRepository.create(
                    db,
                    user_id=user.id,
                    amount=upgrade_bonus,
                    type=CreditTransactionType.MEMBERSHIP_UPGRADE,
                    description=f"升级会员补发未领取每日积分（{old_plan['name']} → {plan['name']}）",
                )
            user.membership_expire_at = now + timedelta(days=new_duration_days)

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
