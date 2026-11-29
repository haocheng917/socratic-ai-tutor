# syntax=docker/dockerfile:1

# 构建前端静态文件。Vite 的 VITE_* 是构建时固化的，所以环境差异要在 build args 里给。
FROM node:24-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# 同源部署：nginx 把 /api 转发给后端，见 deploy/nginx/test.conf
ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

RUN npm run build

# 只把 dist 带进运行镜像；nginx 配置由 compose 挂载 deploy/nginx/test.conf
FROM nginx:stable-alpine AS runtime

COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80
