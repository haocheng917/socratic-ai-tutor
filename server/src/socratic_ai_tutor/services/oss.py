import datetime
import logging
from uuid import uuid4

import alibabacloud_oss_v2 as oss
import redis

from socratic_ai_tutor.core.config import settings

logger = logging.getLogger(__name__)

cfg = oss.config.load_default()
cfg.region = settings.OSS_REGION
cfg.credentials_provider = oss.credentials.EnvironmentVariableCredentialsProvider()
client = oss.Client(cfg)

redis_client = redis.Redis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    db=settings.REDIS_DB,
    decode_responses=True,
)


class StorageService:
    @staticmethod
    def upload_image(image_bytes: bytes, image_ext: str):
        try:
            key = f"{uuid4().hex}{image_ext}"
            client.put_object(
                oss.PutObjectRequest(
                    bucket=settings.OSS_BUCKET,
                    key=key,
                    body=image_bytes
                )
            )
            return key
        except Exception as e:
            raise RuntimeError(f"上传失败: {e}") from e

    @staticmethod
    def create_presign(key: str):
        try:
            presign_result = client.presign(
                oss.GetObjectRequest(bucket=settings.OSS_BUCKET, key=key),
                expires=datetime.timedelta(seconds=settings.OSS_EXPIRE_SECONDS)
            )
            return presign_result.url
        except Exception as e:
            raise RuntimeError(f"签名失败: {e}") from e

    @staticmethod
    def get_cached_url(key: str):
        cache_key = f"oss_url:{key}"

        try:
            cached_url = redis_client.get(cache_key)
            if cached_url:
                return cached_url
        except Exception:
            logger.warning("Redis 读取失败，降级为直接生成签名 URL", exc_info=True)

        fresh_url = StorageService.create_presign(key)

        if fresh_url:
            try:
                redis_client.set(cache_key, fresh_url, ex=settings.REDIS_TTL_SECONDS)
            except Exception:
                logger.warning("Redis 写入失败", exc_info=True)

        return fresh_url
