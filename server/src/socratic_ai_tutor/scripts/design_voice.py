import base64
import os

import dashscope


client = dashscope.Client(
    api_key=os.getenv("TTS_API_KEY"),
    workspace=os.getenv("TTS_WORKSPACE"),
    region="cn-beijing",
)

target_model = 'cosyvoice-v3.5-flash'
assert target_model
designed = client.audio.voice_design.create(
    target_model=target_model,

    voice_prompt=(
        "一位年轻的成年男性教师，约30岁，"
        "中低音区，音色温暖、自然、清晰，"
        "带有轻微磁性，但不过分低沉。"
        "普通话标准，咬字清楚，发音自然流畅。"
        "语速中等偏慢，节奏平稳，停顿自然。"
        "语气温和、耐心、沉稳，富有亲和力和知识感。"
        "讲解知识时逻辑清晰，重点突出，"
        "像一位善于启发学生思考的老师，"
        "而不是新闻播音员或机械语音助手。"
        "避免夸张的情绪表达和刻意的播音腔。"
    ),

    preview_text=(
        "你好，欢迎来到 Socratic Tutor。"
        "学习并不只是记住答案，更重要的是理解答案背后的原因。"
        "接下来，我们一起从一个简单的问题开始，"
        "逐步探索它背后的知识。"
    ),

    prefix="aitutor",

    language_hints=["zh"],

    parameters={
        "sample_rate": 24000,
        "response_format": "wav",
    },
)

voice_id = designed.voice_id

print("Voice ID:", voice_id)

with open("socratic_tutor_preview.wav", "wb") as f:
    f.write(base64.b64decode(designed.preview_audio["data"]))
