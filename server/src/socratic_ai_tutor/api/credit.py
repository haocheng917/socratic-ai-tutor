from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.core.database import get_db
from socratic_ai_tutor.core.security import get_current_user
from socratic_ai_tutor.models import User
from socratic_ai_tutor.schema.credit import CreditTransactionList
from socratic_ai_tutor.services import credit


router = APIRouter(prefix="/credits", tags=["Credits"])


@router.get('/transactions', response_model=CreditTransactionList)
async def get_transactions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await credit.get_transactions(user, db, page, page_size)
