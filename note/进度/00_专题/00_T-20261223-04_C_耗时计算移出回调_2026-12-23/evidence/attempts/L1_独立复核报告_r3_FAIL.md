# T-20261223-04 独立 L1 复核报告（r3，FAIL）

> 被审提交：`28fa9cf7e9079f4bbdddf3a3cea6fc88a89a3b7c`（下称 `28fa9cf7e907`；父提交 `c3bbffa76fbafec1b51b1608488296a4d15e2572`）。
> 前两轮 FAIL 报告：`evidence/attempts/L1_独立复核报告_r1_FAIL.md`、`evidence/attempts/L1_独立复核报告_r2_FAIL.md`（均未修改）。
> 复核日期：2026-12-23。结论：**FAIL**（`28fa9cf7e907` 引入新的阻断缺陷 G1，见第 4 节）。

## 1. 独立性与范围

- 身份：独立 L1 复核子代理，不施工，未调用 codex，未修改源码、测试、已提交证据、任务卡或 Bridge 状态。
- 唯一写入：本报告 `note/进度/00_专题/00_T-20261223-04_C_耗时计算移出回调_2026-12-23/L1_独立复核报告.md`。
- 实际读取：`git diff c3bbffa7..28fa9cf7`（全部 3 文件：`scan_local_bridge.py`、r2 FAIL 报告、`evidence/tests/traversability.txt`）、`scan_local_bridge.py`（`_block`/`_hold`/`_latch_route_error`/`_live_job_current`/`_publish_live_state`/`_reject_live_error`/`_process_snapshot`/`_process_observation`/`_legacy_live_observation`/`_dynamic_error`/`publish_reference`/`on_map`/`on_goal`/`on_goal_task`/`on_route`/`on_scan_cmd`/`on_cancel`/`_live_worker_handler`/`_submit_live_job`）、`live.py`（`LatestOnlyWorker`、`live_runtime_error`）、`test_scan_bridge_contract.py`、C 卡 `README.md` 与 `evidence/tests/traversability.txt`。
- 只读重跑：`python3 scripts/dev/dev.py test navigation/algorithms/common/traversability/tests` → `Ran 98 tests in 20.585s, OK, rc=0`。
- 额外只读探针（经容器 stdin 执行，未落盘、未改仓库）：按现有异步测试构造“慢评价在飞 + 慢计算期间到达一条新 live 输入”场景，观察 `on_scan_cmd` 输出。
- 运行前后 `git status --short` 仅原有 `M navigation/platform/nav_bt/trees/navigate_with_planner.xml` 与 `?? docs/architecture/`；未改前两轮 FAIL 报告。

## 2. 此前阻断项闭合情况

