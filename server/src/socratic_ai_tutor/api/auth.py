from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.core.security import get_current_user
from socratic_ai_tutor.core.database import get_db
from socratic_ai_tutor.models import User
from socratic_ai_tutor.schema.auth import *
from socratic_ai_tutor.services import aliyun_sms
from ..services import auth
from ..services.membership import get_conversation_quota, get_effective_membership


router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/password-login")
async def login_by_password(data: UserLoginByPassword, db: AsyncSession = Depends(get_db)):
    try:
        return await auth.login(data.identifier, data.password, db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/phone-login")
async def login_by_phone(data: UserLoginByPhone, db: AsyncSession = Depends(get_db)):
    try:
        return await auth.login_or_register_by_phone(data.phone_number, data.varify_code, db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get('/me', response_model=UserMe)
async def get_me(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "phone_number": user.phone_number,
        "username": user.username,
        "has_password": user.password is not None,
        "membership_plan": user.membership_plan,
        "effective_membership": get_effective_membership(user),
        "membership_expire_at": user.membership_expire_at,
        "quota": get_conversation_quota(user),
    }


@router.post('/send-code')
async def send_varify_code(req: SendVarfiyCodeRequest):
    await aliyun_sms.send_verify_code(req.phone_number, req.purpose)


@router.post('/reset-password')
async def reset_password(data: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    try:
        await auth.reset_password(data.phone_number, data.varify_code, data.new_password, db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.patch('/password')
async def change_password(
    req: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await auth.change_password(user, req.old_password, req.new_password, db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.patch('/username')
async def change_username(
    req: ChangeUsernameRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    return await auth.change_username(user, req.new_username, db)
