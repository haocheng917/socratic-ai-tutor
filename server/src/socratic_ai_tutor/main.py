import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from socratic_ai_tutor.api import admin, auth, conversation, knowledge_gap, membership, student, tutor, upload
from socratic_ai_tutor.core.config import settings
from socratic_ai_tutor.core.database import engine
from socratic_ai_tutor.models import Base

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 生产环境只走 alembic 迁移；test/开发环境在基线迁移补齐前仍自动建表
    if settings.APP_ENV != "production":
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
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
app.include_router(membership.router)
app.include_router(knowledge_gap.router)
app.include_router(admin.router)
app.include_router(conversation.router)
app.include_router(student.router)

@app.get('/')
def root():
    return {"root"}