| 项 | 结论 | 复核要点 |
| --- | --- | --- |
| F1-a `_submit_live_job` 置 pending 与 submit 原子 | 闭合 | `scan_local_bridge.py:1920-1925` 在同一把 `lock` 内完成取 epoch、置 `live_compute_pending`、清 `live_runtime` 与 `live_worker.submit`；`LatestOnlyWorker.submit` 仅取 worker 短锁，worker `_run` 在调用 handler 前已释放 worker 锁，锁序 state→worker 一致，无死锁。 |
| F1-b `on_route` 换路失效旧 live 作业 | 闭合（状态层） | `on_route` 接受新路线的锁内块（1715-1741）新增 `live_job_epoch += 1`（1724），旧在飞/排队作业 epoch 失配被丢弃；live 未 ready 时置 `E_TRAV_LIVE_HOLD` 也在换路后生效。但换路后 `live_path_error` 分支的 `_hold(error)`（1759）受 G1 影响可能被错误抑制。 |
| F2 legacy 异常分支守卫 / route_live_error 守卫 | 闭合（守卫逻辑本身） | `_legacy_live_observation` 异常分支增加锁外+锁内 `_live_job_current()` 校验（1390/1393）；成功路径 `route_live_error` 分支 `_hold` 前增加 `_live_job_current()` 判断（1462-1463）。同步模式（`live_worker is None`）下 `_live_job_current()` 恒真，不破坏原语义。 |
| F3 `_hold`/`_block` 自身 token/epoch 守卫与 TOCTOU | **部分修复但引入新阻断 G1** | `_hold`（703-718）与 `_block`（692-701）均增加锁外/锁内 `_live_job_current()` 校验并在锁内递增 epoch，可阻止 worker 旧作业覆盖状态；但守卫把 `live_job_context` 当成线程局部使用，实际它是全线程共享 dict（1899），导致所有 ROS 回调线程误判“非当前作业”而静默吞掉 hold/block（见 G1）。另外锁内状态写入与锁外 `_publish_zero()`/status 发布之间仍有顺序竞态（状态不被覆盖，但旧 hold 的 status 消息可能在 cancel status 之后发出）。 |
| D1 新输入未验期间不沿用旧许可 | 状态层闭合，输出层被 G1 破坏 | pending hold 已原子生效；但 G1 下慢计算期间新 live 输入到达后，`on_scan_cmd` 在动态错误分支静默返回，不发布零速且不更新 status，最后发布的非零速度仍停留在 0.2（探针实测 last_vx=0.2），实际效果仍可能沿用旧许可。 |
| D2 原子守卫 / 取消故障停车不可覆盖 | 部分闭合，仍被 G1 破坏 | worker 侧旧结果不再写回状态；但 ROS 回调侧 `_hold`/`_block` 在 worker 忙于过期 token 作业时被错误抑制（G1），例如换路后 `live_path_error` 的 `_hold`、`on_goal`/`on_goal_task`/`publish_reference` 的 hold/block 均可能不生效。 |
| D3 慢计算在飞取消测试与 p95/p99/cancel 证据 | 计数可复现；覆盖仍薄 | 98 tests OK；`eval_calls=2`；6000 格计数与两条视图 JSON 与归档一致（见第 3 节）。但 `28fa9cf7` 未新增或修改任何测试；现有异步测试只覆盖“token 仍为当前时单次 cmd”，未覆盖 G1。p95/p99 仅 2 个样本且 `async_live_callback_ms` 取排序后最小值，无源龄/锁等待分布（残余）。 |
| D4 共享锁内耗时调用移出 | 指定三处已移出；残留非阻断 | 未在 `28fa9cf7` 回退；`_route_geometry_digest` 仍在 `_publish_live_state`（1216）/`_legacy_live_observation`（1443）的锁内做路线序列化+sha256，`on_route` 仍在 ROS 回调内同步执行 `view_path_error`/`live_path_error`（1709/1754），与上轮残余一致；按本卡实际重心可记残余，需在 README/卡面如实列出。 |
| 证据与实物一致性 | 数值量级一致 | 复跑 `Ran 98 tests in 20.585s, OK`；`live_snapshot_timing cells=6000 heartbeats=100 evaluate_calls=1 first_eval_s=0.156718 heartbeats_s=0.012049`；`scan_bridge_snapshot_timing ... evaluate_calls=0 route_live_calls=0 view_path_calls=0 elapsed_s=0.164729`；`async_live_callback_ms=1.653 p95_ms=1.699 p99_ms=1.699 cancel_ms=0.051 eval_calls=2`（归档 `1.595/1.803/1.803/0.094/2`，时间波动属正常，计数与视图 JSON 一致）。 |

## 3. 独立复算读数

