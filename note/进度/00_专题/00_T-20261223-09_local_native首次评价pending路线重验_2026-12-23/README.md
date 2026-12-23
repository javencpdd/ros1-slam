# T-20261223-09：local_native 首次 live 评价 pending 路线暂存重验、仿真就绪门与诊断

> 边界：仅 x86 仿真与受控测试；真机与 ARM **NOT_RUN**；仅本地提交，不 push；未触碰既有他人改动（`navigation/platform/nav_bt/trees/navigate_with_planner.xml`、`docs/architecture/`）。

## 1. 首帧 HOLD 子因核实与根因

- 复现（诊断字段先落地后、pending 修复前）：`run-20261223-200611-9bc51e`（固定 `two_floor_upper_detour`，Support + `local_native`），主控在任务运行中持续采集 `/nav/local/status`（紧凑窗口见 `evidence/runtime/diagnose_first_hold/first_hold_window.json`）。
- 首帧 HOLD 子因：**心跳先于几何快照到达**。`LiveObservationFeed.on_heartbeat` 在无 snapshot 时抛 `E_TRAV_LIVE_SNAPSHOT_MISSING`（保存 pending heartbeat）；local 共享态写入 `live_evaluation={'status':'hold','reason':'E_TRAV_LIVE_SNAPSHOT_MISSING'}`、`live_runtime=None`。探针在 `ros_time≈3.24–3.28 s` 连续看到 `live.ready=false / evaluation_status=hold / evaluation_reason=E_TRAV_LIVE_SNAPSHOT_MISSING / heartbeat_seq=null / seen_ready=false`。
- 快照随后到达，`on_live_snapshot` 立即用 pending heartbeat 做几何评价（本次 `evaluation_ms=312.333`、`evaluate_calls=1`）；**Route 恰好在这段恢复窗口内到达**（`reference_error_at=3.304`），`accept_route` 调用一次 `_live_error()` 得到 `E_TRAV_LIVE_HOLD` 并 `_reject` 永久写 `reference_error`。评价随后变 `ready=true, heartbeat_seq=1`，但旧实现没有 pending 重试，导致 180 s 超时（原 `run-20261223-171047-6013f6` trace 8635/8680 条 `E_LOCAL_NOT_READY + reference_error=E_TRAV_LIVE_HOLD`）。
- 修复前诊断运行已用 T-08 停止接口收尾（`stop.json`）。

## 2. 实现

- `navigation/algorithms/planning/local/3d/local_native/route_execution.py`
  - `accept_route()` 调整校验顺序：结构/类型/map/validity/view → capability → identity/revoked → support/target → 最后 `_live_gate()`，确保地图/能力/过期/身份等在进入 pending 前 fail-closed；
  - `_live_gate()` 仅当 `live_seen_ready=false` 且错误是首次评价可恢复状态（未收到评价、`awaiting_heartbeat`、`E_TRAV_LIVE_SNAPSHOT_MISSING`，且无 stale/packet_lost/clock_regressed/fault）时返回 recoverable；其它 HOLD/真实故障/不匹配返回明确码与 detail；
  - 单槽有界 pending：`_store_pending()` 只保存最新一条 Route，`pending_deadline = min(now + live_pending_max_s(默认 5.0 s), route.valid_until)`；保持 `goal=None`（控制输出零速）、`reference_pending=True`、`reference_error_detail='pending:<subreason>'`，不锁存 `stop_latched`；
  - `retry_pending_route()` 每控制周期由 `advance_route()` 调用：仍 pending 则保留原 deadline；ready 后调用 `accept_route(..., internal_retry=True)` **完整重验**（时效/地图/视图/能力/身份/支撑/target/live cells）后再 `accept_goal`；到 deadline 或任何重验失败调用 `_reject` 清 pending 并给出明确码/详情（`pending_timeout:<subreason>` / `E_LOCAL_REFERENCE_EXPIRED` 等）；
  - 替换/取消/地图/定位：新 Route 校验期间保留 `pending_before`，陈旧/冲突/无效替换由 `_reject` 撤销 pending `goal_seq` 后清 pending（`E_LOCAL_STALE_TASK_VERSION` 等）；成功替换覆盖为最新 route；`cancel_pending()`/`on_map`/`on_localization(false)`/`drop_task_on_pose_invalid`/JSON 错误均撤销并清 pending；
  - `live_diagnostics()` 统一产出 `ready/error/subreason/evaluation_status/evaluation_reason/heartbeat_seq/source_stamp/evaluated_at/evaluation_wall_at/evaluation_ms/evaluate_calls/reused/seen_ready/fault/stale/packet_lost/clock_regressed/pending/pending_age_s/pending_deadline/pending_detail/reference_pending`；`_reject` 记录 `reference_error_detail`。
