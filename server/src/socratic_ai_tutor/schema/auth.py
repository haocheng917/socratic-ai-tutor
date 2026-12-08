import re
from pydantic import AfterValidator
from typing import Annotated
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UserRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=20,
                          description="用户名长度3-20位")
    password: str = Field(..., min_length=8, max_length=32,
                          description="密码长度8-32位")


class UserLoginByPassword(BaseModel):
    identifier: str
    password: str


class UserLoginByPhone(BaseModel):
    phone_number: str
    varify_code: str


class UserQuota(BaseModel):
    used: int
    limit: int
    remaining: int
    limit_type: str
    reset_at: datetime | None = None


class UserMe(BaseModel):
    id: int
    phone_number: str
    username: str | None = None
    has_password: bool = False
    membership_plan: str
    effective_membership: str
    membership_expire_at: datetime | None
    quota: UserQuota

    model_config = ConfigDict(from_attributes=True)


def validate_phone_number(value: str) -> str:
    if not re.fullmatch(r"1[3-9]\d{9}", value):
        raise ValueError("手机号格式不正确")

    return value


PhoneNumber = Annotated[str, AfterValidator(validate_phone_number)]


class SendVarfiyCodeRequest(BaseModel):
    phone_number: PhoneNumber


class ChangePasswordRequest(BaseModel):
    # 手机号首次注册的用户还没有密码，此时不需要旧密码
    old_password: str | None = Field(default=None, min_length=8, max_length=32,
                                     description="已有密码时必填，密码长度8-32位")
    new_password: str = Field(..., min_length=8, max_length=32,
                              description="密码长度8-32位")


class ChangeUsernameRequest(BaseModel):
    new_username: str = Field(..., min_length=3, max_length=20,
                              description="用户名长度3-20位")
