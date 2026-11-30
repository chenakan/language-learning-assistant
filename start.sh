#!/usr/bin/env bash
# 一键启动：构建判题沙箱镜像 + 启动全部服务
# 用法：bash start.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEPLOY="$ROOT/deploy"

if [ ! -f "$DEPLOY/.env" ]; then
  echo "==> 未找到 deploy/.env，自动从模板复制一份"
  cp "$DEPLOY/.env.example" "$DEPLOY/.env"
fi

echo ""
echo "==> 构建判题沙箱镜像（首次需几分钟）"
docker build -f "$ROOT/core/Dockerfile.judge" -t c-judge:local "$ROOT/core"

echo ""
echo "==> 启动全部服务"
(cd "$DEPLOY" && docker compose up -d)

echo ""
echo "==> 查看服务状态"
(cd "$DEPLOY" && docker compose ps)

echo ""
echo "启动完成。"
echo "  前端：http://localhost:8501"
echo "  Dify：http://localhost:8080"
echo "  判题：http://127.0.0.1:8001/health"
