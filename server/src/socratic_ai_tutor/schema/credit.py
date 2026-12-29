from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CreditTransactionOut(BaseModel):
    id: int
    amount: int
    type: str
    description: str | None = None
    conversation_id: int | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CreditTransactionList(BaseModel):
    transactions: list[CreditTransactionOut]
    total: int
    page: int
    page_size: int
    has_more: bool