- 只读重跑：`Ran 98 tests in 20.585s, OK, rc=0`；`evaluate_calls`/`route_live_calls`/`view_path_calls` 与归档一致；`view_id=tm-4e100578cfa517dc`、`artifact_sha256=bfd625a4...`、`content_sha256=4e100578...` 一致；`eval_calls=2` 一致。
- 只读复现探针（容器内 stdin，无仓库落盘）：按 `test_async_live_callbacks_do_not_block_and_cancel_wins` 流程到达 `track`（最后命令 vx=0.2）→ 开启阻塞慢评价，提交变更快照+心跳并确认 `entered=True` → 慢评价在飞期间再提交一条心跳（使 worker token 前进而 `live_job_context` 仍为旧 token）→ 发送 `cmd_vel(.2)`：
  - `delta_cmd 0 delta_status 0 status track last_vx 0.2`
  - 即 `on_scan_cmd` 动态错误分支既未发布零速命令，也未发布任何 status，桥的最后输出仍是 `track`/vx=0.2。

## 4. 阻断缺陷（FAIL 依据）

### G1 `_hold`/`_block` 的 `_live_job_current()` 守卫误用全线程共享的 `live_job_context`，慢计算在飞时吞掉 ROS 回调的 hold/block 与零速发布

- 代码事实：
  - `live_job_context` 在 `scan_local_bridge.py:1899` 定义为普通 dict，由 worker 线程在 `_live_worker_handler`（1906-1916）写入/清空；**不是 `threading.local`**。
  - `_live_job_current()`（1165-1174）在参数 `token=None` 时从该全局 dict 取 `token` 与 `epoch`，再校验 `live_worker.is_current(token)` 与 `epoch == state['live_job_epoch']`。因此 ROS 回调线程调用 `_hold()`/`_block()` 时并不会得到“调用方非 worker、应放行”，而是读到 worker 当前作业的 token/epoch。
  - `_hold`（703-718）与 `_block`（692-701）入口新增 `if live_worker is not None and not _live_job_current(): return`（并在锁内复检）。当 worker 正在执行慢评价且其 token 已因新 live 输入过期（或 epoch 已因换路/取消/首次 `_hold` 递增）时，该判断对所有线程都为假，`_hold`/`_block` 直接返回：不锁存 `stop_latched`/`stop_reason`/`route_error`、不递增 epoch、不 `_publish_zero()`、不发布 status。
- 可达时序（探针已复现）：
  1. 正常 `track`，最后发布命令 vx=0.2；
  2. 新快照/心跳触发 worker 进入慢 `evaluate_live`（token T，epoch E）；
  3. 慢计算期间又有任意一条 live 输入到达 → `_submit_live_job` 将 `live_evaluation` 置 pending、`live_runtime=None` 并 `submit` 得 token T+1；worker 仍阻塞在 T 内，`live_job_context` 仍为 T；
  4. `on_scan_cmd` 调用 `_dynamic_error` → 返回 `E_TRAV_LIVE_HOLD` → 走 `_block`/`_hold`（1809-1815）→ 因 `_live_job_current()` 为假被静默吞掉 → 函数直接 `return`，**不发布零速命令也不发布 status**；
  5. 结果：桥端最后发布的命令仍是旧 `vx=0.2`、status 仍为 `track`，直到后续 worker 空闲后才有回调修正；踩中本卡“未验新几何不得沿用旧许可发令”与“动态错误零速”的核心安全语义。
- 同一缺陷的其它触发面：
  - 首次 `_hold` 自身会递增 epoch，使 worker 在飞作业立刻变为“过期”；同一慢计算期间的下一条 `on_scan_cmd`（即使 token 未变）也会被吞掉。
  - 已取消状态下 worker 在飞作业因 epoch 递增恒为过期：此后任一 ROS 回调（`on_goal` 1545/1548、`on_goal_task` 1617/1622/1625/1633、`publish_reference` 912/914、`on_route` 1678/1759、`on_scan_cmd`）调用 `_hold`/`_block` 都被抑制；尤其 `on_route` 换路递增 epoch 后若 `live_path_error` 命中，`_hold(error)`（1759）被抑制且 `route_error` 已在 1725 清空，可能既不锁存错误也不发布零速。
