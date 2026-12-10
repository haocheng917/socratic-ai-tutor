from alibabacloud_dypnsapi20170525.client import Client as Dypnsapi20170525Client
from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_dypnsapi20170525 import models as dypnsapi_20170525_models
from alibabacloud_tea_util.client import Client as UtilClient
from fastapi import HTTPException


from socratic_ai_tutor.core.config import settings
from socratic_ai_tutor.schema.auth import CodePurpose

client = Dypnsapi20170525Client(open_api_models.Config(
    access_key_id=settings.SMS_ACCESS_KEY_ID,
    access_key_secret=settings.SMS_ACCESS_KEY_SECRET,
    endpoint=f'dypnsapi.aliyuncs.com'
))


async def send_verify_code(
    phone_number: str,
    purpose: CodePurpose = CodePurpose.LOGIN
) -> None:
    send_sms_verify_code_request = dypnsapi_20170525_models.SendSmsVerifyCodeRequest(
        phone_number=phone_number,
        sign_name='恒创联众',  # 从控制台获取系统赠送的签名名称，不支持自定义创建
        template_code=(
            '100001' if purpose == CodePurpose.LOGIN else '100002'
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
        print(res)
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=UtilClient.assert_as_string(error.message)  # type: ignore
        )


async def check_verify_code(phone_number: str, verify_code: str):
    check_sms_verify_code_request = dypnsapi_20170525_models.CheckSmsVerifyCodeRequest(
        phone_number=phone_number,
        verify_code=verify_code  # type: ignore
    )
    response = await client.check_sms_verify_code_async(check_sms_verify_code_request)
    return response.body.model.verify_result == 'PASS'
