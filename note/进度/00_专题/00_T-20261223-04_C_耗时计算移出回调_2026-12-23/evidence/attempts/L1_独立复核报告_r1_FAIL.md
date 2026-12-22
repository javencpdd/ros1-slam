# T-20261223-04 独立 L1 复核报告（FAIL）

> 被审提交：`83b5c263853fa1e108972f4e3909611447ef6c29`（下称 `83b5c263853f`；父提交 `dd18d066`）。
> 复核日期：2026-12-23。结论：**FAIL**（存在阻断性缺陷，见第 4 节）。

## 1. 独立性与范围

- 身份：独立 L1 复核子代理，不参与本卡施工，未调用 codex，未修改任何仓库源码、测试、已提交证据、任务卡或 Bridge 状态。
- 唯一写入：本报告 `note/进度/00_专题/00_T-20261223-04_C_耗时计算移出回调_2026-12-23/L1_独立复核报告.md`。
- 实际读取：`git show --stat 83b5c263`、`git diff dd18d066..83b5c263`、`navigation/algorithms/common/traversability/navigation_traversability/live.py`（含 `LatestOnlyWorker`、`LiveObservationFeed`、`live_runtime_error`）、`navigation/algorithms/planning/local/3d/scan_planner/plan_manage/scripts/scan_local_bridge.py`（`_block`/`_hold`/`_publish_live_state`/`_reject_live_error`/`_process_snapshot`/`_process_observation`/`_legacy_live_observation`/`_dynamic_error`/`on_scan_cmd`/`on_cancel`/`on_route`/`on_goal`/`on_goal_task` 与 worker 接线）、`navigation/algorithms/common/traversability/tests/test_live_snapshot_heartbeat.py`、`navigation/algorithms/common/traversability/tests/test_scan_bridge_contract.py`、C 卡专题 `README.md` 与 `evidence/tests/traversability.txt`、任务卡 `.ai/tasks/T-20261223-04.md`、坑位预检 `.ai/pitfall/T-20261223-04.json`，以及前序 T-20261223-02/03 专题 README 与 L1 报告。
- 只读重跑（宿主经 `scripts/dev/dev.py` 进容器）：`python3 scripts/dev/dev.py test navigation/algorithms/common/traversability/tests`。
- 运行前后 `git status --short` 均仅保留原有 `M navigation/platform/nav_bt/trees/navigate_with_planner.xml` 与 `?? docs/architecture/`；被审提交未推送到任何远端分支（`git branch -r --contains 83b5c263853f` 无输出）。

## 2. 逐项核验表

