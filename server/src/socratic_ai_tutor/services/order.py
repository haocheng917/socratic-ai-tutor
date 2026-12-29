
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.models.user import User
from socratic_ai_tutor.repository.order import OrderRepository
from socratic_ai_tutor.services.credit import CREDIT_PACKAGES
from socratic_ai_tutor.services.membership import MEMBERSHIP_PLANS


async def create_membership_order(user: User, plan_code: str, db: AsyncSession):
    plan = MEMBERSHIP_PLANS.get(plan_code)

    if plan is None:
        raise HTTPException(status_code=404, detail='套餐不存在')

    order_id = await OrderRepository.create_membership_order(db, plan_code, plan, user.id)
    await db.commit()
    return order_id


async def create_credits_order(
    user: User,
    credits: int,
    db: AsyncSession,
):
    package = next(
        (p for p in CREDIT_PACKAGES if p["credits"] == credits),
        None,
    )

    if package is None:
        raise HTTPException(status_code=404, detail='积分套餐不存在')

    order_id = await OrderRepository.create_credits_order(db, credits, package, user.id)
    await db.commit()

    return order_id


def list_credit_packages():
    return CREDIT_PACKAGES


async def get_orders(user: User, db: AsyncSession):
    return await OrderRepository.get_orders_by_user(db, user.id)


async def get_order(id: int, db: AsyncSession, user: User):
    order = await OrderRepository.get_order_by_id(db, id, user.id)
    if order is None:
        raise HTTPException(status_code=404, detail='订单不存在')

    return order
