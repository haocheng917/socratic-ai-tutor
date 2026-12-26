from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from socratic_ai_tutor.models import Message, TutorConversation, TutorMode


class TutorRepository:
    @staticmethod
    async def create_conversation(db: AsyncSession, user_id: int, student_id: int, tutor_mode: TutorMode):
        tutor_conversation = TutorConversation(
            student_id=student_id,
            user_id=user_id,
            tutor_mode=tutor_mode,
            messages=[]
        )
        db.add(tutor_conversation)
        await db.flush()
        return tutor_conversation

    @staticmethod
    async def get_conversation(db: AsyncSession, id: int):
        return await db.scalar(select(TutorConversation).options(selectinload(TutorConversation.messages)).where(TutorConversation.id == id))

    @staticmethod
    async def get_conversations(db: AsyncSession, page: int, page_size: int):
        return (await db.scalars(
            select(TutorConversation)
            .options(selectinload(TutorConversation.user))
            .order_by(TutorConversation.updated_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )).all()

    @staticmethod
    async def get_conversations_by_student(db: AsyncSession, student_id: int):
        return (await db.scalars(
            select(TutorConversation)
            .where(TutorConversation.student_id == student_id)
            .order_by(TutorConversation.updated_at.desc())
        )).all()

    @staticmethod
    async def get_conversation_titles(
        db: AsyncSession, conversation_ids: set[int]
    ) -> dict[int, str | None]:
        if not conversation_ids:
            return {}
        rows = await db.execute(
            select(TutorConversation.id, TutorConversation.title)
            .where(TutorConversation.id.in_(conversation_ids))
        )
        return {row.id: row.title for row in rows}

    @staticmethod
    async def get_message(db: AsyncSession, id: int):
        return await db.get(Message, id)
