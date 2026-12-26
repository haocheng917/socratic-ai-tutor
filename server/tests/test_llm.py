import asyncio
from socratic_ai_tutor.services.llm import LLM


async def get_weather(location):
    return "-273°C"


llm = LLM({
    'get_weather': get_weather
})


messages = [
    {"role": "user", "content": "我在 Hangzhou, Zhejiang 应该穿什么衣服"}
]


async def test():
    async for c in llm.send_message_stream(
        messages=messages,
        reasoning_effort='low',
        tools=[
            {
                "type": "function",
                "function": {
                    "name": "get_weather",
                    "description": "Get weather of a location, the user should supply a location first.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "location": {
                                "type": "string",
                                "description": "The city and state, e.g. San Francisco, CA",
                            },
                        },
                        "required": ["location"],
                    },
                },
            },
        ],
        title=True,
    ):
        print(c)

asyncio.run(test())
print(messages)
print(llm.usage)
