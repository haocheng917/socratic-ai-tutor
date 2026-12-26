from sqlalchemy import select

from socratic_ai_tutor.models import Mistake
from sqlalchemy.ext.asyncio import AsyncSession


class MistakeRepository:
    @staticmethod
    async def create_mistake(db: AsyncSession, student_id: int, description: str, message_id: int, point_id: int | None):
        mistake = Mistake(
            description=description,
            student_id=student_id,
            point_id=point_id
        )
        db.add(mistake)
        await db.flush()
        return mistake

    @staticmethod
    async def get_mistakes(db: AsyncSession, student_id: int, point_id: int):
        return (await db.scalars(select(Mistake).where(Mistake.student_id == student_id, Mistake.point_id == point_id))).all()