- `navigation/algorithms/planning/local/3d/local_native/ros_node.py` & `ros_node_control.py`
  - live 回调记录 `seen_ready`、`live_evaluation_ms`（含对 pending heartbeat 的几何评价耗时）、`evaluate_calls`、`reused`、last_error/detail；新增参数 `~live_pending_max_s`（默认 5.0 s，正有限校验）；
  - `shared` 增加 pending/live 诊断字段；path 参考经 `accept_route` 在保留 pending_before 的情况下完成校验，拒绝/陈旧替换时 `_reject` 撤销 pending 的 `goal_seq` 并清 pending；非 path/JSON 失败/取消/地图变化/定位失效也撤销并清除 pending（`revoke_pending`/`clear_pending(revoke=True)`），旧路线重发不可复活；
  - `/nav/local/status` 新增 `reference_pending`、`reference_error_detail`、`live` 诊断对象（控制 tick 内用当前 ROS/wall 时钟计算）。
- `navigation/platform/nav_platform/framework/nodes/app_runner_execute.py` & `app_runner.py`
  - 仿真下发前有界就绪门：`wait_live_ready()` 状态驱动轮询（非固定延时），要求 local status `live.ready=true` 且 `heartbeat_seq>=1`；超时（默认 10 s，可用 `NAV_LIVE_READY_WAIT_S`）抛 `live terrain observation not ready before dispatch: subreason=... error=... heartbeat_seq=... evaluation_ms=... waited=...`，成功结果写入 `result['live_ready_dispatch']`；
  - `local_failfast()` 支持持续终态 `reference_error`（`reference_pending=false`）2 s 宽限后早失败，并输出 `detail` 与 `live subreason/heartbeat_seq/evaluation_ms`；pending 期间不触发 fail-fast，超时变终态后触发；不放宽既有 `LOCAL_FAILFAST_REASONS`；
  - `app_runner.py` façade 导出 `live_ready_status`/`wait_live_ready`/`LIVE_READY_WAIT_S` 供测试。
- 测试：
  - 新增 `navigation/algorithms/planning/local/3d/local_native/tests/test_live_pending_route.py`（19 项）：心跳先于快照（`E_TRAV_LIVE_SNAPSHOT_MISSING`）pending→ready 接受、快照先到 `awaiting_heartbeat`、先于任何 live 证据（`no_evaluation`）pending、ready 前重试保持同 deadline；超时拒绝且 ready 后不复活、路由有效期过期不复活、真实 live 故障（`observation_expired` / `packet_lost+packet_gap`）拒绝不复活、取消清 pending 不复活、地图/能力不匹配拒绝不复活、旧 `goal_seq` 不能替换 pending、新无效（过期）route 清 pending 不复活旧 route、新有效 route 替换后仅执行新 route；陈旧帧/过期新帧/畸形参考清 pending 并撤销旧 seq、重发旧 route 得 `E_LOCAL_TASK_REVOKED`、`live_pending_max_s` 覆盖与 ros_node 接线断言；`live_diagnostics` 子因/心跳序号/评价耗时断言。
  - `navigation/platform/nav_platform/framework/tests/test_app_health.py` 新增 pending/终态 fail-fast 与有界就绪门成功/超时/缺 seq 测试。

## 3. 自动化验证

| 套件 | 结果 | 日志 |
| --- | --- | --- |
| traversability 全量 `tests/` | **106 tests OK**, rc=0（21.706 s） | `evidence/tests/traversability.txt` |
| local_native 核心（含新增 `test_live_pending_route` 19 项） | **94 tests OK**, rc=0 | `evidence/tests/local_native_core.txt` |
| local_native 全目录 discover | **264 tests, 10 failures + 5 errors**（均既有 `test_contact_egress.py`/`test_execution.py` 夹具，较前卡 245/10F/5E 同基线，新增 19 项全过） | `evidence/tests/local_native_full_baseline.txt` |
| platform `test_app_health.py` + `test_live_fixture_publisher.py` | **7 tests OK**, rc=0 | `evidence/tests/platform.txt` |

- 固定工作区重建：`python3 scripts/dev/dev.py build` rc=0；修改的 5 个运行时文件源/安装副本 sha256 全部一致（`evidence/runtime/install_hash_check.txt`，含 `route_execution.py`、`ros_node.py`、`ros_node_control.py`、`app_runner_execute.py`、`app_runner.py`）。
- 文档门禁基线（新 note 暂存后重跑，日志见 `evidence/tests/docs_check.txt`、`docs_lint.txt`）：`docs --check` rc=5，仅既有 `note/索引/计划书代际对照.md` 过期；`lint` rc=5，断链 51（既有）/ 孤儿 76（既有 72 + 本专题 README、round1 报告、attempts r2 FAIL 报告与 round3 报告共 4 份未建入口）/ 戳失真 33（既有）/ 空件 0 / 同名 5 组（新增 attempts r2 FAIL 与既有同名报告成组）；未修改既有基线。

## 4. 运行态验证（x86 仿真）

### 4.1 `two_floor_upstairs` 回归（Support + local_native）

