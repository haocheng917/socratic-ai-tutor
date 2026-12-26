
from openai.types.chat import ChatCompletionContentPartParam
from pydantic import BaseModel

from socratic_ai_tutor.models import TutorMode


class StartRequest(BaseModel):
    tutor_mode: TutorMode = TutorMode.SOCRATIC
    student_id: int

class ChatRequest(BaseModel):
    conversation_id: int
    content: str | list[ChatCompletionContentPartParam]
    student_id: int
    # 默认不生成 TTS，前端需要朗读时显式传 true
    enable_tts: bool = False
