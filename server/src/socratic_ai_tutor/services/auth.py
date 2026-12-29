from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.core.config import settings
from socratic_ai_tutor.core.security import (
    create_access_token,
    get_password_hash,
    verify_password,
)
from socratic_ai_tutor.models import CreditTransactionType, User
from socratic_ai_tutor.repository.credit_transaction import CreditTransactionRepository
from socratic_ai_tutor.repository.user import UserRepository
from socratic_ai_tutor.services import aliyun_sms


async def check_verify_code(phone_number: str, verify_code: str) -> None:
    """校验短信验证码；TEST_VERIFY_CODE 留空时不再接受万能验证码。"""
    test_code = settings.TEST_VERIFY_CODE
    if test_code and verify_code == test_code:
        return
    if not await aliyun_sms.check_verify_code(phone_number, verify_code):
        raise ValueError("验证码错误")


async def login(identifier: str, password: str, db: AsyncSession):
    user = await UserRepository.get_user_by_name(db, identifier)

    if not user:
        user = await UserRepository.get_user_by_phone_number(db, identifier)

    if not user or user.password is None or not verify_password(password, user.password):
        raise ValueError("用户名或密码错误")

    return create_access_token(user.id)


async def login_or_register_by_phone(phone_number: str, verify_code: str, db: AsyncSession):
    await check_verify_code(phone_number, verify_code)
    user = await UserRepository.get_user_by_phone_number(db, phone_number)
    if user is None:
        user = await UserRepository.create_user(db, phone_number=phone_number)
        await CreditTransactionRepository.create(
            db,
            user_id=user.id,
            amount=user.credits,
            type=CreditTransactionType.REGISTER,
            description='注册赠送积分',
        )
        await db.commit()

    need_password_setup = (user.password is None)
    need_username_setup = (user.username is None)

    return {'access_token': create_access_token(user.id), 'need_password_setup': need_password_setup, 'need_username_setup': need_username_setup}


async def reset_password(phone_number: str, verify_code: str, new_password: str, db: AsyncSession):
    await check_verify_code(phone_number, verify_code)
    user = await UserRepository.get_user_by_phone_number(db, phone_number)
    if user is None:
        raise ValueError('该手机号尚未注册')

    user.password = get_password_hash(new_password)
    await db.commit()


async def change_password(
    user: User,
    old_password: str | None,
    new_password: str,
    db: AsyncSession
):
    if user.password is not None:
        if not old_password or not verify_password(old_password, user.password):
            raise ValueError("密码错误")

    user.password = get_password_hash(new_password)
    await db.commit()


async def change_username(
    user: User,
    new_username: str,
    db: AsyncSession
):
    if await UserRepository.get_user_by_name(db, new_username):
        raise ValueError("用户名已被使用")
    user.username = new_username
    await db.commit()