- 运行 `run-20261223-204440-b45b27`：`ok=true, app_rc=0, validation_error=null`；`live_ready_dispatch` 等待 0.501 s 后 `ready=true, heartbeat_seq=1, evaluation_ms=151.23`；`local_trajectory.reason=arrived`、到达 `26.791 s`、`carrier_final=[-5.7076,1.1,1.1]`；`local_status_transitions.json` 显示 live ready 后正常 `track`（`arrived` 见 `result.app.json`/`run.log` 的 `local_trajectory` 与 checks），无 `reference_error/pending`。证据 `evidence/runtime/upstairs_after_fix/`。

### 4.2 `two_floor_upper_detour`（原 Support + local_native 复跑）

- 修复前（`run-20261223-171047-6013f6`）：Route 在首帧 live pending 被永久拒收，机器人不动 180 s 超时。
- 修复后 `run-20261223-204527-7c72ce`：
  - 首帧 live 就绪门通过：`live_ready_dispatch.ok=true, waited_s=0.503, heartbeat_seq=1, evaluation_ms=167.978`；
  - Route 被接受（`local_status.reference` 含 `path/route_id=op-1, state=running, waypoint_index=0, surface_id=upper_floor`，`reference_error=null, reference_pending=false`，`live.ready=true, subreason=ok`）；
  - 随后 local_native 对首段 `start=(-4.5,-3.0,1.1) → goal=(-4.9,-2.5,1.1)` 给出**持续终态拒收** `E_LOCAL_NO_ROUTE: no collision-free, supported progress within horizon`（`obs=0`）；app_runner 按新增 fail-fast 在 20 s 内（20:45:27→20:45:47）以明确错误退出：
    `local planner refused: E_LOCAL_NO_ROUTE | ... | live subreason=ok heartbeat_seq=4 evaluation_ms=0.134`，不再卡到 180 s，返回码仍为 6。
  - 该 `E_LOCAL_NO_ROUTE` 是独立于 live pending 的既有安全几何拒收，未放宽门槛掩盖：离线复现（`evidence/runtime/upper_detour_after_fix/no_route_cause.json`）显示 view 限制 `circumscribed_radius_m=0.363593` 与 local_native 默认 `clearance_m=0.2`（view `lateral_margin_m=0.1`，取 `max(0.2,0.1)=0.2`）合计 `0.563593 m`，起点到 `upper_rail_south` 障碍最小 x 距离仅 `0.4 m`；默认无 view 配置可规划，带 view 的 local_native 按安全门槛拒绝。本卡未改安全阈值、未切 `scan_planner`、未用延时；如需该用例到达，应另案评估 footprint 级碰撞/任务起点几何（非本卡授权面）。
- 证据 `evidence/runtime/upper_detour_after_fix/`（dispatch/run/result/result.app/状态转换/根因 JSON）。

## 5. 残余与边界

- `upper_detour` 现在不再因首帧 live pending 卡死；因上述既有安全几何约束仍以 `E_LOCAL_NO_ROUTE` fail-fast，未到达目标；`upstairs` 回归到达。
- `live_pending_max_s` 默认 5 s，可在 launch 参数覆盖；pending 期间不重评估旧许可、不设 `stop_latched`，零速由无 goal/正常控制路径保证。
- 仍保留既有 `local_native` 全目录 `test_contact_egress.py`/`test_execution.py` 10F/5E 夹具基线失败（与 T-20261223-06 同口径，未扩大修改）。
- 真机与 ARM **NOT_RUN**；不 push；未触碰既有他人改动。

## 6. 独立 L1 复核

- Round1（`L1_独立复核报告.md`，提交 `232c517e`）：**FAIL**；阻断：`accept_reference` 提前清 pending 使身份校验失效、cancel/定位失效未撤销 pending goal_seq、`live_pending_max_s` 未写入 shared。
- Round2（`evidence/attempts/L1_独立复核报告_r2_FAIL.md`，提交 `8ba1012b`）：**FAIL**；阻断 2/3 已关闭，但陈旧/过期/畸形/非 path 帧仍无撤销清 pending，旧 route 重发可执行；另有 pending max 测试未捕获接线。
- Round3（`L1_独立复核报告_r3.md`，提交 `57fcec69`）：**PASS**；确认 `accept_route` 校验期间保留 pending、`_reject`/reject/非 path/JSON/cancel/map/localization/timeout/fault 全部撤销并清 pending，只读探针 10/10 场景旧 route 重发均 `E_LOCAL_TASK_REVOKED`、新有效替换仅执行新 route；只读复跑 traversability 106 OK、local_native 核心 94 OK、全量 264（10F+5E 既有）、platform 7 OK、pitfall ok、5 文件源/安装哈希一致、upstairs/upper 证据与 README 一致；未放宽安全门槛、未切规划器。
- 尚存非阻断残余（详见 r3 报告）：`route_execution=False` 的非目标分支成功接受后未清 pending（生产配置强制 `route_execution=True`）；`live_pending_max_s` 接线断言为源码子串检查；`upper_detour` 仍因既有安全几何 `E_LOCAL_NO_ROUTE` 未到达；local_native 全目录既有 10F/5E 夹具基线；真机/ARM NOT_RUN、不 push。
