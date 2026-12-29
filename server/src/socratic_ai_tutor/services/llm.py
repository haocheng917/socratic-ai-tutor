import json
import logging
import time
from collections.abc import AsyncGenerator
from typing import cast
from openai.types import ReasoningEffort
from openai.types.chat.chat_completion_tool_union_param import ChatCompletionToolUnionParam
from openai.types.chat import ChatCompletionMessageParam
from openai import AsyncOpenAI

from socratic_ai_tutor.core.config import settings
from socratic_ai_tutor.utils.message import resolve_messages_urls


logger = logging.getLogger(__name__)


client = AsyncOpenAI(
    api_key=settings.TUTOR_API_KEY,
    base_url=settings.TUTOR_BASE_URL,
    timeout=settings.LLM_TIMEOUT,
)


class LLM:
    def __init__(self, tools_map: dict | None = None):
        self.tools_map = tools_map
        self.title = None
        self.content = ""
        self.responses = []

    async def execute_tool(self, name: str, arguments: dict):
        if self.tools_map is None:
            return
        func = self.tools_map.get(name)
        if func is None:
            return
        return await func(**arguments)

    async def send_message(
        self,
        messages,
        reasoning_effort: ReasoningEffort,
    ):
        response = await client.chat.completions.create(
            model=settings.TUTOR_MODEL,
            messages=messages,
            stream=False,
            reasoning_effort=reasoning_effort,
            extra_body={
                "thinking": {"type": "enabled"},
            },
        )

        return response

    async def send_message_stream(
        self,
        messages,
        reasoning_effort: ReasoningEffort,
        tools: list[ChatCompletionToolUnionParam],
        title: bool
    ) -> AsyncGenerator[dict, None]:
        self.content = ""
        self.title = None
        self.responses = []
        for round_no in range(1, settings.MAX_TOOL_ROUNDS + 1):
            logger.info(
                "LLM round %d: 请求模型 (已有消息=%d)",
                round_no,
                len(messages) + len(self.responses),
            )
            request_started = time.perf_counter()
            stream = await client.chat.completions.create(
                model=settings.TUTOR_MODEL,
                messages=cast(list[ChatCompletionMessageParam],
                              resolve_messages_urls(messages + [m for m, _ in self.responses], True)),
                tools=tools,
                stream=True,
                reasoning_effort=reasoning_effort,
                extra_body={
                    "thinking": {"type": "enabled"},
                    # 第一轮经常以工具调用结束，此时模型不会返回标题。
                    # 在拿到标题前，后续的工具轮次需要继续请求标题。
                    "title": {"enabled": bool(title and self.title is None)}
                },
            )
            logger.info("LLM round %d: 流已建立，开始接收", round_no)

            round_content = ""
            reasoning_content = ""
            tool_calls = []
            usage = None
            chunk_count = 0

            async for chunk in stream:
                chunk_count += 1
                if chunk_count == 1:
                    logger.info(
                        "LLM round %d: 收到首个 chunk (%.2fs)",
                        round_no,
                        time.perf_counter() - request_started,
                    )
                if chunk.usage:
                    usage = chunk.usage

                if not chunk.choices:
                    continue

                delta = chunk.choices[0].delta

                # 正文
                if delta.content:
                    self.content += delta.content
                    round_content += delta.content

                    yield {
                        "type": "content",
                        "content": delta.content,
                    }

                # 思考过程（只保存，不输出给前端）
                if hasattr(delta, "reasoning_content"):
                    reasoning_content += delta.reasoning_content or ""  # type: ignore

                if hasattr(delta, "title"):
                    self.title = delta.title  # type: ignore
                    yield {
                        "type": "title",
                        "title": self.title
                    }

                # 收集工具调用
                if delta.tool_calls:
                    for call in delta.tool_calls:
                        index = call.index

                        while len(tool_calls) <= index:
                            tool_calls.append({
                                "id": "",
                                "type": "function",
                                "function": {
                                        "name": "",
                                        "arguments": "",
                                },
                            })

                        current = tool_calls[index]

                        if call.id:
                            current["id"] += call.id

                        if call.function:
                            if call.function.name:
                                current["function"]["name"] += call.function.name

                            if call.function.arguments:
                                current["function"]["arguments"] += call.function.arguments

            logger.info(
                "LLM round %d: 流结束 (chunks=%d content_chars=%d reasoning_chars=%d tool_calls=%d, %.2fs)",
                round_no,
                chunk_count,
                len(round_content),
                len(reasoning_content),
                len(tool_calls),
                time.perf_counter() - request_started,
            )

            if not tool_calls:
                self.responses.append(({
                    "role": "assistant",
                    "content": round_content,
                    "reasoning_content": reasoning_content,
                }, usage))
                yield {'type': 'done'}
                return

            self.responses.append(({
                "role": "assistant",
                "content": round_content,
                "reasoning_content": reasoning_content,
                "tool_calls": tool_calls,
            }, usage))

            for call in tool_calls:
                event = None
                tool_name = call["function"]["name"]
                try:
                    arguments = json.loads(call["function"]["arguments"])
                except (json.JSONDecodeError, TypeError):
                    logger.warning(
                        "工具 %s 参数解析失败: %r",
                        tool_name,
                        call["function"]["arguments"],
                    )
                    result = '参数解析错误'
                else:
                    logger.info(
                        "工具 %s: 开始执行 args=%s",
                        tool_name,
                        str(arguments)[:200],
                    )
                    result = await self.execute_tool(
                        name=tool_name,
                        arguments=arguments,
                    )
                    logger.info(
                        "工具 %s: 执行完成 result=%s",
                        tool_name,
                        str(result)[:200],
                    )
                    if (
                        tool_name == 'add_knowledge_point'
                        and isinstance(arguments, dict)
                        and arguments.get("point_name")
                    ):
                        event = {
                            'type': 'add_knowledge_point',
                            'data': arguments
                        }
                    if tool_name == 'add_mistake':
                        event = {
                            'type': 'add_mistake',
                            'data': arguments
                        }
                    elif tool_name == 'propose_quiz':
                        event = {
                            'type': 'propose_quiz',
                            'data': arguments
                        }
                    elif tool_name == 'update_mastery':
                        event = {
                            'type': 'update_mastery',
                            'data': arguments
                        }
                    if event:
                        yield {
                            "type": "event",
                            "event": event,
                        }

                self.responses.append(({
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": json.dumps(result, ensure_ascii=False),
                    "event": event,
                }, None))
        yield {
            'type': 'error',
            'detail': '超出工具调用轮数'
        }
