from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.core.database import get_db
from socratic_ai_tutor.core.security import get_current_admin, get_current_user
from socratic_ai_tutor.models.user import User
from socratic_ai_tutor.repository.order import OrderRepository
from socratic_ai_tutor.repository.user import UserRepository
from socratic_ai_tutor.schema.membership import (
    CreateCreditsOrderRequest,
    CreateMembershipOrderRequest,
)
from socratic_ai_tutor.services import credit, membership, order


router = APIRouter(prefix="/orders", tags=["Order"])


@router.post('/membership')
async def create_membership_order(
    req: CreateMembershipOrderRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return {'id': await order.create_membership_order(user, req.plan, db)}


@router.post('/credits')
async def create_credits_order(
    req: CreateCreditsOrderRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return {'id': await order.create_credits_order(user, req.credits, db)}


@router.get('/credit-packages')
def get_credit_packages():
    return order.list_credit_packages()


@router.get('/')
async def get_orders(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return {'orders': await order.get_orders(user, db)}


@router.get('/{id}')
async def get_order(
    id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return await order.get_order(id, db, user)


@router.post('/activate')
async def activate_membership(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(get_current_admin),
):
    order = await OrderRepository.get_order_by_id(
        db, order_id, for_update=True
    )

    if order is None:
        raise HTTPException(404, '订单不存在')

    if order.status != 'paid':
        raise HTTPException(400, '订单状态不正确')

    user = await UserRepository.get_user_by_id(
        db, order.user_id, for_update=True
    )

    if user is None:
        raise HTTPException(404, '用户不存在')

    if order.credits is not None:
        await credit.activate(user, order, db)
    else:
        await membership.activate(user, order, db)

    await db.commit()
