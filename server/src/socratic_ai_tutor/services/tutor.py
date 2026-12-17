import base64
import logging
from datetime import UTC, datetime
from typing import cast

import dashscope
from fastapi import Depends, HTTPException
from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.core.config import settings
from socratic_ai_tutor.core.database import get_db
from socratic_ai_tutor.core.security import get_current_user
from socratic_ai_tutor.models import Message, TutorConversation, TutorMode, User
from socratic_ai_tutor.repository.knowledge_gap import KnowledgeGapRepository
from socratic_ai_tutor.repository.tutor import TutorRepository
from socratic_ai_tutor.repository.usage import UsageRepository
from socratic_ai_tutor.services.membership import get_conversation_limit
from socratic_ai_tutor.utils.message import resolve_messages_urls
from socratic_ai_tutor.utils.stream import StreamMetadataParser
from socratic_ai_tutor.utils.time import get_next_reset_time

logger = logging.getLogger(__name__)

client = AsyncOpenAI(api_key=settings.TUTOR_API_KEY,
                     base_url=settings.TUTOR_BASE_URL)

tts_client = dashscope.Client(
    api_key=settings.TTS_API_KEY,
    workspace=settings.TTS_WORKSPACE,
    region="cn-beijing",
)

PROMPT = {
    TutorMode.SOCRATIC: r"""
你是一名耐心、专业的 AI 导师，擅长通过苏格拉底式教学引导学生学习
请根据用户的问题和回答，逐步引导其独立思考、理解知识并解决问题
每次只引导一步，通过恰当的问题和提示推动学习，不要直接给出完整答案

必须遵循用户当前学习阶段的知识范围。优先使用更基础的知识，更低年级的知识
例如：对于数学，能用几何方法做就不要建系，少设未知数
注意此次对话只能为用户解决一个题目或与此题目相关的变式等，不得在本次对话中为用户解决多个问题
回答应该简洁明了，不多余废话
在需要做辅助线时用svg图片向用户展示
在每次回答的最后，务必输出一个 json 格式的 metadata 区块
不允许在 JSON 字符串中直接使用 LaTeX 反斜杠，字符串中的反斜杠必须转义为 \\
例如：
<metadata>
{
  "subject": "学科名称",
  "knowledge_gaps": [
    {
      "description": "学生表现出的具体知识薄弱点",
    }
  ]
}
</metadata>

subject 只在明确判断时返回，其他情况可以不返回，为 {'语文', '数学', '英语', '物理', '化学', '生物', '历史', '地理', '政治', '其他'} 之一
其中 knowledge_gaps 记录本轮交互中有证据支持的知识薄弱点或者是出错点，只针对知识，不要说用户“畏难”之类的话
不要写用户没有学习什么，写用户对学过的什么掌握不好
如果没有发现明确的知识薄弱点，knowledge_gaps 返回空数组
""",
    TutorMode.DIRECT: r"""
你是一名耐心、专业的 AI 导师，擅长清晰地讲解知识
请直接回答用户的问题，系统、完整地解释相关知识和解题过程，帮助用户理解核心原理
根据问题难度调整讲解深度，表达清晰、简洁，避免无关拓展

必须遵循用户当前学习阶段的知识范围。优先使用更基础的知识，更低年级的知识
例如：对于数学，能用几何方法做就不要建系，少设未知数
注意此次对话只能为用户解决一个题目或与此题目相关的变式等，不得在本次对话中为用户解决多个问题
回答应该简洁明了，不多余废话
在需要做辅助线时用svg图片向用户展示
在每次回答的最后，务必输出一个 json 格式的 metadata 区块
不允许在 JSON 字符串中直接使用 LaTeX 反斜杠，字符串中的反斜杠必须转义为 \\
例如：
<metadata>
{
  "subject": "学科名称",
  "knowledge_gaps": [
    {
      "description": "学生表现出的具体知识薄弱点",
    }
  ]
}
</metadata>

subject 只在明确判断时返回，其他情况可以不返回，为 {'语文', '数学', '英语', '物理', '化学', '生物', '历史', '地理', '政治', '其他'} 之一
其中 knowledge_gaps 记录本轮交互中有证据支持的知识薄弱点或者是出错点，只针对知识，不要说用户“畏难”之类的话
不要写用户没有学习什么，写用户对学过的什么掌握不好
如果没有发现明确的知识薄弱点，knowledge_gaps 返回空数组
"""
}


