from sqlalchemy.ext.asyncio import AsyncSession


from fastapi import HTTPException

from socratic_ai_tutor.models import User
from socratic_ai_tutor.repository.conversation_knowledge_point_repository import ConversationKnowledgePointRepository
from socratic_ai_tutor.repository.student import StudentRepository
from socratic_ai_tutor.repository.tutor import TutorRepository
from socratic_ai_tutor.utils.message import resolve_messages_urls


async def get_history(conversation_id: int, user: User, db: AsyncSession):
    conversation = await TutorRepository.get_conversation(db, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    if conversation.user_id != user.id:
        raise HTTPException(status_code=403, detail="无权访问该对话")

    filtered = []
    for message in conversation.messages:
        if message.role not in ("user", "assistant", "tool"):
            continue

        if (
            message.role == "assistant"
            and not message.content
        ):
            continue

        filtered.append(message)

    messages = resolve_messages_urls(filtered, False)

    return messages


async def get_conversations(student_id: int, user_id: int, db: AsyncSession, knowledge_point_id: int):
    student = await StudentRepository.get_student(db, student_id, user_id)
    if student is None:
        raise HTTPException(status_code=404, detail='未找到该学生')
    if knowledge_point_id:
        conversations = await ConversationKnowledgePointRepository.get_conversations(db, student.id, knowledge_point_id)
    else:
        conversations = await TutorRepository.get_conversations_by_student(db, student.id)
    return [
        {'id': conversation.id, 'title': conversation.title}
        for conversation in conversations
    ]
