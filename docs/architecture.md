# 架构说明

## 1. 系统边界

单进程本地应用：浏览器 → Vite（开发代理 `/api`）→ FastAPI → 本地 SQLite + 第三方行情接口。没有消息队列、鉴权或分布式缓存。

```mermaid
flowchart TB
    subgraph UI["web/src (React 18 + Vite)"]
        pages[pages: 回测 / 明日策略 / 扫描 / A级 / 历史 / 对比 / 模拟 / 新闻 / 心得 / 日志 / 辅助]
        ctx[BacktestContext / ThemeContext]
        utils[backtestAnalytics / 指标与请求工具]
    end
    subgraph API["server (FastAPI)"]
        main[main.py 装配]
        routers[routers/* 领域路由]
    end
    subgraph CORE["server/core 领域层"]
        engine[engine.py Backtrader 流水线]
        metrics[accounting.py 记账与指标]
        contract[report_contract.py 结果契约]
        strategies[strategy*.py 策略族]
        event[keep_simple_* / a_grade_* 事件驱动引擎]
        data[data_loader + providers + market_cache]
        analysis[candle_compare / cross_probability / optimizer]
    end
    subgraph STORE["本地存储"]
        db[(server/quant.db)]
        cache[(server/market_cache.sqlite3)]
    end
    UI --> API --> CORE
    core --> db
    data --> cache
```

## 2. 后端分层

### 2.1 接口层

`server/main.py` 只负责：创建 `FastAPI`、注册全局异常处理、CORS、挂载 routers；数据库初始化放在 `lifespan` 启动阶段。所有路由按领域拆分：

| 模块 | 主要职责 |
|---|---|
| `routers/backtest.py` | 单次回测、批量回测（NDJSON 流，单请求最多 4 条）、批量行情预热注册 |
| `routers/archive.py` | 保存、列表、分页历史、归档聚合、详情、删除 |
| `routers/market.py` | 供应商状态、合约、基本面、品种目录、最新报价、商品行情 |
| `routers/analysis.py` | K 线相似对比、均线穿越概率 |
| `routers/strategy_tools.py` | 策略源码、批量分析、明日策略详情、信号扫描 |
| `routers/simulation.py` | 模拟回放行情、模拟记录 CRUD（`revision` 乐观锁，冲突 409） |
| `routers/notes.py` | 回测心得 |
| `routers/news.py` | 近期消息、金十 MCP 状态 |
| `routers/a_grade.py` | A 级回测、Keep Simple v2.0 |

`server/routers/__init__.py` 把 `server/` 加入 `sys.path`，使 `from core...` 在 `server.routers.x` 与 `routers.x` 两种导入方式下都成立。这是为兼容脚本式启动保留的折中，不是标准包结构。

### 2.2 回测引擎（Backtrader）

`server/core/engine.py` 的 `BacktestEngine.run()` 是编排流程，阶段方法各自负责一件事：

1. `_setup_run`：解析具体合约时间窗、校验资金/日期、解析策略类、合并参数、校验执行选项，返回 `RunSetup`（`TypedDict`）。
2. Broker：普通回测用 `SignalDelayBroker`（开平仓 K 线延迟），扫描用 `ScanBroker`。
3. `configure_accounting`：期货/股票记账模型、手续费、滑点、保证金。
4. `_prepare_market`：按周期固定天数（日线 432 天、其他 150 天、周线×7）向前预热，并按 `slow_period` 与策略 `required_bars` 扩展；`required_bars` 同时用于最小根数校验，返回最终行情与可见窗口信息。
5. `_build_data_feed`：预计算图表均线，包装为 `StrategyData` / `DailyMACDStrategyData`。
6. `make_logging_strategy`：运行时生成策略子类，注入日志与成交历史，不改策略源码。
7. 分析器：`AccountEquity`（逐 K 实际权益）+ `TradeAnalyzer`。
8. `cerebro.run`。
9. `_visible_index` / `_data_info`：把结果限制在用户请求的日期范围。
10. 分支：扫描走 `_scan_payload`；仅持仓走 position payload。
11. `result_window`：再次裁剪 logs/trades/equity，防止窗口泄漏。
12. `build_kline_payload`：K 线、信号、指标副图。
13. `_build_payload` + `accounting.build_metrics`：交易统计、权益指标、结果组装。
14. `clean_data` → `validate_standard_result`：清理 NaN/numpy 类型并校验结果契约。

