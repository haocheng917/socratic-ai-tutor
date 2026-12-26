from __future__ import annotations

from enum import IntEnum, auto
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .user import User


class Grade(IntEnum):
    GRADE_1 = auto()
    GRADE_2 = auto()
    GRADE_3 = auto()
    GRADE_4 = auto()
    GRADE_5 = auto()
    GRADE_6 = auto()
    GRADE_7 = auto()
    GRADE_8 = auto()
    GRADE_9 = auto()
    SENIOR_1 = auto()
    SENIOR_2 = auto()
    SENIOR_3 = auto()

    @property
    def label(self) -> str:
        if self <= 9:
            return f"{self.value}年级"
        return f"高{['一', '二', '三'][self.value - 10]}"


class Student(Base):
    __tablename__ = 'students'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str | None] = mapped_column(String, nullable=True)
    grade: Mapped[Grade] = mapped_column(SQLEnum(Grade))
    region: Mapped[str] = mapped_column(String)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))

    user: Mapped[User] = relationship(back_populates="students")
