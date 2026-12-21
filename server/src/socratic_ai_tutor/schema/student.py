from pydantic import BaseModel

from socratic_ai_tutor.models import Grade


class CreateStudentRequest(BaseModel):
    name: str | None = None
    grade: Grade
    region: str