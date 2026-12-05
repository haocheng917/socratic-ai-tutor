from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.core.security import get_current_user
from socratic_ai_tutor.models import User
from ..core.database import get_db
from ..services import knowledge_gap

router = APIRouter(prefix="/knowledge-gaps", tags=["KnowledgeGaps"])


@router.get('/')
async def get_conversations(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    return {'knowledge_gaps': await knowledge_gap.get_knowledge_gaps(user, db)}
