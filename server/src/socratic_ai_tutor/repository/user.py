from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from socratic_ai_tutor.models import User


class UserRepository:
    @staticmethod
    async def get_user_by_id(db: AsyncSession, user_id: int, for_update: bool = False):
        stmt = select(User).options(selectinload(User.conversations),
                                    selectinload(User.orders)).where(User.id == user_id)
        if for_update:
            stmt = stmt.with_for_update()
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_user_by_name(db: AsyncSession, username: str):
        result = await db.execute(select(User).where(User.username == username))
        return result.scalar_one_or_none()

    @staticmethod
    async def get_user_by_phone_number(db: AsyncSession, phone_number: str):
        result = await db.execute(select(User).where(User.phone_number == phone_number))
        return result.scalar_one_or_none()

    @staticmethod
    async def create_user(db: AsyncSession, phone_number: str, username: str | None = None, hashed_password: str | None = None):
        user = User(phone_number=phone_number,
                    username=username, password=hashed_password)
        db.add(user)
        await db.flush()
        await db.commit()
        return user