- 修复方向：把“作业上下文”改为线程局部（如 `threading.local()` 或显式参数传入），或让 `_hold(code, expected_token=None, expected_epoch=None)` / `_block(...)` 仅在**由 worker 路径显式传入期望 token/epoch 时**才做失效丢弃；ROS 回调线程调用应始终生效并发布零速/status。worker 内所有调用点需显式传入当前作业 token/epoch，不能再用无参 `_live_job_current()` 猜测调用线程身份。并补测试：慢计算在飞期间到达新 live 输入后发 `cmd_vel` 必须得到零速 + `E_TRAV_LIVE_HOLD`（以及第二次、连续命令同样有效），以及换路/取消后各回调 hold/block 仍生效。

## 5. 非阻断残余

1. `28fa9cf7` 未新增/修改测试；F1/F2/F3 的修复没有自动化负控覆盖，现有异步测试在慢计算期间只发一次命令且不带更新输入，无法发现 G1。
2. D3 证据仍薄：p95/p99 仅 2 个样本（`callbacks[min(1, int(0.95*2))]` 实际为最大值，`async_live_callback_ms` 为排序后最小值），无源龄 P95/P99 与锁等待实测；慢计算期间 cloud/pose、换路、换图、乱序、重启仍无自动化负控；`on_route`/`weak` 同步检查未测。可在修 G1 后补齐或在卡面明确缩减。
3. `on_route` 仍在 ROS 回调内同步执行 `view_path_error`/`live_path_error`；`_route_geometry_digest` 仍在锁内做 JSON 序列化+sha256（1216、1443）；`on_scan_cmd` 的 `_dynamic_error` 仍在回调内（锁外）。“耗时计算移出 ROS 回调与共享锁”按字面未全量闭合，README 未把这些列为残余。
4. `_hold`/`_block` 状态写入在锁内，但随后的 `_publish_zero()` 与 status 发布在锁外；cancel 与旧 hold 交错时最终状态正确（先写先覆盖），但可能向 status 话题发出顺序颠倒的旧 `E_TRAV_LIVE_HOLD` 消息（状态层不覆盖，属残余竞态）。
5. `LatestOnlyWorker._run` 仍无异常兜底：handler 意外异常会终止唯一 worker 线程且无重启，实时评价静默停滞直至租约过期（首轮已提示，未改）。
6. `local_native` 未触达，README 已注明既有 PlannerWorker/发布锁内 `check_active_route`；跨进程 P95/P99 未测，按本卡 SCAN 桥重心可记残余。
7. README 第 1 节“旧结果即使计算完成也无法回写或覆盖取消/故障/停车”对 worker 状态写回基本成立，但未披露 G1 下 ROS 回调 hold/block 被抑制与零速不发布的问题；修 G1 后需同步收窄/补充说明。
8. 仅 x86 受控容器与静态夹具；真机与 ARM **NOT_RUN**，未新增 Gazebo 运行（README 已注明）。

## 6. 判定

**FAIL**。`28fa9cf7e9079f4bbdddf3a3cea6fc88a89a3b7c` 已闭合上轮 F1-a/F1-b/F2 及 F3 的 worker 旧结果覆盖状态问题（submit 锁内、换路递增 epoch、legacy 异常与 route_live_error 守卫、`_hold`/`_block` 锁内复核），98 tests 与归档读数可复现；但把 `live_job_context` 当作线程局部来守卫 `_hold`/`_block`，实际为全线程共享 dict，导致慢计算在飞且 worker token/epoch 过期时，ROS 回调侧的 `_hold`/`_block` 被静默吞掉：`on_scan_cmd` 不发布零速与 status，控制输出保留旧非零速度，换路/任务/参考路径的 hold/block 也可能失效，构成新的阻断性安全缺陷 G1。需修复 G1（线程局部或显式期望 token/epoch 参数）并补相应自动化负控后重提复核。
