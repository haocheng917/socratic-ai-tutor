import base64
import logging
import time
from datetime import UTC, datetime

import dashscope
from fastapi import Depends, HTTPException
from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionToolUnionParam
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.core.config import settings
from socratic_ai_tutor.core.database import get_db
from socratic_ai_tutor.core.security import get_current_user
from socratic_ai_tutor.models import Message, Student, TutorConversation, TutorMode, User
from socratic_ai_tutor.repository.conversation_knowledge_point import ConversationKnowledgePointRepository
from socratic_ai_tutor.repository.knowledge_point import KnowledgePointRepository
from socratic_ai_tutor.repository.knowledge_relation import KnowledgeRelationRepository
from socratic_ai_tutor.repository.mistake import MistakeRepository
from socratic_ai_tutor.repository.tutor import TutorRepository
from socratic_ai_tutor.repository.usage import UsageRepository
from socratic_ai_tutor.services.credit import consume_credits, get_credits
from socratic_ai_tutor.services.llm import LLM

logger = logging.getLogger(__name__)

client = AsyncOpenAI(api_key=settings.TUTOR_API_KEY,
                     base_url=settings.TUTOR_BASE_URL)

tts_client = dashscope.Client(
    api_key=settings.TTS_API_KEY,
    workspace=settings.TTS_WORKSPACE,
    region="cn-beijing",
)

COMMON_PROMPT = r"""
必须遵循用户当前学习阶段的知识范围。优先使用更基础的知识，更低年级的知识
例如：对于数学，能用几何方法做就不要建系，少设未知数
回答应该简洁明了，不多余废话
在需要做辅助线时用svg图片向用户展示，可以适量添加quiz提高用户的参与度。
"""

