# 设计决策与已知非目标

按“背景 → 决策 → 代价”记录，方便接手者判断哪些是刻意为之，避免误改。

## D1. Backtrader 与自研事件驱动引擎并存

**背景**：通用双均线策略适合 Backtrader；A 级/Keep Simple 需要日线 + 60 分钟双轨、逐 bar 门槛检查、R 管理、no-lookahead，用 Backtrader 表达会非常别扭。

**决策**：标准回测走 `engine.BacktestEngine`；A 级/Keep Simple 用 `keep_simple_*`、`a_grade_*` 独立回放。

**代价**：两套结果形态（`metrics` vs `summary`），前端分别适配。用 `report_contract.py` 固定各自最小字段，避免进一步漂移。

## D2. 指标预热与用户可见窗口分离

**背景**：MA144 等指标如果从用户所选开始日重新计算，会丢失历史上下文，信号和图表都会失真。

**决策**：`prepare_market` 按周期固定天数向前多取数据，并用 `slow_period`、策略 `required_bars` 扩展预热长度；回测后再把 logs/trades/equity 裁剪到用户窗口，`result_window` 做第二道过滤。

**代价**：取数量更大，对免费行情窗口更敏感；不足时明确报错而不是静默换源。

## D3. 后端是唯一指标事实来源

**背景**：历史上前端多处各自计算收益/回撤，口径容易漂移。

**决策**：`accounting.build_metrics` 统一产出指标；前端 `backtestAnalytics.accountReturn` / `equityReturnPct` / `equityDrawdownSeries` 只做展示与曲线派生；`contractEstimate` 继续提供保证金/手数估算，并 re-export `accountReturn` 兼容旧调用。

**代价**：指标变更必须同时升级 `METRICS_VERSION` 并检查 `report_contract.py`；旧档案不自动改写。

## D4. 结果契约显式化

**背景**：前端直接读取 `metrics`、`summary` 等字段，字段缺失只会渲染空白。

**决策**：`report_contract.py` 定义标准引擎与事件驱动引擎的必填字段；引擎返回前校验，缺失直接报错；另有单元测试。

**代价**：新增结果形态必须同步维护常量，否则请求会失败（这是刻意的快速失败）。

## D5. 行情门面 + 完成 K 线缓存 + 子进程隔离

**背景**：四个行情源接口形态不同；tqsdk/掘金有状态、会阻塞、会打印；免费窗口覆盖有限。

**决策**：

- `data_loader.fetch_data` 做统一门面。
- 只缓存具体合约的已完成 K 线，主连/加权/实时报价不落盘。
- tqsdk/掘金放进子进程，用行 JSON 协议通信；一次请求复用、16 次后重启。
- 批量回测用内存快照复用同批行情。

**代价**：缓存版本号需要人工维护；批量快照只在进程内，重启后失效；子进程增加调试复杂度，但保护了事件循环。

## D6. 单机、单进程、SQLite

**背景**：目标是个人研究平台，不是对外服务。

**决策**：SQLite WAL；无鉴权；CORS 全开；启动脚本绑定 `127.0.0.1`；批量任务在进程内、以流式响应推进。

**代价**：不能多实例部署；一旦对外暴露，安全和并发假设同时失效。需要多用户时，先做鉴权、Postgres/任务队列、共享缓存，这三件事不做，其他优化意义有限。

## D7. 接口层与引擎入口拆分（2026-12）

**背景**：`main.py` 曾接近 600 行，`BacktestEngine.run()` 近 300 行，职责混杂。

**决策**：

- `main.py` 只做装配；路由按领域拆到 `routers/`，档案 CRUD 单独成 `archive.py`。
- 引擎入口编排 + `_setup_run` / `_prepare_market` / `_build_data_feed` / `_build_payload` 等阶段方法；`RunSetup` 用 `TypedDict` 描述校验后的上下文。
- 指标组装下沉到 `accounting.build_metrics`。
- 品种目录下沉到 `core/symbols.py`。

**代价**：文件增多，但每层职责单一；错误文案与执行顺序保持不变，测试无需改断言。

## D8. 前端指标收敛与页面拆分（2026-12）

**决策**：

- 收益/回撤计算统一到 `backtestAnalytics.js`。
- 回测页的品种/行情逻辑抽成 `useSymbolCatalog`，结果区/空状态独立组件。
- A 级页的交易检视器、格式化工具独立成模块。
- 行情源可用性统一由 `useDataProviders` 读取后端状态。

**代价**：回测页从 527 行降到约 360 行；A 级页从 557 行降到约 450 行。模拟盘页未拆，见 D9。

## D9. 掘金量化按平台禁用；macOS 提供独立启动与依赖快照

**背景**：`gm==3.0.193` 仅提供 `manylinux1_x86_64` 与 `win_amd64` 包，且需要 Windows 掘金终端；macOS 无法使用。

**决策**：

- 后端 `gm_provider.SUPPORTED = os.name == 'nt'`，`provider_status` 暴露 `supported`；真实请求在 `run_worker` 统一报错。
- 前端 `DataProviderSelect` 与 A 级页禁用掘金，旧表单值自动回退并提示。
- 新增 `start.command`（macOS 一键启动）与 `requirements-mac.txt`（macOS arm64/CPython 3.12 完整快照）。

