import json
from collections.abc import AsyncGenerator
from typing import cast
from openai.types import ReasoningEffort
from openai.types.chat.chat_completion_tool_union_param import ChatCompletionToolUnionParam
from openai.types.chat import ChatCompletionMessageParam
from openai import AsyncOpenAI

from socratic_ai_tutor.core.config import settings
from socratic_ai_tutor.utils.message import resolve_messages_urls


client = AsyncOpenAI(api_key=settings.TUTOR_API_KEY,
                     base_url=settings.TUTOR_BASE_URL)


class LLM:
    def __init__(self, tools_map: dict | None = None):
        self.tools_map = tools_map
        self.title = None
        self.content = ""
        self.delta_messages = []
        self.usage = []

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
        tools: list[ChatCompletionToolUnionParam],
        title: bool
    ) -> AsyncGenerator[dict, None]:
        self.content = ""
        for _ in range(settings.MAX_TOOL_ROUNDS):
            stream = await client.chat.completions.create(
                model=settings.TUTOR_MODEL,
                messages=cast(list[ChatCompletionMessageParam],
                              resolve_messages_urls(messages + self.delta_messages)),
                tools=tools,
                stream=True,
                reasoning_effort=reasoning_effort,
                extra_body={
                    "thinking": {"type": "enabled"},
                    "title": {"enabled": title}
                },
            )
            if title:
                title = False

            round_content = ""
            reasoning_content = ""
            tool_calls = []

            async for chunk in stream:
                if chunk.usage:
                    self.usage.append(chunk.usage)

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

                        if index >= len(tool_calls):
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


            if not tool_calls:
                self.delta_messages.append({
                    "role": "assistant",
                    "content": round_content,
                    "reasoning_content": reasoning_content,
                })
                yield {'type': 'done'}
                return

            self.delta_messages.append({
                "role": "assistant",
                "content": round_content,
                "reasoning_content": reasoning_content,
                "tool_calls": tool_calls,
            })

            for call in tool_calls:
                try:
                    arguments = json.loads(call["function"]["arguments"])
                    result = await self.execute_tool(
                        name=call["function"]["name"],
                        arguments=json.loads(call["function"]["arguments"]),
                    )
                except Exception as e:
                    result = '参数解析错误'

                self.delta_messages.append({
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": json.dumps(result, ensure_ascii=False),
                })
        yield {
            'type': 'error',
            'detail': '超出工具调用轮数'
        }
