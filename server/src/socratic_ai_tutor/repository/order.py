from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.models import Order


class OrderRepository:
    @staticmethod
    async def create_membership_order(db: AsyncSession, plan_code: str, plan: dict, user_id: int):
        order = Order(
            user_id=user_id,
            plan_code=plan_code,
            amount=plan['price'],
            status="pending",
        )
        db.add(order)
        await db.flush()
        return order.id

    @staticmethod
    async def create_credits_order(db: AsyncSession, credits: int, package: dict, user_id: int):
        order = Order(
            user_id=user_id,
            credits=credits,
            amount=package['price'],
            status="pending",
        )
        db.add(order)
        await db.flush()
        return order.id

    @staticmethod
    async def get_orders_by_user(db: AsyncSession, user_id: int):
        return (await db.scalars(
            select(Order)
            .where(Order.user_id == user_id)
            .order_by(Order.created_at.desc())
        )).all()

    @staticmethod
    async def get_order_by_id(db: AsyncSession, id: int, user_id: int | None = None, for_update: bool = False):
        stmt = select(Order).where(Order.id == id)

        if user_id is not None:
            stmt = stmt.where(Order.user_id == user_id)

        if for_update:
            stmt = stmt.with_for_update()

        return await db.scalar(stmt)