| 项 | 结论 | 复核要点 |
| --- | --- | --- |
| 0 提交、范围与保留项 | PASS | `HEAD=83b5c263853fa1e108972f4e3909611447ef6c29`，父提交 `dd18d066`；变更 6 文件（227 insertions / 4 deletions）：`live.py`、`scan_local_bridge.py`、两个测试文件、C 卡专题 `README.md` 与 `evidence/tests/traversability.txt`，均在任务卡作用域内；`note/` 仅增文档与文本证据，无代码入 note；未包含 `navigate_with_planner.xml` 与 `docs/architecture/`。 |
| 1 回调是否真正非阻塞 | PASS（仅 live 回调） | `on_live_snapshot` / `on_live_observation` 在 `live_worker` 启用时只把不可变 JSON 字符串提交到 worker 并立即返回；`LatestOnlyWorker.submit` 只持 worker 内部短锁，不执行 handler。只读复跑 `async_live_callback_ms=1.829`（归档 `1.667`），断言 <50 ms 通过。但见第 4 节：`on_route`/`on_goal`/`on_goal_task`/`publish_reference`/`on_scan_cmd` 仍有同步耗时计算，且部分在共享 `lock` 内调用 `_dynamic_error`，本卡“耗时计算移出 ROS 回调与共享锁”未全量达成。 |
| 2 不可变快照 / 只留最新队列 / snapshot lane | PASS | `LatestOnlyWorker` 使用 `_slots` 按 lane 存 `(token, payload)`，同一 lane 新请求覆盖旧请求并计 `dropped`；`_run` 优先 `snapshot` lane；payload 为 `msg.data` 字符串，不共享可变对象；`submit` 非阻塞；新增单测 `test_latest_only_worker_drops_queued_requests` 覆盖只留最新、`dropped>=3`、最终处理 latest 4。 |
| 3 token/epoch 是否阻止旧结果回写 | **FAIL** | 见第 4 节 D2：epoch 在 worker 开始处理时才采样而非输入提交时采样；守卫仅在 `_publish_live_state` 的成功发布路径、且在进入状态锁之前单独比较，非原子；`_reject_live_error`、`_process_snapshot` 的 `awaiting_heartbeat`/changed 分支、`_legacy_live_observation` 重复的发布路径均无 token/epoch 守卫；`on_cancel`/`_hold`/`_block` 未清空已排队 worker 槽位；`_latch_route_error` 不递增 epoch。 |
| 4 取消/故障/停车是否不可被覆盖 | **FAIL** | 见第 4 节 D2：纯粹 `cancelled`/`stop_latched` 锁存仍在，门控多能保持零速；但取消/故障期间已排队的旧作业可在事件后启动、采样到新 epoch 并通过守卫，回写 ready 评价并刷新 `live_wall_at`/租约；旧作业异常/几何变化分支可调用 `_hold`/`_block` 覆盖 `stop_reason`/`route_error`（如把 `E_LOCAL_CANCELLED` 覆盖为 `E_TRAV_LIVE_HOLD`）；故障 `_hold` 后排队 ready 作业可清除 `route_error`；地图故障 `_latch_route_error` 不递增 epoch。 |
| 5 结果与输入代次原子匹配 / 未验新几何沿用旧许可 | **FAIL** | 见第 4 节 D1：异步化后，新快照/心跳回调只提交任务，不把当前评价标为 pending、不使旧代次许可失效、不在门控中比对最新提交 token；worker 慢计算期间 `on_scan_cmd` 的 `_dynamic_error` 与 `live_runtime_error` 仍用旧 `live_evaluation`/`live_runtime` 判定，可继续发布非零速度；`on_scan_cmd` 发布锁内复核也只查旧 runtime 时效/身份，不检查是否有更新的未处理 live 输入。既有 `test_single_cell_snapshot_change_blocks_old_geometry_reuse` 仅在 `live_compute_async=False` 下执行，默认异步路径该保证未测且存在窗口。 |
| 6 覆盖慢计算期间 cloud/pose、取消、换路、换图、乱序及重启 | **FAIL** | 见第 4 节 D3：仅新增 1 条 bridge 异步测试，且未真正构造“慢计算在飞时取消/换路/换图/乱序/重启”；慢计算期间 cloud/pose 只可静态推断不阻塞，无自动化负控；换路/换图/乱序/重启在异步 worker 下均无专门测试。既有的乱序/重启/单格变化测试为同步 feed/桥路径（`live_compute_async=False`），不等于异步覆盖。 |
| 7 回调/源龄 P95/P99、锁等待、取消延迟实测与结论 | **FAIL** | 见第 4 节 D3：只记录单次回调耗时与 `eval_calls`；无 P95/P99 全分布、无源龄分布、无锁等待测量、无取消延迟测量；README 声称“当前回调/P99 与锁等待已远低于 1s 源龄门限”“**本轮不需进程拆分或 C++ 重写**”缺少对应实测数据支撑。结论方向可能成立，但未按验收标准给出分布读数。 |
| 8 慢计算测试读数与实物一致性 | **FAIL（读数可复现，但语义不符）** | 只读复跑与归档调用计数一致（`Ran 98 tests in 20.846s, OK`，`async_live_callback_ms=1.829 eval_calls=1`，6000 格 `evaluate_calls=1`、桥侧全 0）；但新增测试 `test_async_live_callbacks_do_not_block_and_cancel_wins` 在取消前 `time.sleep(0.35)`，已大于注入的 0.12 s 慢计算，`eval_calls=1` 也证明唯一一次 `evaluate_live` 在取消前已完成，取消时 worker 空闲且取消后未提交新 live 作业。测试注释与 README 所称“Cancel while a slow evaluation is in flight；旧结果不回写”与测试实物不符，epoch/token 守卫实际未被该测试触发。 |
| 9 文档、证据、坑位预检与非目标 | PARTIAL | 证据文件计数/读数可复现；README 第 1/2 节对守卫范围与“取消/停车/故障/block 都会递增 epoch”“旧结果与输入代次不匹配时直接丢弃”“旧结果不回写”的描述宽于代码实物（`_latch_route_error` 未递增 epoch；异常/awaiting_heartbeat/legacy 路径无守卫；测试未触发守恒）。坑位预检 JSON 已 reviewed。未做无关模块顺手重构。 |
| 10 local_native 回调异步 | 残余（非首要阻断） | 本提交未触达 `local_native`；README 已注明其走既有 PlannerWorker 进程与发布锁内 `check_active_route` 复核。就 SCAN 桥而言可视为残余，但任务卡作用域含 `local_native`、验收措辞较宽，且同样缺跨进程 P95/P99 实测，不能算已覆盖。 |

