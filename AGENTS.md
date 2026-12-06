# AGENTS.md — 项目交接与开发约束

本项目是**单机自用的期货/股票量化回测平台**：FastAPI + Backtrader 后端，React + Vite 前端，SQLite 存储。目标用户是个人研究者，不是多租户或实盘交易系统。

任何 AI 或人类开发者接手时，先读本文件，再按需进入：

- [docs/architecture.md](docs/architecture.md)：分层、模块职责、数据流、扩展点
- [docs/development.md](docs/development.md)：环境、启动、测试、迁移、排障
- [docs/decisions.md](docs/decisions.md)：关键设计取舍、已知非目标、最近重构

## 快速启动

```bash
# macOS（双击 start.command 亦可）
./start.command

# Windows
start.bat

# 手动
.venv/bin/python -m uvicorn server.main:app --host 127.0.0.1 --port 8000
cd web && npm run dev        # http://127.0.0.1:5173
```

依赖安装、`.env` 配置、端口与日志见 [docs/development.md](docs/development.md)。

## 代码地图

| 路径 | 职责 |
|---|---|
| `server/main.py` | FastAPI 装配：异常处理、CORS、挂载 routers |
| `server/routers/` | HTTP 层，按领域拆分（回测、档案、行情、分析、策略工具、模拟、心得、A 级） |
| `server/core/engine.py` | Backtrader 回测流水线（`RunSetup` + 私有阶段方法） |
| `server/core/accounting.py` | 记账模型、权益统计、`build_metrics`、`METRICS_VERSION` |
| `server/core/report_contract.py` | 三套引擎对前端承诺的结果字段 |
| `server/core/data_loader.py` | 行情供应商门面；`tq/gm/tdx_provider` + worker 子进程 |
| `server/core/market_cache.py` | 具体合约行情缓存 + TTL 资源缓存 |
| `server/core/strategy*.py` | Backtrader 策略族；`strategy.py` 保留导出入口 |
| `server/core/keep_simple_*`、`a_grade_*` | 独立事件驱动回测（不走 Backtrader） |
| `web/src/pages/` | 业务页面；`BacktestContext` 承载跨页任务 |
| `web/src/utils/backtestAnalytics.js` | 前端唯一的收益/回撤派生口径 |
| `web/src/utils/strategyManifest.js` | 策略能力分类（双均线/DKX/MA144/仓位控制）唯一清单 |

## 项目约定

- 用户可见文案、错误信息、README 与文档使用中文；代码标识符、日志 key 用英文。
- 保持现有代码风格：Python 4 空格、JSX 2 空格、稀疏注释，只解释不直观的约束。
- 不要顺手改无关模块的格式、依赖版本或目录结构；策略/指标改动必须补测试。
- 历史档案属于用户数据：新口径用 `METRICS_VERSION` 标识，不静默重算旧记录。
- `tools/legacy/` 是归档脚本，不参与运行与测试，不要据此改主流程。

## 必须保持的约束

1. **结果契约**：标准引擎返回 `metrics`，A 级/Keep Simple 返回 `summary`；必填字段见 `report_contract.py`。改字段名会破坏历史档案和前端，先加再迁移。
2. **指标口径**：后端 `accounting.py` 是唯一事实来源；前端只做展示与曲线派生，不要在页面里重算收益/回撤。
3. **预热与可见窗口分离**：指标必须用 `start_date` 之前的数据预热，再截取用户窗口。不要把均线从所选起始日重新起算。
4. **K 线时间语义**：统一北京时间；分钟线按 K 线结束时间判断完成，日线以 15:15 作为保守完成边界。详见 `bar_clock.py`。
5. **策略加载**：策略类在模块导入时固定，修改 `server/core/strategy*.py` 后必须重启后端，不能假设热更新。
6. **行情源平台限制**：掘金（GM）仅 Windows，非 Windows 由 `gm_provider.SUPPORTED` 与前端 `DataProviderSelect` 双重禁用；不要在其他平台强行接入。
7. **单机假设**：无鉴权、CORS 全开、SQLite 单写、批量行情快照在进程内存。不要把它当多实例服务部署；需要对外时先做鉴权、数据库和任务队列改造。
8. **不要提交**：`.env`、`*.db`、`market_cache.sqlite3`、`.venv`、`node_modules`、`dist`、日志。

## 完成前验证

```bash
# 后端（项目根目录）
python -m unittest discover -s tests -v      # 当前 506 个测试

# 前端
cd web
npm test                                     # 当前 166 个纯函数测试
npm run test:ui                              # 当前 4 个组件测试（Vitest + jsdom）
npm run build
npm run lint                                 # 目标 0 error
```

结构性改动（引擎、路由、结果字段、数据源）至少跑上述全部；只改文案或样式可只跑前端 build/lint。

## 常见任务

- **加策略**：在 `server/core/strategy*.py` 定义 `BaseStrategy` 子类 → 在 `strategy.py` 导入/导出 → 前端 `constants/index.js` 注册标签、`strategyManifest.js` 归入能力族，必要时补 `backtestStrategies.js` 参数构造 → 补测试 → 重启后端。`tests/test_strategy_registry.py` 校验前后端策略名一致，`web/tests/strategyManifest.test.js` 校验每个策略恰好归入一个表单族。
- **加接口**：在对应 `server/routers/*.py` 增加路由与 Pydantic 模型；`main.py` 已统一挂载，无需改装配；同步 `web/src` 调用与测试。
- **加行情源**：实现 `fetch_*_data/quote/contracts`，在 `data_loader.fetch_data` 分派，补 `provider_status` 与前端 `DataProviderSelect`，并考虑缓存与子进程隔离。
- **改指标**：改 `accounting.build_metrics` 时同步升级 `METRICS_VERSION`、检查 `report_contract`、确认历史档案兼容策略（旧记录不自动改写）。

## 当前状态（2026-12-06）

- 完成五轮按优先级优化：股票 K 线完成度过滤（15:00 边界）、`init_db` 移入 lifespan、迁移回填逐行容错、A 级默认行情源按平台选择、批量上限常量 `MAX_BATCH_TASKS`、预热窗口纳入 `required_bars`、前端 `equityReturnPct` 统一图表累计收益口径；策略注册去掉静默 `ImportError` 并加前后端一致性测试，旧 `/api/backtest/list` 增加 5000 条上限；补 `bar_clock` / `daily_macd` / `backtest_market` 时间语义测试与前后端批量大小一致性测试，股票取数异常统一为可读 `ValueError`；前端策略能力分类收敛到 `strategyManifest.js`（双均线/DKX/MA144/仓位控制单一清单）并补分区测试；策略默认值集中到 `strategyManifest.STRATEGY_DEFAULT_PARAMS`，表单默认值与构造器回退加一致性测试；报价面板刷新时保留上次快照并标注“更新中/刷新失败”；引入 Vitest + jsdom 组件测试（4 个）与独立 `npm run test:ui`。
- 接口层与引擎已完成一轮重构：`server/main.py` 只做装配，路由按领域拆分；引擎入口拆成 `_setup_run` / `_prepare_market` / `_build_data_feed` / `_build_payload` 等阶段。
- 前端回测页与 A 级页已完成组件拆分；模拟盘页仍是耦合的回放状态机，进一步拆分需先做 reducer 化。
- macOS 可用：`start.command`、`requirements-mac.txt`；掘金在非 Windows 禁用。
- 最近提交：`497419d`、`9668a3c`。
