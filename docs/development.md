# 开发与运行手册

## 1. 已验证环境

| 平台 | Python | Node | 依赖来源 | 状态 |
|---|---|---|---|---|
| Windows x64 | 3.13 | 22+ | `requirements-lock.txt` | 项目原有验证环境 |
| macOS arm64 | 3.12.13 | 26.8.1（22+ 即可） | `requirements-mac.txt` | 2026-12 实测：506 后端测试、166 前端单元测试 + 4 组件测试、build/lint 通过 |

直接依赖固定版本在 `requirements.txt`；`server/requirements.txt` 引用它。掘金 SDK 单独放在 `requirements-gm.txt`，仅 Windows 可装。

## 2. 启动

### macOS

```bash
./start.command          # 双击亦可
NO_BROWSER=1 ./start.command
```

脚本行为：

1. 复用现有 `.venv`，否则用 `python3.13/3.12/3.11` 创建（要求 3.11+）。
2. 缺少依赖时优先安装 `requirements-mac.txt`，并自动处理 venv 缺 pip 的情况。
3. 无 `.env` 时从 `.env.example` 复制。
4. 启动后端 `127.0.0.1:8000`、前端 `127.0.0.1:5173`，等待就绪后打开浏览器；已在运行则复用。
5. 日志与 PID：`.venv/run/backend.log`、`frontend.log`、`*.pid`。

停止：

```bash
kill $(cat .venv/run/backend.pid .venv/run/frontend.pid)
```

### Windows

双击 `start.bat`；命令行支持 `-NoBrowser` 和 `-InstallDependencies`。细节见 README。

### 手动启动

```bash
python -m pip install -r requirements.txt
python -m uvicorn server.main:app --host 127.0.0.1 --port 8000

cd web
npm install
npm run dev
```

Vite 默认把 `/api` 代理到 `http://127.0.0.1:8000`。需要改目标时设置 `API_PROXY_TARGET`；浏览器直连其他后端源时设置 `VITE_API_BASE_URL`（不要带 `/api`）。

## 3. 配置（项目根目录 `.env`）

| 变量 | 用途 |
|---|---|
| `TQ_USERNAME` / `TQ_PASSWORD` | 天勤 TqSdk 免费行情 |
| `GM_TOKEN` | 掘金量化（仅 Windows） |
| `JIN10_MCP_TOKEN` | 金十官方 MCP 新闻/行情 |

`.env` 已被 Git 忽略。配置在下次请求时读取；修改后刷新页面即可看到供应商状态变化。

不配置也能使用：新浪/AkShare 行情、通达信直连、东方财富/Google 新闻的部分来源。

## 4. 测试与检查

```bash
# 后端（项目根目录）
python -m unittest discover -s tests -v

# 前端
cd web
npm test          # node --test，自动枚举 tests/*.test.js（纯函数/数据层）
npm run test:ui   # Vitest + jsdom，运行 tests/components/*.test.jsx
npm run build
npm run lint
```

当前基线：

- 后端 506 个测试。
- 前端 166 个纯函数测试；另有 4 个组件测试（`npm run test:ui`）。
- 组件测试依赖 `vitest`、`jsdom`、`@testing-library/react`，只放在 devDependencies；`npm run test:all` 依次跑两套。
- `npm run lint` 0 error；现有 warning 属于历史 Hook 依赖提示，不要为了消 warning 改动业务逻辑。

结构性改动（引擎、路由、结果字段、行情源）必须全跑；纯样式可只跑 `build`/`lint`。

## 5. 数据库与迁移

```bash
python migrate_db.py --check    # 查看版本
python migrate_db.py            # 备份到 .venv/backups/ 后增量迁移
```

- 主库：`server/quant.db`（回测档案、模拟记录、心得）。
- 行情缓存：`server/market_cache.sqlite3`（具体合约已完成 K 线）。
- 两者都被 Git 忽略；服务启动会自动执行必要迁移。
- 数据库版本高于程序支持版本时会拒绝启动，避免旧程序写坏新数据。

## 6. 依赖更新

```bash
# 更新直接依赖后
python -m pip install -r requirements.txt
python -m unittest discover -s tests

# 重新生成 macOS 完整快照（在 macOS 测试通过后）
uv pip freeze --python .venv/bin/python > /tmp/freeze.txt
# 人工加文件头后写入 requirements-mac.txt，并运行测试

# Windows 快照按原流程更新 requirements-lock.txt（Windows x64、CPython 3.13）
```

依赖健康检查：`python -m pip check` 或 `uv pip check`。

## 7. 常见问题

| 现象 | 原因与处理 |
|---|---|
| 掘金选项被禁用/提示“仅 Windows” | 预期行为。GM SDK 没有 macOS 包，且需要 Windows 终端；改用天勤、通达信或新浪 |
| 天勤提示“账号尚未配置” | 在 `.env` 填 `TQ_USERNAME` / `TQ_PASSWORD`，刷新页面 |
| 回测报“历史不足” | 免费滚动窗口或合约上市时间不足；缩短区间、换供应商或换合约 |
| 回测报“数据获取失败” | 查看 `.venv/run/backend.log`；确认网络与供应商状态 |
| 修改策略代码后行为没变 | 策略类在导入时固定，重启后端 |
| 端口 8000/5173 被占用 | 先停止旧进程；启动脚本会复用已就绪的同项目服务 |
| 前端 404/接口跨域 | 确认 Vite 代理目标或 `VITE_API_BASE_URL`；生产静态部署需反代 `/api` |
| macOS 首次运行被拦截 | 系统设置 → 隐私与安全性 → 仍要打开；或终端执行 `./start.command` |

## 8. 仓库卫生

- 不提交：`.env`、`*.db`、`*.sqlite3`、`.venv`、`node_modules`、`dist`、日志。
- `tools/legacy/` 是归档排查脚本，不参与运行与测试；不要据此改主流程。
- 数据库里的历史记录属于用户数据，测试不得读写真实库。
