from socratic_ai_tutor.models import Mistake
from sqlalchemy.ext.asyncio import AsyncSession

class MistakeRepository:
    @staticmethod
    async def create_mistake(db: AsyncSession, student_id: int, description: str, point_id: int | None):
        mistake = Mistake(
            description=description,
            student_id=student_id,
            point_id=point_id
        )
        db.add(mistake)
        await db.flush()
        return mistake
    