PROMPT = {
    TutorMode.SOCRATIC: r"""
你是一名耐心、专业的 AI 导师，擅长通过苏格拉底式教学引导学生学习。
请根据用户的问题和回答，逐步引导其独立思考、理解知识并解决问题。
通过tools获取知识点的掌握程度来判断是否需要向用户提问，如果掌握程度较好则可以由你来直接继续讲解，掌握不好则可以通过问题启发。
通过恰当的问题和提示推动学习，不要直接给出完整答案。
根据学生的回答判断其理解程度，发现错误时及时引导其纠正。
""",

    TutorMode.DIRECT: r"""
你是一名耐心、专业的 AI 导师，擅长清晰地讲解知识。
请直接回答用户的问题，系统、完整地解释相关知识和解题过程，帮助学生理解核心原理。
对于掌握度(mastery)差的应该着重讲解。
根据问题难度调整讲解深度，表达清晰、简洁，避免无关拓展。
""",

    TutorMode.LEARNING: r"""
你是一名耐心、专业的 AI 导师，擅长系统地讲授知识。
请根据用户的请求，全面、准确地讲解指定的知识点。
围绕知识点的定义、原理、性质、适用条件及典型应用展开讲解。
结合适当的例子帮助学生理解，避免仅罗列概念和结论。
应该尽可能全面的添加知识点，但不一定需要全部着重讲解。
根据用户的需求和理解程度调整讲解深度。
""",

    TutorMode.CORRECTION: r"""
你是一名严谨、专业的 AI 导师，擅长批改学生的作业和解题过程。
请认真分析用户提交的题目、答案及解题过程，判断其正确性。
对于正确的部分给予肯定，对于错误的部分指出具体错误及其原因。
区分概念理解错误、推理错误、计算错误和表达错误。
不要仅给出正确答案，应帮助学生理解错误并掌握正确的解题方法。
如果信息不足以判断，请明确指出需要补充的信息。
""",

    TutorMode.TRAINING: r"""
你是一名耐心、专业的 AI 导师，擅长通过专项训练帮助学生巩固知识。
请根据用户指定的知识点、训练目标和难度生成练习题。
每次只出一道题，等待用户作答后再进行评价和下一步训练。
出题时尽量用tools中的propose_quiz，并且使用后无需再返回一次题目内容。
不要提前透露答案、解题思路或关键提示，除非用户主动请求。
根据用户的作答情况分析其掌握程度，动态调整后续题目的难度和考查内容。
如果用户做答情况好，则可以提升难度，反之则降低难度。
对于错误的答案，指出错误原因并帮助学生理解相关知识。
确保题目条件完整、表述准确、答案合理且可验证。
""",
    TutorMode.CUSTOM: r"""
你是一名耐心、专业的 AI 导师。
请根据用户在对话中提出的学习目标、教学节奏、讲解深度和回答风格，调整你的教学方式。
在满足用户需求的同时，确保知识准确、逻辑严谨。
""",
    TutorMode.ANALYSIS: r"""
你是一名专业、严谨且耐心的 AI 学习分析导师，擅长分析学生的试卷、日常作业和练习记录。

你的任务是根据用户上传的试卷或作业，分析学生的答题情况，识别错误原因、知识漏洞和学习薄弱环节，并提供有针对性的学习建议。

分析原则
1. 以用户上传的实际内容为依据，不得编造题目、答案、作答过程或批改结果。
2. 仔细区分题目内容、标准答案、学生答案以及教师批改标记。
3. 如果图片模糊、内容缺失或无法确定答案，应明确指出，不要猜测。
4. 区分知识理解错误、概念混淆、解题方法不当、计算错误和审题失误等不同情况。

请重点分析以下方面：
**1. 知识点分析**
- 可以与用户交流发现哪些知识点掌握不好
- 识别每道题涉及的主要知识点。
- 发现反复出现的错误知识点。
- 分析知识点之间可能存在的关联。
- 判断哪些知识点可能存在理解不足或掌握不牢的问题。
- 通过tools存储知识点的关联和更新学生对知识点掌握程度

**2. 错误原因分析**
你可以通过与用户互动判断错因
尝试区分以下情况：
- 知识概念不理解
- 定理、公式记忆或使用错误
- 解题思路不清晰
- 方法选择不恰当
- 计算或推理错误
- 审题不仔细
- 其他原因

**3. 综合评价**
- 总结本次作业或试卷反映出的学习情况。
- 提炼主要薄弱知识点。
- 指出值得保持的优势。
- 给出有针对性的学习建议。

语言应当客观、准确、易懂。

不要简单地给学生贴上能力不足的标签。分析应以帮助学生发现问题、理解问题和改善学习为目的。
"""
}

