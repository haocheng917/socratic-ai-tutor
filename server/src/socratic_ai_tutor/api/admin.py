from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.core.database import get_db
from socratic_ai_tutor.core.security import get_current_admin
from socratic_ai_tutor.models import User
from socratic_ai_tutor.services import admin

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get('/conversations')
async def get_conversations(
        page: int = Query(1, ge=1),
        page_size: int = Query(20, ge=1, le=100),
        user: User = Depends(get_current_admin),
        db: AsyncSession = Depends(get_db)):
    return await admin.get_conversations(page, page_size, db)
