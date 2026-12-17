import logging

from alibabacloud_dypnsapi20170525 import models as dypnsapi_20170525_models
from alibabacloud_dypnsapi20170525.client import Client as Dypnsapi20170525Client
from alibabacloud_tea_openapi import models as open_api_models
from fastapi import HTTPException

from socratic_ai_tutor.core.config import settings
from socratic_ai_tutor.schema.auth import CodePurpose

logger = logging.getLogger(__name__)

client = Dypnsapi20170525Client(open_api_models.Config(
    access_key_id=settings.SMS_ACCESS_KEY_ID,
    access_key_secret=settings.SMS_ACCESS_KEY_SECRET,
    endpoint='dypnsapi.aliyuncs.com'
))


async def send_verify_code(
    phone_number: str,
    purpose: CodePurpose = CodePurpose.LOGIN
) -> None:
    send_sms_verify_code_request = dypnsapi_20170525_models.SendSmsVerifyCodeRequest(
        phone_number=phone_number,
        sign_name='恒创联众',  # 从控制台获取系统赠送的签名名称，不支持自定义创建
        template_code=(
            '100001' if purpose == CodePurpose.LOGIN else '100003'
        ),  # 从控制台获取系统赠送的验证码模板编号，不支持自定义创建
        #    scheme_name='your_value',
        template_param='{"code":"##code##","min":"5"}',
        interval=60,
        valid_time=300,
        return_verify_code=False,
        code_type=1,
    )
    try:
        res = await client.send_sms_verify_code_async(send_sms_verify_code_request)
        logger.debug("短信发送结果: %s", res)
    except Exception as error:
        logger.exception("短信发送失败")
        raise HTTPException(
            status_code=502,
            detail="短信发送失败，请稍后重试",
        ) from error


async def check_verify_code(phone_number: str, verify_code: str):
    check_sms_verify_code_request = dypnsapi_20170525_models.CheckSmsVerifyCodeRequest(
        phone_number=phone_number,
        verify_code=verify_code  # type: ignore
    )
    try:
        response = await client.check_sms_verify_code_async(check_sms_verify_code_request)
    except Exception as error:
        logger.exception("短信验证码校验失败")
        raise HTTPException(
            status_code=502,
            detail="验证码校验失败，请稍后重试",
        ) from error
    return response.body.model.verify_result == 'PASS'
