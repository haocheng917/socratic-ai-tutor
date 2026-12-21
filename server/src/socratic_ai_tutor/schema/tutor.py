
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