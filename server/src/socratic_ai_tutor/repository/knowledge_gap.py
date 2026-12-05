from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from socratic_ai_tutor.models import KnowledgeGap, KnowledgeGapOccurrence

class KnowledgeGapRepository:
    @staticmethod
    async def add_knowledge_gap(db: AsyncSession, user_id: int, conversation_id: int, message_id: int, subject: str | None, description: str):
        knowledge_gap = KnowledgeGap(
            user_id=user_id,
            subject=subject,
            description=description,
        )
        db.add(knowledge_gap)
        await db.flush()
        await db.commit()
        await KnowledgeGapRepository.add_knowledge_gap_occurrence(
            db, 
            knowledge_gap_id=knowledge_gap.id, 
            conversation_id=conversation_id, 
            message_id=message_id
        )

    @staticmethod 
    async def add_knowledge_gap_occurrence(db: AsyncSession, conversation_id: int, message_id: int, knowledge_gap_id: int):
        occurrence = KnowledgeGapOccurrence(
            knowledge_gap_id=knowledge_gap_id,
            conversation_id=conversation_id,
            message_id=message_id,
        )
        db.add(occurrence)
        await db.commit()

    @staticmethod 
    async def get_knowledges_gaps(db: AsyncSession, user_id: int):
        result = await db.scalars(select(KnowledgeGap).options(selectinload(KnowledgeGap.occurrences)).where(KnowledgeGap.user_id == user_id))
        return result
