# T-20261223-06：SCAN 桥异步实时评价 pending 误锁存修复

> 边界：仅 x86 受控测试与 `sim-viz` 仿真；真机与 ARM **NOT_RUN**；不 push；未触碰他人改动。

## 1. 根因与失败基线

- Console 失败跑 `run-20261223-142008-bb56bb`（`two_floor_upstairs`，窗口 `T20261219-BT-upstairs`，rc=6）：`scan_local_bridge` 在异步实时评价 pending 期间，`_submit_live_job` 把 `live_evaluation` 改写成 `{'status':'hold','reason':'live_compute_pending'}` 并清空 `live_runtime`；命令回调 `_dynamic_error` 返回 `E_TRAV_LIVE_HOLD`；`on_scan_cmd` 将这次瞬时等待当成真实故障调用 `_hold()`，置 `stop_latched=True`、推进 `revoked_goal_seq` 且递增 `live_job_epoch`。在飞 worker 结果随后被 epoch 守卫丢弃，桥永久停在 `E_TRAV_LIVE_HOLD`（失败基线证据：`evidence/failure/`、`evidence/trace_comparison.json`）。
- 失败基线读数：`local_status` 共 17213 条，其中 `E_TRAV_LIVE_HOLD` 16933 条；track 只到 ros 14.605 s，非零命令止于 14.733 s，此后 `E_TRAV_LIVE_HOLD` 连续 14.740→182.965 s（168.225 s，16853 条）直到超时；`carrier_final=[2.663,1.082,0.22]`，`local_arrived=false`、`carrier_at_local_goal=false`、`validation_error="unexpected app subprocess return code: 6"`。10 MB 失败 trace 未复制入仓，原路径见 `evidence/failure/fail.result.json` 的 `files.trace`，sha256 记在 `trace_comparison.json`（`4a8d3a7a…ce1`）。

## 2. 实现

- `navigation/algorithms/planning/local/3d/scan_planner/plan_manage/scripts/scan_local_bridge.py`：
  - 新增 `live_compute_pending` 状态；`_submit_live_job` 只置 pending，不再覆盖旧 `live_evaluation/live_runtime`，旧许可在 pending 期间经命令前 `_dynamic_error`、`on_scan_cmd` 锁内 runtime 复核、`publish_reference`、`on_goal/on_goal_task/on_route` tracking 判定一律不可用（零速/不发布 tracking）。
  - 新增 `_transient_hold(code)` 与线程局部 `gate_context.pending` / `_pending_gate`：pending 引起的 `E_TRAV_LIVE_HOLD` 仅发布零速和 `stop=True` 状态，不写 `stop_latched`/`stop_reason`/`route_error`，不推进 `revoked_goal_seq`，不递增 `live_job_epoch`；worker 完成后结果仍凭当前 token/epoch 生效并恢复 `track`。
  - `_clear_live_pending` 仅允许当前 worker（或同步模式）清理 pending；旧 token/epoch 的 worker 不能清 pending 或回写状态；普通心跳乱序/重复 `stale_replay` 只清 pending 不刷新旧许可。
  - 真实故障/取消/几何变化/换路等保持既有锁存：`_hold`、`_block`、`_latch_route_error`、`_reject_live_error`、`on_cancel` 仍递增 epoch 并清 pending；`on_route` 在 pending 时保留路线但置 `route_error=E_TRAV_LIVE_HOLD` 并零速，下一次心跳生效后经 `waiting` 分支恢复 tracking。`on_route` 接受路线仍递增 epoch 使旧在飞任务失效（与既有语义一致）。
- `navigation/algorithms/common/traversability/tests/test_scan_bridge_contract.py` 新增 3 个回归：
  - `test_async_same_geometry_heartbeat_pending_does_not_latch_stop`：track 后阻塞同几何心跳使 pending；连续命令断言 `E_TRAV_LIVE_HOLD` + `stop=True` + 零速；释放 worker 后轮询恢复 `track` 与非零速度且 `stop=False`（旧许可在 pending 期间未被沿用，worker 未被作废）。
  - `test_async_pending_fault_heartbeat_still_latches_hold`：pending 中收到故障心跳（`clock_regressed`），释放后正常心跳仍保持 hold/零速/锁存，故障不被洗掉。
  - `test_async_route_during_pending_holds_until_next_heartbeat`：pending 中到达新路线，状态 hold/零速但不锁存；旧 worker（epoch 已失效）释放后仍 hold；下一次心跳后恢复 `track`。

## 3. 自动化验证（sim-viz 容器）

