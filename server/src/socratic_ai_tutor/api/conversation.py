

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.core.database import get_db
from socratic_ai_tutor.core.security import get_current_user
from socratic_ai_tutor.models import User
from socratic_ai_tutor.services import conversation


router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.get("/{conversation_id}")
async def get_history(
    conversation_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    messages = await conversation.get_history(conversation_id, user, db)

    return {"conversation_id": conversation_id, "messages": messages}


@router.get('/')
async def get_conversations(
    student_id: int,
    knowledge_point: int | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return {'conversations': await conversation.get_conversations(student_id, user.id, db, knowledge_point)}
