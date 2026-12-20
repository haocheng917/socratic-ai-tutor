from sqlalchemy.ext.asyncio import AsyncSession


from fastapi import HTTPException

from socratic_ai_tutor.models import User
from socratic_ai_tutor.repository.tutor import TutorRepository
from socratic_ai_tutor.utils.message import resolve_messages_urls


async def get_history(conversation_id: int, user: User, db: AsyncSession):
    conversation = await TutorRepository.get_conversation(db, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    elif conversation.user_id != user.id:
        raise HTTPException(status_code=403, detail="无权访问该对话")
    messages = [
        message for message in conversation.messages
        if message.role != "system"
    ]
    return resolve_messages_urls(messages)


async def get_conversations(user: User, db: AsyncSession):
    conversations = await TutorRepository.get_conversations_by_user(db, user.id)
    return [
        {'id': conversation.id, 'title': conversation.title}
        for conversation in conversations
    ]