## 3. 独立复算读数

### 3.1 只读重跑（容器内）

- `python3 scripts/dev/dev.py test navigation/algorithms/common/traversability/tests`：**Ran 98 tests in 20.846s, OK, rc=0**（归档 `Ran 98 tests in 20.664s, OK`）。
  - `live_snapshot_timing cells=6000 heartbeats=100 evaluate_calls=1 first_eval_s=0.098160 heartbeats_s=0.006742`（归档 `0.090554`/`0.006414`；调用计数一致）。
  - `scan_bridge_snapshot_timing cells=6000 heartbeats=100 evaluate_calls=0 route_live_calls=0 view_path_calls=0 elapsed_s=0.161332`（归档 `0.177148`；调用计数全 0 一致）。
  - `async_live_callback_ms=1.829 eval_calls=1`（归档 `1.667`/`1`；单次时间随机器波动，计数一致）。
  - 两条视图输出 JSON 与归档一致（`view_id=tm-4e100578cfa517dc`、`artifact_sha256=bfd625a4...`、`content_sha256=4e100578...`）。
- 复跑后 `git status --short` 仍仅原有两项未提交/未跟踪改动。

### 3.2 静态复核关键事实

- `navigation/algorithms/planning/local/3d/scan_planner/plan_manage/scripts/scan_local_bridge.py`：`on_live_snapshot`/`on_live_observation` 异步分支只有 `live_worker.submit(...)` 后返回；`_publish_live_state` 的 token/epoch 守卫在 `with lock:` 状态更新之前独立读取/比较；`_reject_live_error`、`_process_snapshot` 的 `awaiting_heartbeat` 分支、`_legacy_live_observation` 的发布块无 token/epoch 检查；`_latch_route_error` 未递增 `live_job_epoch`；`on_cancel` 仅递增 epoch、设置 `cancelled`/`stop_latched` 并发布零速，未清空 worker 槽位；`_live_worker_handler` 在处理开始时才从 `state['live_job_epoch']` 采样 epoch。
- `navigation/algorithms/common/traversability/navigation_traversability/live.py`：`LatestOnlyWorker` 的 lane 字典、snapshot 优先、`wait_idle`/`close` 与 `dropped/processed` 计数符合描述；`evaluate_live` 仅在 `LiveObservationFeed.on_heartbeat`（几何变化且非复用）与 `_legacy_live_observation` 调用，`live_path_error` 不重算评价。
- `navigation/algorithms/common/traversability/tests/test_scan_bridge_contract.py`：`_start_bridge` 默认 `live_compute_async=False`，全套仅 `test_async_live_callbacks_do_not_block_and_cancel_wins` 使用 `True`。
- 控制路径：`on_scan_cmd` 的 `_dynamic_error` 调用在共享锁外（符合“重计算别持锁”），但仍在 ROS 回调中执行；`on_scan_cmd` 发布锁内只重查 `live_runtime_error`，不与最新提交 token/pending 输入比对。`on_route` 仍在 ROS 回调中同步执行 `view_path_error`/`live_path_error`；`on_goal`、`publish_reference`、`on_goal_task` 在持有共享 `lock` 时调用 `_dynamic_error`。

