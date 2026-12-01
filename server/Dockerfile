# syntax=docker/dockerfile:1

# test / prod 用镜像。日常开发的 devcontainer 用 .devcontainer/Dockerfile，两者互不影响。
FROM crpi-sfbcoo678cqlnxu1.cn-hangzhou.personal.cr.aliyuncs.com/haocheng917/python:3.15-slim

COPY --from=crpi-sfbcoo678cqlnxu1.cn-hangzhou.personal.cr.aliyuncs.com/haocheng917/uv:latest /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# 先只装依赖，代码改动时这一层可以复用缓存
COPY pyproject.toml uv.lock README.md .python-version ./
RUN uv sync --frozen --no-dev --no-install-project

# 再装项目本身
COPY src ./src
COPY alembic ./alembic
COPY alembic.ini ./
RUN uv sync --frozen --no-dev

# 不用 root 跑服务
RUN useradd --system --uid 10001 --create-home app
USER app

EXPOSE 8000

# 应用迟早会加 /healthz，这里先用已有的 / 做存活检查
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/')"

# --proxy-headers：让 FastAPI 正确识别 nginx 传来的 X-Forwarded-*
# 单 worker 足够 test 使用；SSE 长连接会占住 worker，扩 worker 前先评估连接数
CMD ["uvicorn", "socratic_ai_tutor.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
