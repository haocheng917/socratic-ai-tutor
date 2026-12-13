import secrets

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from socratic_ai_tutor.models import User

import secrets

async def generate_unique_username(db: AsyncSession):
    for _ in range(10):
        username = f"user_{secrets.randbelow(1_000_000):06d}"

        result = await db.execute(
            select(User.id).where(User.username == username)
        )

        if result.scalar_one_or_none() is None:
            return username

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
        if username is None:
            username = await generate_unique_username(db)
        user = User(phone_number=phone_number,
                    username=username, password=hashed_password)
        db.add(user)
        await db.flush()
        await db.commit()
        return user