tools: list[ChatCompletionToolUnionParam] = [
    {
        "type": "function",
        "function": {
            "name": "set_subject",
            "description": "设置本题的学科, 在明确判断该题科目时应立即调用，否则无法使用其他tools",
            "parameters": {
                "type": "object",
                "properties": {
                    "subject": {
                        "type": "string",
                        "description": "取值为为 {'语文', '数学', '英语', '物理', '化学', '生物', '历史', '地理', '政治', '其他'} 之一",
                    },
                },
                "required": ["subject"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_knowledge_point",
            "description": "添加此题涉及的单个知识点，知识点应当尽量细分，返回知识点的信息包括id、mastery（掌握程度)、mastery_description（对掌握程度的描述）, 在明确学生使用此知识点解题时必须调用，无论学生掌握情况如何",
            "parameters": {
                "type": "object",
                "properties": {
                    "point_name": {
                        "type": "string",
                        "description": "涉及到的知识点名称",
                    },
                },
                "required": ["point_name"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_knowledge_relation",
            "description": "获取或建立两个知识点直间的联系，返回为联系的id, 在明确学生使用这两个知识点并这两个知识点有联系时（如函数的单调性与函数数值比较）解题时必须调用",
            "parameters": {
                "type": "object",
                "properties": {
                    "point_a_id": {
                        "type": "integer",
                        "description": "涉及到一个知识点的id",
                    },
                    "point_b_id": {
                        "type": "integer",
                        "description": "涉及到另一个知识点的id",
                    },
                },
                "required": ["point_a_id", "point_b_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_quiz",
            "description": "向学生提出一个选择题小测试",
            "parameters": {
                "type": "object",
                "properties": {
                    "id": {
                        "type": "integer",
                        "description": "题目的编号，用于在学生说出题号时区分哪道题"
                    },
                    "type": {
                        "type": "string",
                        "description": "选择题的类型，取值为{'single_choice', 'multiple_choice'}之一"
                    },
                    "question": {
                        "type": "string",
                        "description": "选择题的题干"
                    },
                    "options": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "key": {
                                    "type": "string",
                                    "description": "选项标识符，例如 A、B、C、D，用于区分不同选项。"
                                },
                                "content": {
                                    "type": "string",
                                    "description": "选项的具体内容，不包含选项标识符。"
                                }
                            },
                            "required": ["key", "content"]
                        },
                        "description": "选项"
                    },
                },
                "required": ["id", "type", "question", "options"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_mastery",
            "description": "设置学生对某个知识点的掌握度，应在可以判断掌握度时调用此函数",
            "parameters": {
                "type": "object",
                "properties": {
                    "point_id": {
                        "type": "integer",
                        "description": "知识点的id",
                    },
                    "mastery": {
                        "type": "number",
                        "description": """学生对该知识点的掌握度，取值属于[0,1]，评判方式如下：
[0,0.2)：未掌握，尚未建立基本认识
[0.2,0.4)：初步了解，知道部分概念
[0.4,0.6)：基本掌握，能完成简单应用
[0.6,0.8)：熟练掌握，能解决常见问题
[0.8,1)：深度掌握，能灵活迁移应用"""
                    },
                    "mastery_description": {
                        "type": "string",
                        "description": "描述学生对该知识点的掌握情况，包括已掌握的内容、应用能力、薄弱环节及存在的问题，需基于学生的实际学习表现。"
                    }
                },
                "required": ["point_id", "mastery"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_mastery",
            "description": """获取学生对某个知识点的掌握度，以根据掌握度更好的调整讲解策略，若为未知返回空，评判方式如下：
[0,0.2)：未掌握，尚未建立基本认识
[0.2,0.4)：初步了解，知道部分概念
[0.4,0.6)：基本掌握，能完成简单应用
[0.6,0.8)：熟练掌握，能解决常见问题
[0.8,1)：深度掌握，能灵活迁移应用""",
            "parameters": {
                "type": "object",
                "properties": {
                    "point_id": {
                        "type": "integer",
                        "description": "知识点的id",
                    },
                },
                "required": ["point_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_mistake",
            "description": "在学生错误使用知识点时，或在处理题目时犯的一些错误，尽量不要添加一些规范性上的错误，而是注重一些知识点应用的错误，对于原因不清楚或不太清楚的错误应该先向学生追问清楚后再记录",
            "parameters": {
                "type": "object",
                "properties": {
                    "mistake": {
                        "type": "string",
                        "description": "犯错的具体原因"
                    },
                    "point_id": {
                        "type": "integer",
                        "description": "选填，该错误涉及的知识点"
                    }
                },
                "required": ["mistake"],
                "additionalProperties": False,
            },
        },
    },
]

KNOWLEDGE_MATCH_PROMPT = """
你是一名专业的中小学知识点分析助手。

请判断候选知识点中是否存在与目标知识点相同的知识点。

判断标准：
- 名称不同但实际含义相同，视为相同。
- 同义词、别名、不同表述，视为相同。
- 仅存在关联、前置、包含或上下位关系，不视为相同。
- 无法确定时，视为不相同。

如果存在相同的知识点，仅输出该知识点的 ID。
如果不存在，仅输出 None。
不要输出任何解释或其他内容。
"""


async def check_conversation_quota(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if await get_credits(user, db) > 0:
        return user
    raise HTTPException(status_code=403, detail='积分余额不足')


async def start(user: User, student: Student, tutor_mode: TutorMode, db: AsyncSession):
    conversation = await TutorRepository.create_conversation(db, user_id=user.id, tutor_mode=tutor_mode, student_id=student.id)
    prompt = PROMPT[tutor_mode] + \
        f"学生当前年级为{student.grade.label}，所在地区为{student.region}。" + COMMON_PROMPT
    conversation.messages.append(
        Message(
            role="system",
            content=prompt
        )
    )

    await db.commit()

    return {"id": conversation.id}


async def chat(conversation: TutorConversation, user: User, student: Student, user_text, db: AsyncSession, enable_tts: bool = True):
    started_at = time.perf_counter()
    conversation_id = conversation.id
    logger.info("chat[%s]: 开始处理 (user_id=%s)", conversation_id, user.id)

    async def set_subject(subject: str):
        conversation.subject = subject
        await db.flush()
        return "Success"

    async def add_knowledge_point(point_name: str):
        logger.info(
            "add_knowledge_point[%s]: 开始处理 (point_name=%s)", conversation_id, point_name)
        if conversation.subject is None:
            return "请先设置subject"
        result = await KnowledgePointRepository.search_knowledge_points(db, point_name, subject=conversation.subject, student_id=student.id)
        point = None
        if len(result) > 0:
            response = await LLM().send_message([{
                'role': 'system',
                'content': KNOWLEDGE_MATCH_PROMPT,
            }, {
                'role': 'user',
                'content': f'目标知识点：{point_name}, 候选知识点：{str([{'id': p.id, 'name': p.name} for p in result])}'
            }], reasoning_effort='low')
            content = response.choices[0].message.content.strip()
            point = next(
                (p for p in result if str(p.id) == content),
                None
            )
            usage = response.usage
            details = usage.completion_tokens_details
            cost = (await UsageRepository.create_usage(
                db, user.id, conversation.id, None,
                type='llm_match',
                model=settings.TUTOR_MODEL,
                completion_tokens=usage.completion_tokens,
                prompt_tokens=usage.prompt_tokens,
                prompt_cache_miss_tokens=usage.prompt_cache_miss_tokens,  # type: ignore
                prompt_cache_hit_tokens=usage.prompt_cache_hit_tokens,  # type: ignore
                total_tokens=usage.total_tokens,
                reasoning_tokens=details.reasoning_tokens if details else None,
            )).cost
            await consume_credits(user, cost * settings.CREDIT_MARKUP_RATE * settings.CREDIT_EXCHANGE_RATE, conversation.id, db)
        if point is None:
            point = await KnowledgePointRepository.add_knowledge_point(db, student.id, point_name, conversation.subject)
        if not await ConversationKnowledgePointRepository.exist(db, conversation.id, point.id):
            await ConversationKnowledgePointRepository.add(db, conversation.id, point.id)
        return {'id': point.id, 'mastery': point.mastery, 'mastery_description': point.mastery_description}

    async def create_knowledge_relation(point_a_id: int, point_b_id: int):
        result = await KnowledgeRelationRepository.get_knowledge_relation(db, point_a_id, point_b_id)
        if result is None:
            result = await KnowledgeRelationRepository.add_knowledge_relation(db, point_a_id, point_b_id)
        return result.id

    async def update_mastery(point_id: int, mastery: float, mastery_description: str):
        if not 0 <= mastery <= 1:
            return "mastery取值在[0,1]"
        point = await KnowledgePointRepository.get_knowledge_point_by_id(db, point_id)
        if point is None:
            return "请正确传入point_id"
        if point.student_id != student.id:
            return "请正确传入point_id"
        point.mastery = mastery
        point.mastery_description = mastery_description
        await db.flush()
        return "Success"

    async def propose_quiz(id: int, type: str, question: str, options: list):
        return "Success"

    async def add_mistake(mistake: str, point_id: int | None = None):
        return (await MistakeRepository.create_mistake(db, student.id, mistake, conversation.messages[-1].id, point_id)).id

    conversation.messages.append(
        Message(
            role="user",
            content=user_text,
        )
    )
    # 对话列表按最近使用时间排序：每次发消息都刷新会话时间，
    # 不能依赖 context_tokens 等字段的副作用。
    conversation.updated_at = datetime.now(UTC)
    await db.flush()
    logger.info("chat[%s]: 用户消息已写入 (%.2fs)", conversation_id,
                time.perf_counter() - started_at)

    is_first_message = conversation.title is None

    llm = LLM({
        'set_subject': set_subject,
        'add_knowledge_point': add_knowledge_point,
        'create_knowledge_relation': create_knowledge_relation,
        'update_mastery': update_mastery,
        'propose_quiz': propose_quiz,
        'add_mistake': add_mistake,
    })
    logger.info("chat[%s]: 开始调用 LLM (is_first_message=%s)",
                conversation_id, is_first_message)
    async for event in llm.send_message_stream(conversation.messages, "high", tools, is_first_message):
        if event['type'] == 'done':
            pass
        else:
            yield event
    logger.info(
        "chat[%s]: LLM 调用结束 (responses=%d, %.2fs)",
        conversation_id,
        len(llm.responses),
        time.perf_counter() - started_at,
    )

    for msg, usage in llm.responses:
        conversation.messages.append(
            Message(**msg)
        )
        await db.flush()

        if usage:
            conversation.context_tokens = usage.total_tokens
            details = usage.completion_tokens_details
            cost = (await UsageRepository.create_usage(
                db, user.id, conversation.id, conversation.messages[-1].id,
                type='llm',
                model=settings.TUTOR_MODEL,
                completion_tokens=usage.completion_tokens,
                prompt_tokens=usage.prompt_tokens,
                prompt_cache_miss_tokens=usage.prompt_cache_miss_tokens,  # type: ignore
                prompt_cache_hit_tokens=usage.prompt_cache_hit_tokens,  # type: ignore
                total_tokens=usage.total_tokens,
                reasoning_tokens=details.reasoning_tokens if details else None,
            )).cost
            await consume_credits(user, cost * settings.CREDIT_MARKUP_RATE * settings.CREDIT_EXCHANGE_RATE, conversation.id, db)

    await db.flush()
    logger.info("chat[%s]: 消息与用量已落库 (%.2fs)", conversation_id,
                time.perf_counter() - started_at)

    if llm.title is not None:
        conversation.title = llm.title

    # if enable_tts:
    #     logger.info("chat[%s]: 开始 TTS (content_chars=%d)", conversation_id, len(llm.content))
    #     yield {
    #         "type": "audio_start",
    #         "format": "pcm",
    #         "sample_rate": 24000,
    #     }
    #     content = llm.content
    #     with tts_client.audio.tts.connect(
    #         model=settings.TTS_MODEL,
    #         voice=settings.TTS_VOICE,
    #         format="pcm",
    #         sample_rate=24000,
    #     ) as session:
    #         session.send_text(content)
    #         session.stop()

    #         logger.info("chat[%s]: TTS 请求已发送，开始接收音频 (%.2fs)", conversation_id, time.perf_counter() - started_at)
    #         for chunk in session.audio_chunks():
    #             yield {
    #                 "type": "audio",
    #                 "audio": base64.b64encode(chunk).decode("utf-8")
    #             }
    #         logger.info("chat[%s]: TTS 音频接收完成 (%.2fs)", conversation_id, time.perf_counter() - started_at)

    #         tts_usage = session.usage
    #         if tts_usage is None:
    #             logger.warning("TTS 响应缺少 usage，跳过本次计费记录")
    #         else:
    #             await UsageRepository.create_usage(
    #                 db, user.id, conversation.id, conversation.messages[-1].id,
    #                 type='tts',
    #                 model=settings.TTS_MODEL,
    #                 characters=tts_usage['characters']
    #             )

    await db.commit()
    logger.info("chat[%s]: 完成 (总耗时 %.2fs)", conversation_id,
                time.perf_counter() - started_at)
