from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.models.credit import CreditTransaction, CreditTransactionType


class CreditTransactionRepository:
    @staticmethod
    async def create(db: AsyncSession, user_id: int, amount: int, type: CreditTransactionType, description: str, conversation_id: int | None = None):
        transaction = CreditTransaction(
            amount=amount,
            user_id=user_id,
            type=type,
            description=description,
            conversation_id=conversation_id,
        )
        db.add(transaction)
        await db.flush()
        return transaction.id

    @staticmethod
    async def get_by_user(
        db: AsyncSession,
        user_id: int,
        limit: int,
        offset: int,
    ):
        stmt = (
            select(CreditTransaction)
            .where(CreditTransaction.user_id == user_id)
            .order_by(CreditTransaction.created_at.desc(), CreditTransaction.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return (await db.scalars(stmt)).all()

    @staticmethod
    async def count_by_user(db: AsyncSession, user_id: int) -> int:
        stmt = (
            select(func.count())
            .select_from(CreditTransaction)
            .where(CreditTransaction.user_id == user_id)
        )
        return await db.scalar(stmt) or 0