| 套件 | 结果 | 日志 |
| --- | --- | --- |
| traversability 全量（含新增 3 项异步 pending 回归） | 106 tests OK, rc=0（25.547 s） | `evidence/tests/traversability.txt` |
| local_native 核心 `tests/test_local_native.py` | 32 tests OK, rc=0（3.563 s） | `evidence/tests/local_native.txt` |
| platform 5 套件（publisher/preflight/app_health/carrier_mode/scan_local_role） | 1+9+4+16+3 tests 全 OK, rc=0 | `evidence/tests/platform.txt` |
| 负控：HEAD 旧桥（`ec3b1ee7…68e3`）跑同一 31 项契约测试 | 2 failures（两个 pending 恢复用例永久 `E_TRAV_LIVE_HOLD`），rc=1；故障锁存用例保持通过 | `evidence/tests/negative_control_head.txt` |

- 复现命令：`python3 scripts/dev/dev.py test navigation/algorithms/common/traversability/tests`；`... local_native/tests/test_local_native.py`；`... platform/.../test_live_fixture_publisher.py ...`（完整命令行见日志首行）。
- 开发中一次全量重跑出现既有 `test_6000_cells_100_heartbeats_do_not_rescan_route_or_bspline` 因 1 s 墙钟新鲜度偶发 `E_LOCAL_LOCALIZATION`，紧接重跑与归档前重跑均 106 tests OK（25.843 s / 25.547 s）；未改该既有用例。
- 既有整套 `local_native/tests` 目录仍会因 `test_contact_egress.py`/`test_execution.py` 夹具失败（245 tests：10 failures + 5 errors，见 `evidence/tests/local_native_full_directory_baseline.txt`）；前卡（T-20261221-04）已按同一口径排除这两个夹具专项，本卡回归采用既有核心 `test_local_native.py` 32 OK。

## 4. x86 two_floor_upstairs 仿真验证

- 窗口 `T20261219-BT-upstairs`（`two_floor_nav case=upstairs orchestrator=bt`），`sim-viz` 容器内 headless、`--algorithm pct --local scan_planner --bt-tree navigate_with_planner.xml --execute`，启用同一 `open.x86_sim.v1.json` 视图、`lite3_robot_v2.json` profile、`lite3_x86_sim_policy.json` 策略与 `--traversability-scenario two_floor_nav`；仅输出目录改为 `data/console/scenario_runs/run-20261223-144151-t06r1`（完整命令见 `evidence/runtime/run_command.txt`）。
- 通过读数：`pass.result.json ok=true, preflight_rc=0, app_rc=0, validation.ok=true`；`sim_final.log` 第 2 行 `validation_error=null` 且 `SIM_RC=0`；六项 checks 全 true（`local_arrived=true`、`carrier_at_local_goal=true`）；`local_trajectory.reason=arrived`，到达时间 40.444 s；`carrier_final=[-5.82786,1.09984,1.1]`；trace 8193 events，`capture_ok=true`，无错误。
- 轨迹对照（`evidence/trace_comparison.json`）：`E_TRAV_LIVE_HOLD` 共 97 条，仅 7 段短瞬态（启动等待 0.387 s + 运行中 6 段均为 ≤0.101 s，最晚到 37.643 s），每段后恢复 `track`；`track` 1429 条（6.243→40.447 s），非零命令 1624 条（6.584→40.434 s），`arrived` 21 条（40.450→40.646 s）；不再出现失败基线的永久锁存。
- 证据：`evidence/runtime/`（结果摘要、app、preflight、2.0 MB trace、桥日志、run_command）；失败对照 `evidence/failure/`（结果、app、live、桥日志、Console 元数据）。

## 5. 固定工作区构建与安装哈希

- `python3 scripts/dev/dev.py build` rc=0，固定工作区 `/data/ros1-slam/ws/install` 重建完成；日志尾部见 `evidence/build_tail.txt`。
- 源码与两个安装副本 sha256 逐项一致：`cf911e31cb96c4124cf78751af64bfd562fbdba35383f3299a0f96e1313682d4`（`evidence/install_hash_check.txt`）；仿真实际使用该安装副本。固定工作区宿主机路径 `/data/ros1-slam/ws/install` 对应容器内 `/opt/ros1-slam/ws/install`（构建日志 `evidence/build_tail.txt` 使用容器内路径）。

## 6. 残余与边界

- 真机与 ARM **NOT_RUN**；不 push；仅 x86 受控测试与 `sim-viz` 仿真。
- 既有 `local_native/tests` 夹具专项失败与上述测试偶发时间窗为既有/环境事项，未在本卡扩大范围修改；本卡验收回归文件均通过（traversability 106 OK / local_native 核心 32 OK）。
- 发布夹具几何仍为静态视图回放；本轮未新增其他场景/算法（如 local_native、其他地形）的仿真验证。
