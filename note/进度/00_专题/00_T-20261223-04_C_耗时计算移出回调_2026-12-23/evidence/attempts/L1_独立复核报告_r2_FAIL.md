# T-20261223-04 独立 L1 复核报告（r2，FAIL）

> 被审提交：`c3bbffa76fbafec1b51b1608488296a4d15e2572`（下称 `c3bbffa76fba`；父提交 `83b5c263`）。
> 首轮 FAIL 报告：`evidence/attempts/L1_独立复核报告_r1_FAIL.md`（未修改）。
> 复核日期：2026-12-23。结论：**FAIL**（仍有阻断缺陷，见第 4 节）。

## 1. 独立性与范围

- 身份：独立 L1 复核子代理，不参与施工，未调用 codex，未修改源码、测试、已提交证据、任务卡或 Bridge 状态。
- 唯一写入：本报告 `note/进度/00_专题/00_T-20261223-04_C_耗时计算移出回调_2026-12-23/L1_独立复核报告.md`。
- 实际读取：`git diff 83b5c263..c3bbffa7`（全部 6 文件）、`navigation_traversability/live.py`（`LatestOnlyWorker`、`live_runtime_error`）、`scan_local_bridge.py`（`_submit_live_job`、`_live_worker_handler`、`_live_job_current`、`_publish_live_state`、`_reject_live_error`、`_process_snapshot`、`_process_observation`、`_legacy_live_observation`、`_dynamic_error`、`_hold`/`_block`/`_latch_route_error`、`on_cancel`、`on_scan_cmd`、`on_goal`、`on_goal_task`、`on_route`、`publish_reference`）、`test_scan_bridge_contract.py`、C 卡专题 `README.md` 与 `evidence/tests/traversability.txt`、任务卡 `.ai/tasks/T-20261223-04.md`。
- 只读重跑：`python3 scripts/dev/dev.py test navigation/algorithms/common/traversability/tests` → `Ran 98 tests in 20.584s, OK, rc=0`。运行前后 `git status --short` 仅原有 `M navigation/platform/nav_bt/trees/navigate_with_planner.xml` 与 `?? docs/architecture/`。

## 2. 逐项核验

| 项 | 结论 | 说明 |
| --- | --- | --- |
| D1 pending 失效 / 旧许可不可沿用 | **FAIL** | `_submit_live_job` 在锁内把 `live_evaluation` 置 pending hold、`live_runtime=None`，但**释放 `lock` 之后**才调用 `live_worker.submit(...)` 推进 token（bridge 1906–1911）。旧作业若正好在“释放锁—submit”窗口内完成，`_live_job_current()` 仍为真，会把 ready 旧评价写回并清除 pending、刷新 `live_wall_at`/租约；随后新作业才开始计算，整个新作业慢计算期间又恢复用旧几何许可发令。另外 `on_route` 在 live 未 ready 时只写 `route_error='E_TRAV_LIVE_HOLD'` 而不递增 epoch，慢计算在飞期间换路后旧作业仍以当前 epoch 写回并可能清掉该错误。 |
| D2 submit 采样 epoch / 原子 token-epoch / 失效递增 / legacy 守卫 | **FAIL** | 部分修复成立：submit 时随 payload 携带 epoch；worker 启动前锁内比对 epoch；取消/`_block`/`_hold`/`_latch_route_error` 均递增 `live_job_epoch`；`_publish_live_state`/`_reject_live_error`/changed 分支状态写入在锁内二次校验。但守卫仍不完整且非原子：见第 4 节 F2/F3。 |
| D3 慢计算+在飞期间命令 hold/取消零速/释放旧结果不回写、记录 p95/p99/cancel | PARTIAL（修复项本身基本达成） | 新测试用 `threading.Event` 真正把 `evaluate_live` 阻塞在 worker 内；在飞期间命令返回 `E_TRAV_LIVE_HOLD` 零速，取消后零速，释放后状态保持 `cancel`/`E_LOCAL_CANCELLED`，`eval_calls=2` 与 README 一致。但 p95/p99 仅由 2 个回调样本按 `callbacks[min(1, int(0.95*2))]` 计算（即最小值/最大值），无源龄 P95/P99、无锁等待测量；任务卡要求的慢计算期间 cloud/pose、换路、换图、乱序、重启负控仍无自动化测试。 |
| D4 `publish_reference`/`on_goal`/`on_goal_task` `_dynamic_error` 移出共享锁 | PASS（指定三点） | 三处 `_dynamic_error` 调用已移出 `with lock:`（bridge 901、1544、1632）。全文件检索确认 `view_path_error`/`live_path_error`/`evaluate_live`/`verify_view_for_map` 均不在共享 `lock` 内执行。残余见第 5 节。 |
| 证据与实物一致性 | PARTIAL | 98 tests、6000 格计数（`evaluate_calls=1`；桥侧全 0）、视图 JSON、`eval_calls=2` 与归档一致；复跑时间存在正常波动（`async_live_callback_ms=1.583 p95_ms=2.124 p99_ms=2.124 cancel_ms=0.067`，归档 `1.612/1.730/1.730/0.081`）。注意 `callbacks.sort()` 后 `async_live_callback_ms` 取自 `callbacks[0]`（最小值）而非首个回调，标签有歧义；README“旧结果被 epoch/token 守卫丢弃、不能恢复运动”在常规 ready 路径测试可证，但对其余分支描述仍宽于代码。 |
| local_native 残余 | 非阻断残余 | 本提交未触达 `local_native`，README 已注明其既有 PlannerWorker/发布锁内 `check_active_route`；按本卡 SCAN 桥重心可记为残余。 |

