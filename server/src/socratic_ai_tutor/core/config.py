from decimal import Decimal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"

    # OSS
    OSS_REGION: str
    OSS_BUCKET: str

    # Tutor AI
    TUTOR_API_KEY: str
    TUTOR_BASE_URL: str
    TUTOR_MODEL: str
    MAX_TOOL_ROUNDS: int = 50
    # 流式响应两次 chunk 之间的最长等待（秒），超时会抛错而不是一直挂着
    LLM_TIMEOUT: float = 180.0

    # TTS
    TTS_API_KEY: str
    TTS_WORKSPACE: str
    TTS_MODEL: str
    TTS_VOICE: str

    # Database
    DATABASE_URL: str
    DATABASE_ECHO: bool = False

    # Security
    SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_DAYS: int = 7

    # CORS：多个来源用逗号分隔；生产环境不要使用 "*"
    CORS_ORIGINS: str = "*"

    # 测试用万能验证码，生产环境务必留空
    TEST_VERIFY_CODE: str = "9853"

    # SMS
    SMS_ACCESS_KEY_ID: str
    SMS_ACCESS_KEY_SECRET: str

    # OSS expiration
    OSS_EXPIRE_DAYS: int = 7

    # Redis
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0

    # 上传限制（字节）
    MAX_UPLOAD_BYTES: int = 5 * 1024 * 1024

    # Credits
    CREDIT_MARKUP_RATE: Decimal = Decimal("3")
    # 1 元人民币兑换 1000 积分
    CREDIT_EXCHANGE_RATE: int = 1000

    @property
    def OSS_EXPIRE_SECONDS(self) -> int:
        return self.OSS_EXPIRE_DAYS * 86400

    @property
    def REDIS_TTL_SECONDS(self) -> int:
        return self.OSS_EXPIRE_SECONDS - 3600

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


settings = Settings()  # type: ignore
