from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UserRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=20,
                          description="用户名长度3-20位")
    password: str = Field(..., min_length=8, max_length=32,
                          description="密码长度8-32位")


class UserLogin(BaseModel):
    username: str
    password: str


class UserQuota(BaseModel):
    used: int
    limit: int
    remaining: int
    limit_type: str
    reset_at: datetime | None = None


class UserMe(BaseModel):
    id: int
    username: str
    membership_plan: str
    effective_membership: str
    membership_expire_at: datetime | None
    quota: UserQuota

    model_config = ConfigDict(from_attributes=True)
