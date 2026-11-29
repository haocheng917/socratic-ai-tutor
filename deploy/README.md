# test 环境部署

这套文件只服务 test 环境，`server/.devcontainer/` 保持原样，日常开发不受影响。

## 文件说明

| 文件 | 作用 |
|---|---|
| `server/Dockerfile` | 后端镜像：uv 安装依赖 + 启动 uvicorn |
| `server/.dockerignore` | 防止 `.env`、`.venv` 等被打进镜像 |
| `client/Dockerfile` | 前端镜像：Node 构建 `dist`，再交给 nginx |
| `client/.env.production` | 构建时的 API 基地址，同源部署保持 `/api` |
| `deploy/docker-compose.test.yml` | test 的 app/db/redis/web 四个服务 |
| `deploy/nginx/test.conf` | 前端静态文件 + `/api` 反代 + SSE 配置 |
| `deploy/env/test.env.example` | 环境变量模板，真实文件放 `/etc/socratic/test.env` |

## 一次性准备

```bash
sudo install -d -m 700 /etc/socratic
sudo install -m 600 deploy/env/test.env.example /etc/socratic/test.env
sudoedit /etc/socratic/test.env
```

至少要填：`POSTGRES_*`、`DATABASE_URL`、`SECRET_KEY`、`OSS_*`、`OSS_ACCESS_KEY_*`、`TUTOR_*`、`TTS_*`。

## 启动

```bash
# 构建并启动（第一次或代码更新后都加 --build）
docker compose -f deploy/docker-compose.test.yml up -d --build

# 看状态和日志
docker compose -f deploy/docker-compose.test.yml ps
docker compose -f deploy/docker-compose.test.yml logs -f app

# 访问
curl http://127.0.0.1:8080/
```

默认宿主机端口是 8080，可以通过环境变量改：

```bash
HTTP_PORT=9090 docker compose -f deploy/docker-compose.test.yml up -d
```

## 数据库

当前 `alembic/versions` 还是空的，所以**应用启动时的 `create_all` 会建表**，第一次启动即可用。

以后加了初始迁移，发布流程改成先迁移再启动：

```bash
docker compose -f deploy/docker-compose.test.yml run --rm app alembic upgrade head
docker compose -f deploy/docker-compose.test.yml up -d
```

## 本地演练

不想连服务器时，可以只在本机跑整套 test：

```bash
cp deploy/env/test.env.example deploy/env/test.env
# 编辑 deploy/env/test.env，填好各项

TEST_ENV_FILE="$PWD/deploy/env/test.env" \
HTTP_PORT=8080 \
docker compose -f deploy/docker-compose.test.yml up -d --build
```

`DATABASE_URL` 里的主机名写 `db` 即可，compose 网络内能解析。

注意 `env_file` 是相对 **compose 文件所在目录**（`deploy/`）解析的，所以
`TEST_ENV_FILE` 最好传绝对路径，或者写 `./env/test.env`。

## 更新 / 停止

```bash
# 更新代码
git pull
docker compose -f deploy/docker-compose.test.yml up -d --build

# 停止但保留数据
docker compose -f deploy/docker-compose.test.yml down

# 连数据卷一起删（重建 test 库时用，谨慎）
docker compose -f deploy/docker-compose.test.yml down -v
```

## HTTPS

容器里的 nginx 只监听 80。test 域名建议在宿主机用 Caddy/nginx 终止 TLS，再反代到 `127.0.0.1:8080`；也可以以后把证书挂进 `web` 服务。

## 已知待办

- `services/oss.py` 里 Redis 地址还是写死的 `redis:6379/0`，compose 服务名刚好叫 `redis` 所以能跑；后续应改成 `REDIS_URL` 配置。
- 后端还没有 `/healthz`，镜像和 compose 先用 `/` 做健康检查。
- CORS 目前是 `*`；同源部署下不影响 test，前后端分域前要改成白名单。
- `alembic` 还没有基线迁移，见上面“数据库”一节。
