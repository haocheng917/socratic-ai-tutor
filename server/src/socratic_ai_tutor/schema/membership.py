from pydantic import BaseModel


class CreateMembershipOrderRequest(BaseModel):
    plan: str


class CreateCreditsOrderRequest(BaseModel):
    credits: int