**代价**：Windows 用户仍按原流程使用 `setup-gm.ps1`；mac 用户只能使用天勤、通达信、新浪/AkShare。

## D10. 股票 K 线完成度与启动建库时机（2026-12）

**背景**：上游股票日线接口可能返回当日未收盘的 bar；`init_db()` 曾在 `import server.main` 时执行，测试或工具只要导入应用就会写真实数据库。

**决策**：

- `data_loader.completed_bars` 统一过滤未完成 K 线：股票日/周/月线以 15:00 为完成边界，分钟线按标签时刻；股票路径的日期/完成度错误以 `ValueError` 抛给调用方，不再退化成 `None`。
- 数据库初始化移入 FastAPI `lifespan`；`create_app()` 只装配、不碰数据库。
- 迁移回填遇到无法解析的旧 payload 时跳过并记录，不让一条损坏记录阻塞启动。

**代价**：直接导入并调用路由函数的脚本需要自行调用 `init_db()`；损坏的模拟记录会保持 `summary = NULL`，需要人工处理。

## D11. 旧摘要记录不进入历史列表（2026-12）

**背景**：`backtest_records.detail_data` 是随"保存完整档案"一起出现的；更早写入的记录只有摘要列，没有 K 线、成交和权益曲线。

**决策**：`core/history.py` 的 `summary_query` 过滤 `detail_data IS NULL`。这些行仍保留在 SQLite 中（属于用户数据），但不出现在 `/api/backtest/list`、`/history`、`/archive` 及其统计里，避免详情页和图表拿到空数据。

**代价**：本地如有此类旧记录，它们在界面上不可见。需要恢复时先确认 `SELECT COUNT(*) FROM backtest_records WHERE detail_data IS NULL`，再决定回填详情或只做只读展示；直接放开过滤会让历史页的收益排名/图表面临空 `return_rate`。

## D12. 前端策略能力分类集中到一份清单（2026-12）

**背景**：回测表单此前在 `StrategyConfigFields.jsx` 与 `backtestStrategies.js` 各自维护"哪些策略显示固定手数/资金比例/ATR 风险""哪些是 DKX/双均线/MA144"等集合，新增策略容易漏改其中一处。

**决策**：新增 `web/src/utils/strategyManifest.js`，按能力族声明所有策略，并提供 `isDualMAStrategy`、`usesFlexibleSize`、`isFixedSizeOnlyStrategy` 等判定函数；表单与参数构造只引用这份清单，`backtestStrategies.js` 保留原导出名兼容旧调用。`web/tests/strategyManifest.test.js` 校验每个已注册策略恰好属于一个表单族和一个仓位族。

**代价**：新增策略除了注册名称，还要在清单里选择能力族；参数默认值仍由 `backtestStrategies.js` 按策略分支构造，未完全数据化。

## D13. 组件测试使用独立 Vitest 运行器（2026-12）

**背景**：现有 166 个前端测试由 `node --test` 直接执行纯 JS 模块，速度快、无额外依赖；但 Node 不能解析 JSX，也没有 DOM，无法覆盖组件渲染。

**决策**：保留 `npm test`（node --test）作为纯函数/数据层测试；新增 `npm run test:ui`（Vitest + jsdom + Testing Library）只跑 `tests/components/*.test.jsx`，不迁移既有 166 个测试。

**代价**：两套 runner 并存，`npm run test:all` 负责串行跑完；组件测试需要匹配 Vite 5 的 Vitest 3（Vitest 5 要求 Vite 6+）。

## D14. 报价刷新保留上次快照（2026-12）

**背景**：金十 MCP 单次刷新最坏要等待数秒到数十秒，原实现先把面板清空再显示“获取中”，刷新期间看起来像没有行情。

**决策**：刷新期间保留上一次成功快照，继续显示其报价时间/获取时间，标签改为“更新中”；失败时保留快照并标“刷新失败”，同时显示错误提示。不做服务端 stale-while-revalidate：240 秒轮询下返回缓存会让展示价格稳定滞后一个周期。

**代价**：刷新期间屏幕上可能显示旧价，但标题、标签和时间戳都会明确标注为上次获取的价格。

## 明确不做的事

以下项目被评估过但**刻意不做**，除非需求变化：

1. **正式包结构重写**（去掉 `sys.path` 垫片）：需要改 25 个测试文件、59 处导入，功能零变化；当前垫片集中在两处，风险可控。
2. **模拟盘页 reducer 化**：页面主体是耦合的回放状态机，前端没有组件级测试兜底，硬拆的回归风险高于收益。
3. **前端 API service 层**：18 处调用分散但可读，抽取只改变组织方式，不解决实际问题。
4. **多用户/鉴权/Postgres/任务队列**：与个人平台定位不符；若转为团队服务，需作为独立项目阶段处理。

## 如果继续演进，优先级建议

1. 给回测结果补稳定的响应模型（Pydantic/生成类型），进一步约束前后端契约。
2. 模拟盘状态机 reducer 化并补组件测试后，再拆 UI。
3. 历史看板的筛选/聚合继续下沉到服务端（目前浏览器保留全部摘要）。
4. 若需要跨平台团队协作，再评估包结构、鉴权与数据库迁移。

## 相关提交

- `497419d` 重构接口层与回测引擎入口，收敛前端指标计算
- `9668a3c` 收敛引擎指标与路由职责，拆分前端回测与 A 级页面
