from sqlalchemy.ext.asyncio import AsyncSession
from socratic_ai_tutor.repository.tutor import TutorRepository
from socratic_ai_tutor.repository.usage import UsageRepository

async def get_conversations(
        page: int ,
        page_size: int,
        db: AsyncSession):
    raw = await TutorRepository.get_conversations(db, page, page_size)
    return [
        {
            'id': conversation.id,
            'user': conversation.user.username,
            'title': conversation.title,
            'mode': conversation.tutor_mode,
            'llm_cost': sum([usage.cost for usage in await UsageRepository.get_usages(db, conversation.id) if usage.type == 'llm']),
            'tts_cost': sum([usage.cost for usage in await UsageRepository.get_usages(db, conversation.id) if usage.type == 'tts'])
        } for conversation in raw
    ]
