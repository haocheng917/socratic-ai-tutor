from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.models import User
from socratic_ai_tutor.repository.knowledge_gap import KnowledgeGapRepository
from socratic_ai_tutor.repository.tutor import TutorRepository


async def get_knowledge_gaps(user: User, db: AsyncSession):
    gaps = await KnowledgeGapRepository.get_knowledge_gaps(db, user.id)

    conversation_ids = {
        occurrence.conversation_id
        for gap in gaps
        for occurrence in gap.occurrences
    }
    conversation_titles = await TutorRepository.get_conversation_titles(
        db, conversation_ids
    )

    result = {}
    for gap in gaps:
        result.setdefault(gap.subject, []).append({
            "id": gap.id,
            "subject": gap.subject,
            "description": gap.description,
            "occurrences": [
                {
                    'conversation_id': occurrence.conversation_id,
                    'message_id': occurrence.message_id,
                    'conversation_title': conversation_titles.get(
                        occurrence.conversation_id
                    ),
                }
                for occurrence in gap.occurrences   
            ],
        })
    return result
