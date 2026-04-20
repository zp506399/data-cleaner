# ==================== 阶段1: 构建前端 ====================
FROM node:20-alpine AS frontend-builder

WORKDIR /app/frontend

# 先复制依赖文件，利用 Docker 缓存
COPY frontend/package.json frontend/package-lock.json* ./

# 安装依赖
RUN npm install

# 复制前端源码并构建
COPY frontend/ ./
RUN npm run build

# ==================== 阶段2: 生产镜像 ====================
FROM python:3.12-slim AS production

# 安装 nginx 和 supervisor
RUN apt-get update && \
    apt-get install -y --no-install-recommends nginx supervisor && \
    rm -rf /var/lib/apt/lists/*

# 复制后端依赖并安装
WORKDIR /app/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制后端代码
COPY backend/ ./

# 复制前端构建产物到 nginx 目录
COPY --from=frontend-builder /app/frontend/dist /usr/share/nginx/html

# 复制 nginx 配置
COPY nginx.conf /etc/nginx/conf.d/default.conf

# 删除 nginx 默认配置避免冲突
RUN rm -f /etc/nginx/sites-enabled/default

# 创建数据目录
RUN mkdir -p /app/backend/data/uploads /app/backend/data/exports

# Supervisor 配置 - 同时管理 nginx 和 uvicorn
RUN mkdir -p /var/log/supervisor
COPY <<'EOF' /etc/supervisor/conf.d/app.conf
[supervisord]
nodaemon=true
logfile=/var/log/supervisor/supervisord.log
pidfile=/var/run/supervisord.pid

[program:nginx]
command=nginx -g "daemon off;"
autostart=true
autorestart=true
stdout_logfile=/dev/stdout
stdout_logfile_maxbytes=0
stderr_logfile=/dev/stderr
stderr_logfile_maxbytes=0

[program:uvicorn]
command=uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
directory=/app/backend
autostart=true
autorestart=true
stdout_logfile=/dev/stdout
stdout_logfile_maxbytes=0
stderr_logfile=/dev/stderr
stderr_logfile_maxbytes=0
EOF

# 环境变量
ENV DATABASE_URL=sqlite:///data/datascrub.db \
    CORS_ORIGINS=http://localhost,http://localhost:80

EXPOSE 80

# 数据持久化卷
VOLUME ["/app/backend/data"]

CMD ["/usr/bin/supervisord", "-c", "/etc/supervisor/supervisord.conf"]
