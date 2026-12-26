from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.models import KnowledgeRelation


class KnowledgeRelationRepository:
    @staticmethod
    async def add_knowledge_relation(
        db: AsyncSession,
        point_a_id: int,
        point_b_id: int,
    ):
        if point_a_id > point_b_id:
            point_a_id, point_b_id = point_b_id, point_a_id
        knowledge_relation = KnowledgeRelation(
            point_a_id=point_a_id,
            point_b_id=point_b_id
        )
        db.add(knowledge_relation)
        await db.flush()
        return knowledge_relation

    @staticmethod
    async def get_knowledge_relation(
        db: AsyncSession,
        point_a_id: int,
        point_b_id: int,
    ):
        if point_a_id > point_b_id:
            point_a_id, point_b_id = point_b_id, point_a_id
        result = await db.scalar(
            select(KnowledgeRelation)
            .where(
                KnowledgeRelation.point_a_id == point_a_id,
                KnowledgeRelation.point_b_id == point_b_id
            )
        )
        return result

    @staticmethod
    async def get_knowledge_relations_by_point(db: AsyncSession, point_ids: list[int]):
        result = await db.scalars(
            select(KnowledgeRelation)
            .where(
                KnowledgeRelation.point_a_id.in_(point_ids),
                KnowledgeRelation.point_b_id.in_(point_ids),
            )
        )
        return result.all()
