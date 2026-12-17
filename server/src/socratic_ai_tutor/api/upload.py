import logging
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from socratic_ai_tutor.core.config import settings
from socratic_ai_tutor.core.security import get_current_user
from socratic_ai_tutor.models import User
from socratic_ai_tutor.services.oss import StorageService

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post('/upload')
async def upload_image(file: UploadFile,
                       _user: User = Depends(get_current_user)):
    content = await file.read(settings.MAX_UPLOAD_BYTES + 1)
    if len(content) > settings.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="图片过大，请压缩后再上传")

    try:
        img = Image.open(BytesIO(content))

        img_format = img.format

        img.verify()

        if not img_format:
            raise ValueError("未知图片格式")

        ext_map = {"JPEG": ".jpg", "PNG": ".png",
                   "WEBP": ".webp", "GIF": ".gif"}
        real_ext = ext_map.get(img_format)
        if real_ext is None:
            raise ValueError("未知图片格式")
    except (UnidentifiedImageError, ValueError):
        raise HTTPException(400, '不支持的图片格式') from None
    except Exception as e:
        logger.exception("图片解析失败")
        raise HTTPException(400, '图片解析失败，请更换图片重试') from e

    img_key = StorageService.upload_image(content, real_ext)
    return {'key': img_key, 'url': StorageService.get_cached_url(img_key)}