**执行延迟语义**：默认 0 = 收盘确认信号，下一根开盘成交；1 同样为下一根；2 为第二根。反手取开平仓较大值；止盈止损按触价规则。回测末尾强制平仓不受延迟限制（`analyze_detail` 会关闭自动平仓）。

### 2.3 策略体系

- 基类 `strategy_base.BaseStrategy`：日志、订单回调、`pre_next()` 起始日过滤与末尾平仓。
- 策略族：双均线、20/144、DKX、RR3、点数平仓、分批止盈、融合 S1/S2 等，分布在 `strategy.py`、`strategy_dkx.py`、`strategy_rr3.py`、`ma5_55_cross.py`、`ma20_60_cross.py`、`fusion_strategies.py`。
- 策略可声明元信息：`required_bars(params)`、`validate_params`、`intrabar_breakeven`，引擎据此扩展预热长度并做最小根数校验。
- 策略通过 `strategy.py` 的导出被按名称反射加载；修改代码需重启服务。

### 2.4 记账、指标与契约

`accounting.py`：

- 期货：开仓均价冻结保证金，K 线盯市结算；股票：按手数乘数、全额资金。
- 手续费默认成交名义金额 0.01%/边，可加每手固定费与滑点。
- `AccountEquity` 记录每根 K 线的真实账户权益（不是复利 TimeReturn）。
- 最大回撤按收盘权益；夏普用窗口内账户收益，分钟线按日聚合，日线年化 252、周线 52，无风险利率 0。
- 单手指标按“每手净利 / 开仓保证金（期货）或名义金额（股票）”，不是账户收益率。
- `METRICS_VERSION = 4`；新口径不自动改写旧档案。

`report_contract.py` 定义三类结果的最小字段：

- 标准引擎：`status, strategy_info, execution_info, data_info, position_state, equity_curve, kline_data, trades, metrics, logs`，以及 `metrics` 的必填键。
- A 级 / Keep Simple：`symbol, params, data_info, summary, trades, equity_curve`，`summary` 至少包含 `wins/losses/win_rate_pct`。

## 3. 事件驱动引擎（A 级 / Keep Simple）

这两套逻辑不走 Backtrader，因为需要日线 + 60 分钟双轨、逐 bar 的 no-lookahead 检查与 R 管理：

- `keep_simple_rules.py`：交易日历、交易时段、C1–C6 门槛与红线评估。
- `keep_simple_replay.py`：持仓状态机、开仓/加仓/季度止损管理、成交与结算记录。
- `keep_simple_v2.py`：加权指数 + 具体合约双轨指标、按交易时段聚合、R 指标。
- `keep_simple_v2_report.py`：加载双轨行情、组织报告与图表。
- `a_grade_backtest.py`：独立实现的六点门槛回测与成交撮合（开盘优先、跳空按开盘价）。
- `a_grade_report.py`：R 口径汇总、期末持仓估值、权益曲线。

结果以 R 为中心，不使用账户 `metrics`；不要强行把两套口径合并成同一个 `metrics` 字段。

## 4. 行情数据层

`data_loader.fetch_data()` 是统一门面，按 `data_provider` 分派：

| 供应商 | 市场 | 说明 |
|---|---|---|
| `akshare` | 期货 + 股票 | 新浪期货、东方财富/新浪股票；期货支持主连与具体合约，加权不可确认 |
| `tqsdk` | 期货 | 免费滚动序列，单次最多 10000 根；需要账号 |
| `tdx` | 期货 | `opentdx` 直连，免登录；单次最多 29400 根 |
| `gm` | 期货 + 股票 | **仅 Windows**；需要掘金终端与 Token |

关键横切模块：

