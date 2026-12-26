from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.models import ConversationKnowledgePoint, TutorConversation


class ConversationKnowledgePointRepository:
    @staticmethod
    async def add(
        db: AsyncSession,
        conversation_id: int,
        knowledge_point_id: int,
    ):
        relation = ConversationKnowledgePoint(
            conversation_id=conversation_id,
            knowledge_point_id=knowledge_point_id,
        )
        db.add(relation)
        await db.flush()
        return relation

    @staticmethod
    async def get_conversations(db: AsyncSession, student_id: int, knowledge_point_id: int):
        result = await db.scalars(
            select(TutorConversation)
            .join(
                ConversationKnowledgePoint,
                TutorConversation.id == ConversationKnowledgePoint.conversation_id,
            )
            .where(
                ConversationKnowledgePoint.knowledge_point_id == knowledge_point_id,
                TutorConversation.student_id == student_id
            )
        )
        return result.all()

    @staticmethod
    async def exist(
        db: AsyncSession,
        conversation_id: int,
        knowledge_point_id: int
    ):
        return await db.scalar(
            select(ConversationKnowledgePoint)
            .where(
                ConversationKnowledgePoint.conversation_id == conversation_id,
                ConversationKnowledgePoint.knowledge_point_id == knowledge_point_id
            )
        )
