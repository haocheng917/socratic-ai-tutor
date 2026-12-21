from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.models import Grade, Student, User


class StudentRepository:
    @staticmethod
    async def get_student(db: AsyncSession, id: int, user_id: int):
        return await db.scalar(select(Student).where(Student.id == id, Student.user_id == user_id))

    @staticmethod
    async def create_student(db: AsyncSession, user: User, grade: Grade, region: str, name: str | None = None):
        if name is None:
            name = f'{grade.label}学生'
        student = Student(
            user_id=user.id,
            name=name,
            grade=grade,
            region=region
        )
        db.add(student)
        await db.flush()
        return student.id

    @staticmethod
    async def get_students_by_user(db: AsyncSession, user_id: int):
        return (await db.scalars(select(Student).where(Student.user_id == user_id))).all()
