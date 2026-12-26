from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.models import KnowledgePoint


class KnowledgePointRepository:
    @staticmethod
    async def add_knowledge_point(
        db: AsyncSession,
        student_id: int,
        name: str,
        subject: str,
        mastery: float | None = None
    ):
        knowledge_point = KnowledgePoint(
            name=name,
            subject=subject,
            student_id=student_id,
            mastery=mastery
        )
        db.add(knowledge_point)
        await db.flush()
        return knowledge_point

    @staticmethod
    async def get_knowledge_point_by_id(
        db: AsyncSession,
        id: int,
    ):
        return await db.get(KnowledgePoint, id)

    @staticmethod
    async def search_knowledge_points(
        db: AsyncSession,
        name: str,
        subject: str,
        student_id: int,
    ):
        score = func.similarity(
            KnowledgePoint.name,
            name
        )

        stmt = (
            select(KnowledgePoint, score.label("score"))
            .where(
                score >= 0.4,
                KnowledgePoint.subject == subject,
                KnowledgePoint.student_id == student_id
            )
            .order_by(score.desc())
            .limit(20)
        )

        result = (await db.execute(stmt)).all()

        if result and result[0].score == 1.0:
            return [result[0][0]]

        return [row[0] for row in result]

    @staticmethod
    async def get_knowledge_points_by_subject(
        db: AsyncSession,
        subject: str,
        student_id: int,
    ):
        return (await db.scalars(
            select(KnowledgePoint)
            .where(
                KnowledgePoint.student_id == student_id,
                KnowledgePoint.subject == subject
            )
        )).all()
