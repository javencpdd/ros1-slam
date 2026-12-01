# 换选交接契约（v9.1 · R2-05）

> 状态：生效中（2026-12-01）｜实现 `framework/swapsequence.py` + `framework/safety_bridge.py`
> 关联：`schema/hot_swap.v1.json`、`schema/stop_request.v1.json`、`schema/permit_request.v1.json`、
> `docs/contracts/safety_runtime.md`、`docs/contracts/task_lifecycle.md`

## 1. 为什么换选需要一条固定顺序

旧实现（`hotswap.apply`）只做"停旧 → 起新"。三件事没有发生：

- **旧许可没撤**：窗口里 Safety 仍持有旧代次许可，旧任务仍可能被放行（旧任务复活）；
- **代次没动**：新组件与旧任务同属一代，事后无法区分"谁在谁的上下文里跑的"；
- **停稳没有独立确认**：`stop()` 返回不等于车已停，撤权确认与进程退净是两件事。

本契约把换选固定成五步，每步的**证据来源不同**，缺一步就不算换选完成：

**前置**：换选只能从已授权态（`ACTIVE`/`READY`）发起；不在该态直接 `E_SWAP_NOT_ACTIVE`，
旧装配不动 —— 否则会走成"旧装配已停、代次却没动"的半程。

| 步 | 动作 | 证据来源 | 失败去向 |
|---|---|---|---|
| 1 | 撤旧许可（`v9.stop_request/1`，scope=all，origin=bt） | Safety | 旧装配原样保留 |
| 2 | 等停稳（状态面离开 ACTIVE 且无许可残留） | Safety 状态面 | 旧装配原样保留 |
| 3 | 旧装配退净（进程全部退出） | Runtime | 报 `E_SWAP_DRAIN` |
| 4 | 新代次（**由 Safety 增，本模块只读回**） | Safety 状态面 `gen=` | 报 `E_SWAP_GENERATION` |
| 5 | 起新件并就绪 | Assembly | 停新件、重启旧装配、**代次不回退** |
| 6 | 重新申请许可 | Safety | 停新件、重启旧装配、代次不回退 |

## 2. 三条不变量

1. **不双源**：交接窗口内同时活着的装配恒为 1（`single_writer_peak=1`）。
2. **旧任务不复活**：`resumed_tasks` 恒为空；许可只对**新代次**申请。
3. **代次只增不回退**：回滚也不退代次 —— 退回去会让旧代次的许可重新有效。

## 3. 失败语义

| 失败点 | 旧装配 | 代次 | 结果 |
|---|---|---|---|
| 撤许可 / 停稳 | 保留（未停） | 不变 | `E_SWAP_REVOKE` / `E_SWAP_NOT_STOPPED` |
| 退净 | —— | 不变 | `E_SWAP_DRAIN` |
| 代次 | 已停 | —— | `E_SWAP_GENERATION` |
| 起新件 / 申请许可 | 重启 | **已增** | `E_SWAP_START` / `E_SWAP_PERMIT`，`rolled_back=true` |

**明确拒绝 ≠ 失败，但也 ≠ 已重新授权**：Safety 有状态面应答但拒绝授权
（`permit_reject:*`，或换选后停在 `HOLD`）属于**安全终态**（无许可 ⇒ 不输出运动）。
记录拆成两个字段：`permit_outcome`（`granted` / `refused:<code>`）与 `permit_regranted`（布尔），
不允许把"被拒绝"读成"重新授权成功"。"没有状态面应答"才是流程失败（`E_SWAP_PERMIT`）。

## 4. 当前架构的两个已知缺口（如实登记）

1. **运行期没有 `enable` 入口**：Safety 从 `HOLD` 出来只能靠启动参数 `~enable`。
   换选后重新申请许可因此被拒 `E_SAFETY_NO_PERMIT`（实跑读数 `permit=refused:E_SAFETY_NO_PERMIT`）。
   这不是换选失败，是"换完必须重启安全链或补一个 enable 服务"。归 **R2-06**。
2. **健康事实的时间基准是单调时钟**：`v9.health/1.observed_wall` 字段名叫 wall，
   取值却要与 Safety 的 `time.monotonic()` 对齐（`Health.fresh` 用 `now - observed_wall`）。
   跨进程/跨机部署时两边单调时钟不同源，会恒判过期（实测：发 epoch 时状态恒为
   `hold:E_SAFETY_HEALTH_UNKNOWN`）。归 **R2-06/R4-01** 统一时间基准。

## 5. 谁负责什么

| 角色 | 职责 | 不做什么 |
|---|---|---|
| Assembly | 按角色/能力选组件、起停、就绪 | 不做撤权、不换代次 |
| Runtime | 拥有换选与启停，调用本契约 | 不判断"能不能运动" |
| Safety | 撤许可、停稳确认、代次、授权 | 不认识组件名 |
| Mission/BT | 只认公共能力与任务身份 | 不持有后端名/私有话题/不写速度 |

## 6. 组件选择（同批落地）

`execution.select_component(catalog, roles, capabilities, execution_modes, exclude, prefer)`：

- 角色不在 → `E_SELECT_ROLE`；
- 角色在但能力/执行域不满足 → `E_SELECT_CAPABILITY`（带 `missing`/`declared` 归因）；
- 存在等价候选而 `prefer` 一个都没命中 → `E_SELECT_AMBIGUOUS`（**不许按名字静默取第一**）。
