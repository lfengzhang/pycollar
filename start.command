#!/bin/bash
# macOS 一键启动：后端 :8000 + 前端 :5173。双击运行，或在终端执行 ./start.command
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
BACKEND_PORT=8000
FRONTEND_PORT=5173
RUN_DIR="$ROOT/.venv/run"
PY="$ROOT/.venv/bin/python"

say() { printf '%s\n' "$*"; }
fail() { printf '错误：%s\n' "$*" >&2; exit 1; }

command -v npm >/dev/null 2>&1 || fail "未找到 npm，请先安装 Node.js 22 或更高版本"

find_python() {
    for candidate in python3.13 python3.12 python3.11 python3; do
        if command -v "$candidate" >/dev/null 2>&1 \
            && "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
            printf '%s' "$candidate"
            return 0
        fi
    done
    return 1
}

if [ ! -x "$PY" ]; then
    BASE_PY="$(find_python)" || fail "未找到 Python 3.11+，请先安装 Python 3.12 或更高版本"
    say "使用 $("$BASE_PY" -V 2>&1) 创建 Python 虚拟环境 .venv ..."
    "$BASE_PY" -m venv "$ROOT/.venv"
fi
"$PY" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' \
    || fail "现有 .venv 的 Python 版本过低，请删除 .venv 后重新运行"

if ! "$PY" -c "import backtrader, fastapi, uvicorn, tqsdk, opentdx" >/dev/null 2>&1; then
    say "安装后端依赖（首次运行可能需要几分钟）..."
    if ! "$PY" -m pip --version >/dev/null 2>&1; then
        "$PY" -m ensurepip --upgrade >/dev/null 2>&1 \
            || fail "虚拟环境缺少 pip，请删除 .venv 后重新运行"
    fi
    "$PY" -m pip install --upgrade pip
    if [ -f "$ROOT/requirements-mac.txt" ]; then
        "$PY" -m pip install -r "$ROOT/requirements-mac.txt"
    else
        "$PY" -m pip install -r "$ROOT/requirements.txt"
    fi
fi

if [ ! -f "$ROOT/.env" ] && [ -f "$ROOT/.env.example" ]; then
    cp "$ROOT/.env.example" "$ROOT/.env"
    say "已从 .env.example 创建 .env；如需天勤或金十行情，请填写对应配置。"
fi

if [ ! -x "$ROOT/web/node_modules/.bin/vite" ]; then
    say "安装前端依赖..."
    (cd "$ROOT/web" && npm install)
fi

mkdir -p "$RUN_DIR"

backend_ready() { curl -fsS "http://127.0.0.1:${BACKEND_PORT}/openapi.json" >/dev/null 2>&1; }
frontend_ready() { curl -fsS "http://127.0.0.1:${FRONTEND_PORT}/" >/dev/null 2>&1; }

if backend_ready; then
    say "后端已在运行：http://127.0.0.1:${BACKEND_PORT}"
else
    say "启动后端..."
    ( CDPATH= cd "$ROOT" && exec nohup "$PY" -m uvicorn server.main:app --host 127.0.0.1 --port "$BACKEND_PORT" </dev/null > "$RUN_DIR/backend.log" 2>&1 ) &
    echo $! > "$RUN_DIR/backend.pid"
fi

if frontend_ready; then
    say "前端已在运行：http://127.0.0.1:${FRONTEND_PORT}"
else
    say "启动前端..."
    ( CDPATH= cd "$ROOT/web" && exec nohup ./node_modules/.bin/vite --host 127.0.0.1 --port "$FRONTEND_PORT" --strictPort </dev/null > "$RUN_DIR/frontend.log" 2>&1 ) &
    echo $! > "$RUN_DIR/frontend.pid"
fi

for _ in $(seq 1 40); do
    if backend_ready && frontend_ready; then break; fi
    sleep 1
done

if ! backend_ready; then
    say "后端启动失败，最近日志："
    tail -n 20 "$RUN_DIR/backend.log" 2>/dev/null || true
    exit 1
fi
if ! frontend_ready; then
    say "前端启动失败，最近日志："
    tail -n 20 "$RUN_DIR/frontend.log" 2>/dev/null || true
    exit 1
fi

if [ "${NO_BROWSER:-0}" != "1" ]; then
    open "http://127.0.0.1:${FRONTEND_PORT}"
fi

say ""
say "已启动：前端 http://127.0.0.1:${FRONTEND_PORT}  后端 http://127.0.0.1:${BACKEND_PORT}"
say "日志：$RUN_DIR/backend.log / frontend.log"
say "停止：kill \$(cat \"$RUN_DIR/backend.pid\" \"$RUN_DIR/frontend.pid\" 2>/dev/null)"
