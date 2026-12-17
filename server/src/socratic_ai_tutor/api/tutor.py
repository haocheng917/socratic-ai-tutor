import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.core.database import get_db
from socratic_ai_tutor.core.security import get_current_user
from socratic_ai_tutor.models import User
from socratic_ai_tutor.repository.tutor import TutorRepository
from socratic_ai_tutor.schema.tutor import ChatRequest, StartRequest
from socratic_ai_tutor.services import tutor
from socratic_ai_tutor.services.membership import get_conversation_token_limit

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tutor", tags=["Tutor"])


@router.post('/start')
async def start(req: StartRequest, db: AsyncSession = Depends(get_db),
                user: User = Depends(tutor.check_conversation_quota)):
    return await tutor.start(user, req.tutor_mode, db)


@router.post('/chat')
async def chat(req: ChatRequest, db: AsyncSession = Depends(get_db),
               user: User = Depends(get_current_user)):
    conversation = await TutorRepository.get_conversation(db, req.conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    elif conversation.user_id != user.id:
        raise HTTPException(status_code=403, detail="无权访问该对话")
    elif conversation.context_tokens >= get_conversation_token_limit(user):
        raise HTTPException(status_code=429, detail="对话长度超过限制，升级会员以获得更大限制")

    async def event_generator():
        try:
            async for event in tutor.chat(
                conversation, user, req.content, db
            ):
                data = json.dumps(event, ensure_ascii=False)
                yield f"data: {data}\n\n"
        except Exception:
            logger.exception("对话流处理失败，conversation_id=%s", conversation.id)
            await db.rollback()
            data = json.dumps(
                {"type": "error", "message": "服务暂时不可用，请稍后重试"},
                ensure_ascii=False,
            )
            yield f"data: {data}\n\n"
            return

        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/history/{conversation_id}")
async def get_history(
    conversation_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    messages = await tutor.get_history(conversation_id, user, db)

    return {"conversation_id": conversation_id, "messages": messages}


@router.get('/conversations')
async def get_conversations(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return {'conversations': await tutor.get_conversations(user, db)}
