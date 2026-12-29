from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.core.database import get_db
from socratic_ai_tutor.core.security import get_current_user
from socratic_ai_tutor.models import User
from socratic_ai_tutor.schema.auth import (
    ChangePasswordRequest,
    ChangeUsernameRequest,
    ResetPasswordRequest,
    SendVerifyCodeRequest,
    UserLoginByPassword,
    UserLoginByPhone,
    UserMe,
)
from socratic_ai_tutor.services import aliyun_sms, auth
from socratic_ai_tutor.services.credit import get_credits
from socratic_ai_tutor.services.membership import get_effective_membership

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/password-login")
async def login_by_password(data: UserLoginByPassword, db: AsyncSession = Depends(get_db)):
    try:
        return await auth.login(data.identifier, data.password, db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/phone-login")
async def login_by_phone(data: UserLoginByPhone, db: AsyncSession = Depends(get_db)):
    try:
        return await auth.login_or_register_by_phone(data.phone_number, data.verify_code, db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.get('/me', response_model=UserMe)
async def get_me(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    credits = await get_credits(user, db)
    # 会员每日赠送积分会修改 user，需要显式提交
    await db.commit()
    return {
        "id": user.id,
        "phone_number": user.phone_number,
        "username": user.username,
        "has_password": user.password is not None,
        "effective_membership": get_effective_membership(user),
        "membership_expire_at": user.membership_expire_at,
        "credits": credits,
    }


@router.post('/send-code')
async def send_verify_code(req: SendVerifyCodeRequest):
    await aliyun_sms.send_verify_code(req.phone_number, req.purpose)


@router.post('/reset-password')
async def reset_password(data: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    try:
        await auth.reset_password(data.phone_number, data.verify_code, data.new_password, db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.patch('/password')
async def change_password(
    req: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await auth.change_password(user, req.old_password, req.new_password, db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.patch('/username')
async def change_username(
    req: ChangeUsernameRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await auth.change_username(user, req.new_username, db)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