## 3. 复算读数

- `Ran 98 tests in 20.584s, OK, rc=0`；`live_snapshot_timing cells=6000 heartbeats=100 evaluate_calls=1 first_eval_s=0.100269 heartbeats_s=0.007437`；`scan_bridge_snapshot_timing ... evaluate_calls=0 route_live_calls=0 view_path_calls=0 elapsed_s=0.169206`；`async_live_callback_ms=1.583 p95_ms=2.124 p99_ms=2.124 cancel_ms=0.067 eval_calls=2`。
- 两条视图 JSON 的 `view_id=tm-4e100578cfa517dc`、`artifact_sha256=bfd625a4...`、`content_sha256=4e100578...` 与归档一致。

## 4. 阻断缺陷

### F1（D1 未闭合）pending 失效与 token 提交不在同一临界区，旧 ready 结果可清除 pending 并让旧许可重新生效

- `_submit_live_job`（`scan_local_bridge.py:1906-1911`）：
  - 锁内仅做 `epoch` 采样、`live_evaluation={'status':'hold','reason':'live_compute_pending'}`、`live_runtime=None`；
  - 出锁后才 `live_worker.submit((kind, data, epoch), lane=lane)`。
- 时序：旧作业 A 正在 worker 内计算（token=1，epoch=0）；新输入 B 在 ROS 回调进入 `_submit_live_job`，锁内置 pending 后释放锁；在被抢占去调用 `submit` 前，A 完成并进入 `_publish_live_state`：此时 `is_current(1)` 仍为真、context epoch 与 state epoch 仍相等，守卫通过，把 ready 旧评价写回、清除 pending、刷新 `live_wall_at`/租约。之后 B 才 `submit` 得到 token=2；B 慢计算期间没有任何 pending 标记，`on_scan_cmd` 的 `_dynamic_error`/`live_runtime_error` 会以旧几何 ready 评价放行非零速度，直到 B 完成。违反“异步提交即置 pending、未验新几何不得沿用旧许可”。
- 另：`on_route`（1659-1750）在 `require_live` 且当前评价非 ready 时仅写 `route_error='E_TRAV_LIVE_HOLD'`（1763-1769）并返回，不递增 `live_job_epoch`；慢计算在飞期间换路后，旧作业仍以同一 epoch 通过守卫，发布 ready 并可能按 `previous_error=='E_TRAV_LIVE_HOLD'` 清错误、对换路后的新路线发 `track`。换路未使旧 live 作业失效。
- 修复方向：在持有 `state` 锁的同一临界区内完成“置 pending + 采样 epoch + `live_worker.submit`（`LatestOnlyWorker.submit` 只取自身短锁，且 worker 的 handler 在释放 worker 锁后才取 state 锁，顺序一致无死锁）”；换路（`on_route` 接受新路线）与 live 未 ready 的转入也应递增 epoch 或等价失效在飞/排队 live 作业。

### F2（D2 未闭合）`_legacy_live_observation` 异常分支完全无 token/epoch 守卫，旧作业可覆盖取消/故障状态

- `scan_local_bridge.py:1381-1393` 的 `except Exception as error:` 分支直接 `with lock:` 写 `live_evaluation`/`live_runtime`/`live_geometry_key`，随后 `_hold('E_TRAV_LIVE_HOLD')` 或 `_block('E_TRAV_LIVE_HOLD')`，**没有 `_live_job_current()` 校验**（提交只在 1395 之后的成功路径加了守卫）。
- 可达路径：异步模式下 worker 处理 `observe` 消息，`_process_observation` 对非 SNAPSHOT/HEARTBEAT schema 的 JSON 走 `_legacy_live_observation`；若该作业在取消前已通过 handler 入口 epoch 检查并处于计算中，取消后 `evaluate_live` 抛错即进入该未守卫分支，把已置为 `E_LOCAL_CANCELLED` 的 `stop_reason`/`route_error` 覆盖为 `E_TRAV_LIVE_HOLD` 并发布新的 stop 状态。取消/故障/停车原因仍可被旧结果覆盖。
- 同函数成功路径的 `route_live_error` 分支 `_hold(route_live_error)`（1450）也没有守卫复核，与 `_publish_live_state` 中新增的 `if _live_job_current(): _hold(...)` 不一致。