## 4. 阻断缺陷（FAIL 依据）

### D1 默认异步路径可在“新几何未验”期间沿用旧许可发令，且结果与输入代次未原子匹配（违反验收“禁止未验新几何沿用旧许可 / 结果与输入代次原子匹配后才发令”）

- 现象：`on_live_snapshot` 与 `on_live_observation` 在 `live_worker` 启用（默认 `~live_compute_async=True`）时只 `submit` 原始字符串后返回，不标记实时评价为 pending、不递增输入代次、不使当前 `live_evaluation`/`live_runtime` 失效。worker 进行慢评价期间，ROS 回调线程可继续执行 `on_scan_cmd`：`_dynamic_error` 与 `live_runtime_error` 读取的仍是新输入到达前的旧评价/旧运行时；旧 runtime 的墙钟租约尚未过期，因此可以通过校验并发布非零速度。`on_scan_cmd` 在发布锁内的复核同样只查旧 runtime，不检查是否有更新但未处理的 live 输入。
- 同理，`on_route`/`on_goal`/`_publish_live_state` 的路线复验在 worker 慢计算期间也使用旧评价；`_publish_live_state` 在锁内取路线快照、锁外计算 `live_path_error`，再据结果调用 `_hold` 时用的是当前 `route_identity`，存在换路并发时“旧路线错误命中新路线”的竞态。
- 现有测试无法拦截该回归：`test_single_cell_snapshot_change_blocks_old_geometry_reuse` 等全部既有桥契约测试都在 `_start_bridge` 默认 `live_compute_async=False` 下运行；若切到默认异步，单格几何变化的“立即阻断旧几何”语义在 worker 完成前会出现放行窗口。
- 修复方向：在 live 回调入口与最新输入 token 一起原子记录输入代次/置 pending；`_dynamic_error`/`on_scan_cmd` 在存在更新未处理的 live 输入时 fail-closed（或要求状态中已应用的 live 输入代次等于最新提交代次）后才允许发令；`_publish_live_state` 将路线快照与路线错误结果按 revision/identity 复核后再原子应用。

### D2 token/epoch 守卫不完整且非原子，旧结果可回写并覆盖取消/故障/停车（违反验收“取消/故障/停车不可被覆盖、禁止旧结果回写、发布锁内原子复核丢弃旧代次”）

