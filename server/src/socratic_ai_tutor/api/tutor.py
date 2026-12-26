import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.core.database import get_db
from socratic_ai_tutor.core.security import get_current_user
from socratic_ai_tutor.models import User
from socratic_ai_tutor.repository.student import StudentRepository
from socratic_ai_tutor.repository.tutor import TutorRepository
from socratic_ai_tutor.schema.tutor import ChatRequest, StartRequest
from socratic_ai_tutor.services import tutor
from socratic_ai_tutor.services.membership import get_conversation_token_limit

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tutor", tags=["Tutor"])


@router.post('/start')
async def start(req: StartRequest, db: AsyncSession = Depends(get_db),
                user: User = Depends(tutor.check_conversation_quota)):
    student = await StudentRepository.get_student(db, req.student_id, user.id)
    if student is None or student.user_id != user.id:
        raise HTTPException(status_code=404, detail="学生不存在")
    return await tutor.start(user, student, req.tutor_mode, db)


@router.post('/chat')
async def chat(req: ChatRequest, db: AsyncSession = Depends(get_db),
               user: User = Depends(get_current_user)):
    conversation = await TutorRepository.get_conversation(db, req.conversation_id)
    student = await StudentRepository.get_student(db, req.student_id, user.id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    elif student is None or student.user_id != user.id:
        raise HTTPException(status_code=404, detail="学生不存在")
    elif conversation.user_id != user.id:
        raise HTTPException(status_code=403, detail="无权访问该对话")
    elif conversation.context_tokens >= get_conversation_token_limit(user):
        raise HTTPException(status_code=429, detail="对话长度超过限制，升级会员以获得更大限制")

    conversation_id = conversation.id
    logger.info("chat 请求进入: conversation_id=%s user_id=%s", conversation_id, user.id)

    async def event_generator():
        logger.info("chat[%s]: SSE 流开始", conversation_id)
        try:
            async for event in tutor.chat(
                conversation, user, student, req.content, db, enable_tts=req.enable_tts
            ):
                data = json.dumps(event, ensure_ascii=False)
                yield f"data: {data}\n\n"
        except Exception:
            await db.rollback()
            logger.exception("对话流处理失败，conversation_id=%s", conversation_id)
            data = json.dumps(
                {"type": "error", "message": "服务暂时不可用，请稍后重试"},
                ensure_ascii=False,
            )
            yield f"data: {data}\n\n"
            return

        logger.info("chat[%s]: SSE 流正常结束，发送 [DONE]", conversation_id)
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
