

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.core.database import get_db
from socratic_ai_tutor.core.security import get_current_user
from socratic_ai_tutor.models import User
from socratic_ai_tutor.repository.student import StudentRepository
from socratic_ai_tutor.schema.student import CreateStudentRequest
from socratic_ai_tutor.services import conversation


router = APIRouter(prefix="/students", tags=["Students"])


@router.post("/")
async def create_student(
    req: CreateStudentRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    student_id = await StudentRepository.create_student(db, user, req.grade, req.region, req.name)
    # 请求结束后 get_db 会关闭 session，不显式提交会导致新建的学生被回滚，
    # 前端随后刷新学生列表时仍为空，于是反复弹出登记弹窗。
    await db.commit()
    return student_id


@router.get('/')
async def get_students(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return {
        'students': [
            {
                'id': stu.id, 
                'name': stu.name, 
                'grade': stu.grade, 
                'region': stu.region
            } for stu in await StudentRepository.get_students_by_user(db, user.id)
        ]
    }