- epoch 采样时机错误：`_live_worker_handler` 在 worker **开始处理**该作业时才读取 `state['live_job_epoch']`，而不是在 ROS 回调接纳输入时记录。取消/故障/停车/`_block` 发生时若某作业仍在队列中（尚未开始），它随后启动会采样到递增后的 epoch；其 token 仍是最新，`_publish_live_state` 守卫判定“当前”并写入 ready 评价、刷新 `live_wall_at`/租约。`on_cancel`/`_hold`/`_block` 都未清除 worker 已排队作业，也未推进 token。
- 守卫本身非原子：`_publish_live_state` 先单独取状态锁读 epoch、释放，再比较 epoch/`is_current(token)`，之后才重新进入 `with lock:` 写状态。取消/故障可在比较与写入之间插入，导致旧结果仍写回并刷新租约。要求是“结果与输入代次原子匹配后才发令”，目前匹配与状态应用不在同一临界区。
- 守卫覆盖不全：`_reject_live_error`（解析失败/`on_heartbeat` 抛错/`on_snapshot` 抛错）、`_process_snapshot` 的 `awaiting_heartbeat`/changed 分支、`_legacy_live_observation` 的重复发布逻辑均不检查 token/epoch；旧作业走这些分支可调用 `_hold('E_TRAV_LIVE_HOLD')`/`_block`，把 `stop_reason`/`route_error`（例如 `E_LOCAL_CANCELLED`）覆盖为 live hold/block，并发布新的 stop 状态。另在故障 `_hold` 置 `route_error='E_TRAV_LIVE_HOLD'` 后，排队旧作业 ready 时 `_publish_live_state` 会将 `route_error` 清为 `None`（尽管 `stop_latched` 尚存）。
- 地图/路由故障不递增 epoch：`on_map` 失配、部分路由错误走 `_latch_route_error`，未递增 `live_job_epoch`；在飞/排队旧 live 作业结束后仍可写入状态（虽然 `view_map_ok=False` 等门控可能保持零速，但不满足输入代次失效与旧结果禁回写要求）。
- 修复方向：提交时携带 `(submit_epoch, token, payload)`；取消/`_block`/`_hold`/地图与路由故障统一递增 epoch 并丢弃 worker 已排队槽位；在同一把 `state` 锁内同时完成 token/epoch 校验与状态写入；对所有错误/changed/legacy 分支补同一守卫；lease/评价状态不得被旧代次刷新。

### D3 验收要求的慢计算负控与 P95/P99 等实测缺失，且新增测试与 README 声称的行为不符

- `test_async_live_callbacks_do_not_block_and_cancel_wins` 仅在开头提交一次快照+心跳，`slow_eval` 注入 120 ms；测试随后 `time.sleep(0.35)`，远超 120 ms，且 `eval_calls=1` 证明唯一一次慢评价在取消前已完成；取消前后没有再提交 live 输入。因此测试注释“Cancel while a slow evaluation is in flight; result must not resume motion”与 README“随后 cancel 立即零速，旧结果不回写；eval_calls=1 说明未重复计算”实际并未验证“旧结果不回写/取消胜出”的守卫，只是验证了取消锁存本身。
- 验收要求“覆盖慢计算期间 cloud/pose、取消、换路、换图、乱序及重启”，本提交无任何慢计算期间 cloud/pose、换路、换图、乱序、重启的自动化负控；故障/停车与排队旧作业叠加也无测试；取消延迟只用了固定 `sleep(0.2)` 后发令判零，未测取消到零速时延。
- 验收要求“记录回调与源龄 P95/P99、锁等待、取消延迟实测并据此给出是否需进程或 C++ 结论”。实际只记录一次 `async_live_callback_ms`（1.667/1.829 ms）与 `eval_calls=1`，无 P95/P99 分布、无源龄分布、无锁等待测量、无取消延迟读数；README“当前回调/P99 与锁等待已远低于 1s 源龄门限”“本轮不需进程拆分或 C++ 重写”的结论缺少卡面要求的数据依据。
- 由于全套 97 条既有桥契约测试默认 `live_compute_async=False`，默认开启的异步路径只由这一条未覆盖守卫的测试间接覆盖，无法证明异步默认实现保持 T-02/T-03 既有安全语义（单格变化立即阻断、故障 hold、重放/乱序忽略、版本/代次错配拒绝、时效/租约门控等）。

### D4（范围/验收缺口）“耗时计算移出 ROS 回调与共享锁”未全量达成

- 已迁移的是实时快照/心跳评价（`on_live_snapshot`/`on_live_observation` -> worker），该部分回调非阻塞与评价移出共享 `lock` 成立（worker 慢计算期间只持 `live_feed_lock`，不再被 ROS 回调争用）。
- 但 `on_route` 仍在 ROS 回调内同步执行 `view_path_error` 与 `live_path_error`；`on_goal`、`publish_reference`、`on_goal_task` 在持有共享 `lock` 时调用 `_dynamic_error`；`on_scan_cmd` 仍于回调内执行 `_dynamic_error`（虽在锁外）。按卡面“将耗时计算移出 ROS 回调与共享锁”的字面验收未完全闭合，且未在 README 如实列为未完成范围（README 只在残余提了 `local_native` 与 P95/P99）。

