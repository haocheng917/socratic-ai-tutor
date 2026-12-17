from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.repository.tutor import TutorRepository
from socratic_ai_tutor.repository.usage import UsageRepository


async def get_conversations(
        page: int,
        page_size: int,
        db: AsyncSession):
    conversations = await TutorRepository.get_conversations(db, page, page_size)

    # 一次聚合出本页所有会话的花费，而不是每个会话查一遍 usage
    costs = await UsageRepository.get_costs_by_conversation_ids(
        db, [conversation.id for conversation in conversations]
    )

    result = []
    for conversation in conversations:
        llm_cost, tts_cost = costs.get(conversation.id, (0, 0))
        result.append({
            'id': conversation.id,
            'user': conversation.user.username,
            'title': conversation.title,
            'mode': conversation.tutor_mode,
            'llm_cost': llm_cost,
            'tts_cost': tts_cost,
        })
    return result
