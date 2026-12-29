from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.core.database import get_db
from socratic_ai_tutor.core.security import get_current_admin
from socratic_ai_tutor.models import CreditTransactionType, User
from socratic_ai_tutor.repository.credit_transaction import CreditTransactionRepository
from socratic_ai_tutor.repository.order import OrderRepository
from socratic_ai_tutor.repository.user import UserRepository
from socratic_ai_tutor.services import membership

router = APIRouter(prefix="/membership", tags=["Membership"])


@router.get('/plans')
def get_plans():
    return membership.list_membership_plans()