## 5. 未覆盖项评估（阻断 or 残余）

- **未验新几何沿用旧许可 / 结果代次原子匹配**：阻断（D1/D2），属本卡核心安全验收，不是残余。
- **慢计算期间取消/换路/换图/乱序/重启负控缺失**：阻断（D3 与 D1/D2 直接相关）；补齐代码修复后必须补自动化测试，不能仅记残余。
- **取消/故障/停车不可覆盖**：阻断（D2），状态/原因/租约可被旧作业覆盖回写。
- **P95/P99 全分布、源龄、锁等待、取消延迟实测**：验收证据阻断项（D3）；即使代码修复，也需按卡面补分布读数和据此的结论依据。
- **local_native 回调异步**：按本卡实际实现重心可记为残余（未改 `local_native`，README 已注明既有 PlannerWorker/发布锁内 `check_active_route`），但不构成“本卡已覆盖”；若按验收字面则需补测或明确缩减卡面。
- **异步 worker 在默认路径下既有语义回归**：阻断（D1/D3），需用默认异步参数复跑/扩展既有几何变化、故障、重放、取消、时效测试。
- **`on_route`/`on_goal` 等剩余同步重计算**：至少为范围验收缺口（D4），应补搬移或明确本卡只覆盖 live 评价的回调异步化并回写计划/判据。

## 6. 非阻断备注与残余

1. `test_latest_only_worker_drops_queued_requests` 中慢 handler 的 `gate.wait(2.0)` 与 `wait_idle(2.0)` 截止时间几乎相同且 `gate.set()` 在 `wait_idle` 之后才调用；该测试实际依赖 gate 先超时，存在时序竞态与约 2 s 固定耗时，建议改为 `gate.set()` 在等待前由另一线程触发或使用更短可控超时。
2. `LatestOnlyWorker._run` 只有 `try/finally` 没有捕获 handler 异常；`_handler` 任何未预期异常都会终止唯一 worker 线程且无重启，之后新提交只积压、`wait_idle` 失败，实时评价静默停止直到租约过期。建议捕获异常并保持 worker 存活或转为显式故障锁存。
3. `on_live_observation` 按订阅话题而非消息 schema 选择 lane（快照若从 observation 话题到达会进入 `live` lane，可能被同 lane 心跳覆盖）；建议按解析后的 schema 或明确约定 lane。
4. README“取消/停车/故障/block 都会递增 epoch”与“旧结果与输入代次不匹配时直接丢弃”需收窄到代码实际范围（`_latch_route_error` 未递增；异常/changed/legacy 分支未守卫；守卫仅成功发布且在锁外比较）。
5. 仅 x86 受控容器测试与静态夹具；真机与 ARM **NOT_RUN**，未新增 Gazebo 运行（README 已如实注明）。

## 7. 最终判定

**FAIL**。提交 `83b5c263853fa1e108972f4e3909611447ef6c29` 实现了 `LatestOnlyWorker`（单 worker、不可变原始消息、按 lane 只留最新、snapshot 优先）与 live 快照/心跳回调的异步提交，回调耗时实测与 98 tests 读数可复现；但默认异步路径在新 live 输入未验期间仍会沿用旧许可发令，token/epoch 在输入提交时机、原子性、错误/changed/legacy 分支及地图/路由故障失效上均不完整，取消/故障/停车可被排队旧作业回写或覆盖原因，且新增慢计算测试并未真正构造“慢计算在飞时取消/旧结果回写”，验收要求的 P95/P99/源龄/锁等待/取消延迟与换路/换图/乱序/重启慢计算负控均缺失。上述 D1–D3（及 D4 范围缺口）构成阻断性缺陷，需修复并补齐自动化与实测读数后重提复核。
