# test 环境部署

这套文件只服务 test 环境，`server/.devcontainer/` 保持原样，日常开发不受影响。

前端不在 ECS 上构建：本地 `npm run build` 生成 `dist`，上传到 ECS 后由 nginx 直接提供静态文件。

```
本地: npm run build -> client/dist
          |
          | rsync
          v
ECS: /srv/socratic/test/dist
          |
     web (nginx) --- /api/ ---> app (FastAPI) ---> db / redis
```

## 文件说明

| 文件 | 作用 |
|---|---|
| `server/Dockerfile` | 后端镜像：uv 安装依赖 + 启动 uvicorn |
| `server/.dockerignore` | 防止 `.env`、`.venv` 等被打进镜像 |
| `client/.env.production` | 本地构建时的 API 基地址，同源部署保持 `/api` |
| `client/Dockerfile` | 可选，当前流程不用（留给以后 CI 在容器里构建前端） |
| `deploy/docker-compose.test.yml` | test 的 app/db/redis/web 四个服务 |
| `deploy/nginx/test.conf` | 前端静态文件 + `/api` 反代 + SSE 配置 |
| `deploy/env/test.env.example` | 环境变量模板，真实文件放 `/etc/socratic/test.env` |

## 一次性准备

### 1. 环境变量

```bash
sudo install -d -m 700 /etc/socratic
sudo install -m 600 deploy/env/test.env.example /etc/socratic/test.env
sudoedit /etc/socratic/test.env
```

至少要填：`POSTGRES_*`、`DATABASE_URL`、`SECRET_KEY`、`OSS_*`、`OSS_ACCESS_KEY_*`、`TUTOR_*`、`TTS_*`。

### 2. 静态文件目录

```bash
sudo install -d -o "$USER" -g "$USER" /srv/socratic/test/dist
```

## 本地构建前端

```bash
cd client
npm ci
npm run build
```

产物在 `client/dist`。`VITE_API_BASE_URL=/api` 是相对路径，所以用 IP 还是域名访问都不用重新构建。

上传：

```bash
rsync -avz --delete client/dist/ user@ecs:/srv/socratic/test/dist/
ssh user@ecs 'sudo chmod -R a+rX /srv/socratic/test/dist'
```

`chmod` 是必要的：容器里的 nginx 不是 root，挂载目录要可读、可进入。

如果目录不在默认位置，用 `DIST_DIR` 覆盖：

```bash
DIST_DIR=/data/socratic/test/dist \
  docker compose -f deploy/docker-compose.test.yml up -d
```

## 启动

```bash
# 构建并启动后端（web 只拉 nginx 镜像，不会构建前端）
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

## 日常更新

只改前端：

```bash
cd client && npm run build
rsync -avz --delete client/dist/ user@ecs:/srv/socratic/test/dist/
```

`dist` 是 bind mount，替换完 nginx 立即生效，**不用重启 web 容器**。

只改后端：

```bash
git pull
docker compose -f deploy/docker-compose.test.yml up -d --build
```

前后端一起改时，先传 `dist`，再更新后端，并保证两边来自同一个 commit。

## 数据库

当前 `alembic/versions` 还是空的，所以**应用启动时的 `create_all` 会建表**，第一次启动即可用。

以后加了初始迁移，发布流程改成先迁移再启动：

```bash
docker compose -f deploy/docker-compose.test.yml run --rm app alembic upgrade head
docker compose -f deploy/docker-compose.test.yml up -d
```

## 本地演练

本机也跑一套 test 时，让 `DIST_DIR` 指到本地的 `client/dist`：

```bash
cd client && npm run build && cd ..

cp deploy/env/test.env.example deploy/env/test.env
# 编辑 deploy/env/test.env，填好各项

DIST_DIR="$PWD/client/dist" \
TEST_ENV_FILE="$PWD/deploy/env/test.env" \
HTTP_PORT=8080 \
docker compose -f deploy/docker-compose.test.yml up -d --build
```

`DATABASE_URL` 里的主机名写 `db` 即可，compose 网络内能解析。

注意 `env_file` 是相对 **compose 文件所在目录**（`deploy/`）解析的，所以
`TEST_ENV_FILE` 最好传绝对路径，或者写 `./env/test.env`。

## 更新 / 停止

```bash
# 停止但保留数据
docker compose -f deploy/docker-compose.test.yml down

# 连数据卷一起删（重建 test 库时用，谨慎）
docker compose -f deploy/docker-compose.test.yml down -v
```

## HTTPS

容器里的 nginx 只监听 80。test 如果只用 `http://IP:8080` 已经够用。

以后要上域名 HTTPS，推荐在宿主机用 Caddy/nginx 终止 TLS，再反代到 `127.0.0.1:8080`；
如果 ECS 上本来就有 nginx，也可以那时改成宿主机 nginx 直接托管静态文件。

## 已知待办

- `services/oss.py` 里 Redis 地址还是写死的 `redis:6379/0`，compose 服务名刚好叫 `redis` 所以能跑；后续应改成 `REDIS_URL` 配置。
- 后端还没有 `/healthz`，镜像和 compose 先用 `/` 做健康检查。
- CORS 目前是 `*`；同源部署下不影响 test，前后端分域前要改成白名单。
- `alembic` 还没有基线迁移，见上面“数据库”一节。