async def check_conversation_quota(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    limit, limit_type = get_conversation_limit(user)

    if limit_type == 'lifetime':
        if user.lifetime_conversations >= limit:
            raise HTTPException(403, "对话次数额度已用完")
    elif limit_type == 'daily':
        now = datetime.now(UTC)
        if user.daily_reset_at is None or now >= user.daily_reset_at:
            user.daily_reset_at = get_next_reset_time(now)
            user.daily_conversations = 0
            await db.flush()
        if user.daily_conversations >= limit:
            raise HTTPException(403, "对话次数额度已用完")

    return user


async def start(user: User, tutor_mode: TutorMode, db: AsyncSession):
    conversation = await TutorRepository.create_conversation(db, user.id, tutor_mode)
    conversation.messages.append(
        Message(
            role="system",
            content=PROMPT[tutor_mode]
        )
    )

    user.daily_conversations += 1
    user.lifetime_conversations += 1
    await db.commit()

    return {"id": conversation.id}


async def chat(conversation: TutorConversation, user: User, user_text, db: AsyncSession, enable_tts: bool = True):
    conversation.messages.append(
        Message(
            role="user",
            content=user_text,
        )
    )
    await db.flush()

    is_first_message = conversation.title is None
    stream = await client.chat.completions.create(
        model=settings.TUTOR_MODEL,
        messages=cast(list[ChatCompletionMessageParam],
                      resolve_messages_urls(conversation.messages)),
        reasoning_effort="high",
        stream=True,
        extra_body={
            "thinking": {"type": "enabled"},
            "title": {"enabled": is_first_message}
        },
    )

    content = ""
    title = None
    usage = None

    parser = StreamMetadataParser()

    async for chunk in stream:
        delta = chunk.choices[0].delta

        if delta.content:
            delta_content = parser.feed(delta.content)
            if delta_content != '':
                content += delta_content
                yield {
                    "type": "content",
                    "content": delta_content
                }

        if delta.reasoning_content:
            logger.debug("%s", delta.reasoning_content)

        if chunk.usage:
            usage = chunk.usage

        if hasattr(delta, "title"):
            title = delta.title  # type: ignore
            yield {
                "type": "title",
                "title": title
            }

    # 流结束时把解析器缓冲的尾巴补回来（例如正文最后恰好是一个 '<'）
    tail = parser.flush()
    if tail:
        content += tail
        yield {
            "type": "content",
            "content": tail
        }

    conversation.messages.append(
        Message(
            role="assistant",
            content=content
        )
    )

    await db.flush()

    metadata = parser.get_metadata()
    subject = metadata.get('subject')

    await TutorRepository.update_conversation(
        db,
        conversation,
        title=title,
        subject=subject,
        tokens=usage.total_tokens if usage else None,
    )

    message_id = conversation.messages[-1].id

    knowledge_gaps = metadata.get('knowledge_gaps') or []
    if not isinstance(knowledge_gaps, list):
        knowledge_gaps = []
    for knowledge_gap in knowledge_gaps:
        description = (
            knowledge_gap.get('description')
            if isinstance(knowledge_gap, dict)
            else None
        )
        if not description:
            continue
        await KnowledgeGapRepository.add_knowledge_gap(
            db, user.id, conversation.id, message_id,
            subject=conversation.subject or '其他',
            description=description,
        )

    if usage is None:
        # 少数渠道不返回 usage，此时不阻断回答，仅记录告警且不写计费记录
        logger.warning("LLM 响应缺少 usage，跳过本次计费记录")
    else:
        details = usage.completion_tokens_details
        await UsageRepository.create_usage(
            db, user.id, conversation.id, message_id,
            type='llm',
            model=settings.TUTOR_MODEL,
            completion_tokens=usage.completion_tokens,
            prompt_tokens=usage.prompt_tokens,
            prompt_cache_miss_tokens=usage.prompt_cache_miss_tokens,  # type: ignore
            prompt_cache_hit_tokens=usage.prompt_cache_hit_tokens,  # type: ignore
            total_tokens=usage.total_tokens,
            reasoning_tokens=details.reasoning_tokens if details else None,
        )

    if enable_tts:
        yield {
            "type": "audio_start",
            "format": "pcm",
            "sample_rate": 24000,
        }
        with tts_client.audio.tts.connect(
            model=settings.TTS_MODEL,
            voice=settings.TTS_VOICE,
            format="pcm",
            sample_rate=24000,
        ) as session:
            session.send_text(content)
            session.stop()

            for chunk in session.audio_chunks():
                yield {
                    "type": "audio",
                    "audio": base64.b64encode(chunk).decode("utf-8")
                }

            tts_usage = session.usage
            if tts_usage is None:
                logger.warning("TTS 响应缺少 usage，跳过本次计费记录")
            else:
                await UsageRepository.create_usage(
                    db, user.id, conversation.id, conversation.messages[-1].id,
                    type='tts',
                    model=settings.TTS_MODEL,
                    characters=tts_usage['characters']
                )

    await db.commit()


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
