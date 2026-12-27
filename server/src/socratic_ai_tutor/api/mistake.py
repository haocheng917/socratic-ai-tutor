from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import APIRouter, Depends, HTTPException

from socratic_ai_tutor.core.database import get_db
from socratic_ai_tutor.core.security import get_current_user
from socratic_ai_tutor.models import User
from socratic_ai_tutor.repository.knowledge_point import KnowledgePointRepository
from socratic_ai_tutor.repository.knowledge_relation import KnowledgeRelationRepository
from socratic_ai_tutor.repository.mistake import MistakeRepository
from socratic_ai_tutor.repository.student import StudentRepository


router = APIRouter(prefix="/mistakes", tags=["Mistakes"])


@router.get('/')
async def get_mistakes(student_id: int, point_id: int | None = None, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    student = await StudentRepository.get_student(db, student_id, user.id)
    if student is None:
        raise HTTPException(status_code=404, detail='未找到该学生')
    mistakes = await MistakeRepository.get_mistakes(db, student_id, point_id)
    return [{
        'id': m.id,
        'description': m.description,
        'message_id': m.message_id,
    } for m in mistakes]
