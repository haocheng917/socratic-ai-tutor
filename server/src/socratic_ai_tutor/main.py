import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from socratic_ai_tutor.api import admin, auth, conversation, credit, knowledge_point, membership, mistake, order, student, tutor, upload
from socratic_ai_tutor.core.config import settings
from socratic_ai_tutor.core.database import engine
from socratic_ai_tutor.models import Base

logger = logging.getLogger(__name__)

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
# 第三方库的 INFO 日志太吵，只保留警告以上
for _noisy in ("httpx", "httpcore", "openai"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 生产环境只走 alembic 迁移；test/开发环境在基线迁移补齐前仍自动建表
    if settings.APP_ENV != "production":
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            # 开发/测试环境不经过 alembic，create_all 也不会建扩展；
            # 知识点模糊搜索依赖 pg_trgm（生产环境由 alembic 迁移创建）
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
            # create_all 只会创建缺失的表，不会给已有表补列；
            # 这里补上后来新增的 mistakes.message_id，让开发/测试库重启后即可生效
            # （生产环境仍由 alembic 迁移负责）
            await conn.execute(text(
                "ALTER TABLE mistakes ADD COLUMN IF NOT EXISTS message_id INTEGER "
                "REFERENCES messages(id)"
            ))
    else:
        logger.info("APP_ENV=production，跳过自动建表，请使用 alembic 迁移")
    if settings.TEST_VERIFY_CODE:
        logger.warning(
            "TEST_VERIFY_CODE 已启用，任意手机号可用该验证码登录；"
            "生产环境请将 TEST_VERIFY_CODE 设为空字符串"
        )
    yield
    await engine.dispose()

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    # 接口使用 Authorization 头而非 Cookie，不需要携带凭据；
    # 同时避免 allow_origins=["*"] + allow_credentials=True 的非法组合
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tutor.router)
app.include_router(upload.router)
app.include_router(auth.router)
app.include_router(credit.router)
app.include_router(membership.router)
app.include_router(order.router)
app.include_router(admin.router)
app.include_router(conversation.router)
app.include_router(student.router)
app.include_router(knowledge_point.router)
app.include_router(mistake.router)


@app.get('/')
def root():
    return {"root"}