- `market_cache.py`：只缓存具体合约的已完成 K 线到 `server/market_cache.sqlite3`；另有 TTL 资源缓存（品种、合约、基本面），失败时优先返回上次成功值。
- `bar_clock.py`：北京时间、K 线结束时间、交易日、日线 15:15 完成边界（股票 15:00）。
- `data_loader.completed_bars`：股票日/周/月线与分钟线都会按完成时间过滤，运行中的当日 K 线不会进入回测；期货路径在各自 provider 与缓存层做同样过滤。
- `synthetic_hour.py`：按真实交易时段用 5 分钟线合成 60 分钟线。
- `daily_macd.py`：日线 MACD 与 60 分钟 K 线的完成时间对齐。
- `market_worker.py`：把 tqsdk/掘金放进子进程，用逐行 JSON 协议通信；一个列表请求内复用连接，16 次后重启以释放订阅。
- `batch_market.py`：同一批量回测按合约/来源/周期/日期复用内存行情快照。
- `optimizer.py`：默认关闭；开启后前约 70% 日期选参、后 30% 验证，全区间仍报告原参数。

## 5. 前端结构

- React 18 + Vite 5 + Ant Design 5 + ECharts；路由懒加载，`MainLayout` 常驻。
- **模拟盘特殊**：`/simulated-market` 路由元素为空；首次进入后 `MainLayout` 常驻挂载 `SimulatedMarketPage`，用 `active` 控制显示，之后切换页面不丢回放状态。
- 报价面板：自动/手动刷新期间保留上一次成功快照并保留其时间戳，标签显示“更新中”或“刷新失败”，不把旧价标成最新价。
- `BacktestContext`：批量任务、进度、配置与结果跨页保留；刷新后从浏览器本地进度恢复。
- 指标单一来源：`utils/backtestAnalytics.js` 提供 `accountReturn`、`equityReturnPct`、`equityDrawdownSeries` 等；`contractEstimate.js` 继续提供保证金/手数估算，并 re-export `accountReturn` 兼容旧调用。
- 策略能力单一来源：`utils/strategyManifest.js` 集中声明双均线/DKX/MA144/融合/仓位控制等能力族，`StrategyConfigFields` 与 `backtestStrategies` 都从它派生。
- 策略默认值单一来源：同一清单的 `STRATEGY_DEFAULT_PARAMS` 提供表单初值与构造器回退，`tests/strategyDefaults.test.js` 校验两者一致且不产生 NaN。
- 组件测试：`web/tests/components/` 用 Vitest + jsdom 渲染真实组件（报价面板、指标面板），与 `node --test` 的纯函数测试分开运行。
- API：`utils/api.js` 同源 `/api`；Vite 代理到后端，可用 `API_PROXY_TARGET` / `VITE_API_BASE_URL` 覆盖。
- 供应商可用性：`hooks/useDataProviders.js` 读取后端状态；`DataProviderSelect` 在非 Windows 禁用掘金并自动回退。

## 6. 存储

`server/quant.db`（SQLite，WAL）：

- `backtest_records`：摘要列 + `detail_data` JSON（完整结果）。
- `simulation_records`：UUID、`revision`、payload、summary；保存冲突返回 409。
- `backtest_notes`：心得正文 + 快照。
- `schema_migrations`：迁移版本；`backtest_records.is_optimized` 为保留列，当前只写入 0。

`server/core/migrations.py` 做版本化增量迁移；启动时自动执行。

## 7. 扩展点速查

| 要改什么 | 从哪里开始 |
|---|---|
| 新策略 | `server/core/strategy*.py` → `strategy.py` 导出 → 前端 `backtestStrategies.js` |
| 新接口 | `server/routers/*.py`；`main.py` 已统一挂载 |
| 新行情源 | `data_loader.fetch_data` 分派 + `provider_status` + 前端供应商选项 |
| 新指标 | `accounting.build_metrics` + `METRICS_VERSION` + `report_contract` + 前端展示 |
| 新页面 | `web/src/pages/` + `router/index.jsx` + `MainLayout` 菜单 |
