from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import APIRouter, Depends, HTTPException

from socratic_ai_tutor.core.database import get_db
from socratic_ai_tutor.core.security import get_current_user
from socratic_ai_tutor.models import User
from socratic_ai_tutor.repository.knowledge_point import KnowledgePointRepository
from socratic_ai_tutor.repository.knowledge_relation import KnowledgeRelationRepository
from socratic_ai_tutor.repository.student import StudentRepository


router = APIRouter(prefix="/knowledge-points", tags=["KnowledgePoints"])


@router.get('/graph')
async def get_graph(student_id: int, subject: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    student = await StudentRepository.get_student(db, student_id, user.id)
    if student is None:
        raise HTTPException(status_code=404, detail='未找到该学生')
    points = await KnowledgePointRepository.get_knowledge_points_by_subject(db, subject, student_id)
    point_ids = [p.id for p in points]
    relations = await KnowledgeRelationRepository.get_knowledge_relations_by_point(db, point_ids)
    return {
        "points": [
            {
                'id': p.id,
                'name': p.name,
                'mastery': p.mastery,
                'mastery_description': p.mastery_description,
            }
            for p in points
        ],
        "relations": [{'point_a_id': r.point_a_id, 'point_b_id': r.point_b_id} for r in relations]
    }


@router.get('/{point_id}')
async def get_knowledge_point(point_id: int, student_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    student = await StudentRepository.get_student(db, student_id, user.id)
    if student is None:
        raise HTTPException(status_code=404, detail='未找到该学生')
    point = await KnowledgePointRepository.get_knowledge_point_by_id(db, point_id)
    if not point or point.student_id != student_id:
        raise HTTPException(status_code=404, detail='未找到该知识点')
    return {
        'id': point.id,
        'name': point.name,
        'subject': point.subject,
        'mastery': point.mastery,
        'mastery_description': point.mastery_description,
    }