### F3（D2 未闭合）守卫通过后的 `_hold`/`_block` 仍在锁外执行，存在 TOCTOU，可覆盖取消原因

- `_publish_live_state` 非 ready 分支（1200/1202）、`route_live_error` 分支（1227-1228：先 `if _live_job_current(): _hold(...)` 后出锁调用）、`_reject_live_error`（1257/1259）、`_process_snapshot` changed 分支（1308/1310）、`_legacy_live_observation` 非 ready 分支（1423/1425）均在释放 `lock` 后调用 `_hold`/`_block`，而 `_hold`/`_block` 自身不校验 token/epoch。
- 时序：worker 锁内校验通过并写状态 → 释放锁 → ROS 线程 `on_cancel` 置 `E_LOCAL_CANCELLED` 并递增 epoch → worker 调 `_hold('E_TRAV_LIVE_HOLD')` 再改 `stop_latched/stop_reason/route_error` 并递增 epoch、发布 `reason=E_TRAV_LIVE_HOLD`。速度仍为零，但“取消/故障/停车不可被覆盖”要求的状态/原因原子性未满足。
- 修复方向：把 `_hold`/`_block` 的状态写入与原因发布纳入同一 token/epoch 校验和同一把锁（或在 `_hold`/`_block` 内部带期望 token/epoch 并在锁内复核后原子应用），禁止守卫后的无复核副作用。

## 5. 非阻断残余

1. D3 证据仍偏薄：p95/p99 仅 2 个样本；无源龄 P95/P99、无锁等待实测；慢计算期间 cloud/pose、换路、换图、乱序、重启仍无自动化负控（任务卡验收第 2/3 条未完全闭合，需在代码修复后补测）。
2. `LatestOnlyWorker._run`（`live.py:774-790`）仍只有 `try/finally`，handler 未预期异常会终止唯一 worker 线程且无重启，之后实时评价静默停滞直至租约过期（首轮已提示，未改）。
3. `on_route` 仍在 ROS 回调内同步执行 `view_path_error`/`live_path_error`（1696/1740，锁外）与 `validate_reference_route`；`publish_reference` 的 `list(state.get('route_points') or [])`（893）与 `_route_geometry_digest`/`_slice_geometry_digest`（1157/1166 的锁内摘要、1224/1416 等）仍在回调/锁内做 JSON 序列化路线点+sha256，虽不足以单独构成阻塞，但“耗时计算移出 ROS 回调”字面未全量闭合；README 未把这些列为残余。
4. 测试 `async_live_callback_ms` 取 `callbacks[0]`（排序后最小值），与首轮“首个回调耗时”口径不同，建议改名或分开记录；证据归档数值本身可按测试公式复现（波动属正常）。
5. README“旧结果即使计算完成也无法回写或覆盖取消/故障/停车”“取消/停车/故障/block 都会递增 epoch”在正常路径成立，但未披露 F1/F2/F3 的残余窗口；建议修复后同步收窄或补齐。
6. 仅 x86 受控容器与静态夹具；真机与 ARM NOT_RUN，未新增 Gazebo 运行（README 已注明）。

## 6. 判定

**FAIL**。提交 `c3bbffa76fbafec1b51b1608488296a4d15e2572` 已修复首轮多数问题：submit 携带 epoch、worker 启动与常规状态写入锁内校验、取消/`_block`/`_hold`/`_latch_route_error` 递增 epoch、常规 ready/legacy 成功/legacy changed/reject 路径加守卫、三处 `_dynamic_error` 移出共享锁、慢计算测试真正构造了在飞取消并记录 p95/p99/cancel；98 tests 与归档计数一致。但 D1 的 pending 失效与 token 提交仍非原子（旧 ready 结果可清 pending 并让旧许可对新几何生效，换路不失效在飞 live 作业），D2 的 legacy 异常分支无守卫、守卫后 `_hold`/`_block` 仍在锁外形成 TOCTOU，旧结果仍可在取消/故障后覆盖原因状态，构成阻断性缺陷；D3 所需慢计算覆盖与源龄/锁等待分布亦仍不完整。需修复 F1–F3（并补相应自动化/读数）后重提复核。
