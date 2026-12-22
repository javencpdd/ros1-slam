# T-20261223-01 方案一：仿真几何数据与轻量心跳分离

> 最新更新时间：2026-12-23 CST。边界：仅 x86 仿真与受控测试；真机与 ARM **NOT_RUN**；不 push。发布夹具几何仍为静态视图回放，不是传感器实测证明。

## 1. 实现范围与改动

- **发布侧** `navigation/platform/nav_platform/framework/nodes/app_runner_execute.py`：新增 `LiveFixturePublisher`。首次或几何摘要变化时发布完整几何快照到 `/nav/local/terrain_observation_snapshot`（latched，支持晚订阅）；之后每次 1 Hz 仅发布轻量心跳到 `/nav/local/terrain_observation`。心跳只带 schema、发布者代次、快照版本/摘要、能力版本、来源/身份字段、时间、有效性与故障位，不带 `cells`。
- **共享协议与状态机** `navigation/algorithms/common/traversability/navigation_traversability/live.py`：新增 `SNAPSHOT_SCHEMA=terrain_observation_snapshot/v1`、`HEARTBEAT_SCHEMA=terrain_observation_heartbeat/v1`、`geometry_digest`、`build_live_snapshot`、`build_live_heartbeat`、`LiveObservationFeed`。快照验摘要并绑定地图（`map_id/map_version/frame/tf`）、能力版本（`capability_version`）与发布者代次（`publisher_generation`）；心跳逐次复核身份/摘要/版本/代次/TF、序号单调、源时间前进、有效期与故障位（`stale/packet_lost/clock_regressed/fault_reason`）。相同快照只复用几何评价结果；过期/故障只产生 hold，不清除已验证几何缓存，恢复新鲜后仍复用且不重算；几何变化或发布者重启清除缓存并要求重新评价；乱序/旧代次重放标记 `stale_replay` 供消费端忽略，其他不匹配拒绝并 fail-closed。
- **SCAN 消费端** `navigation/algorithms/planning/local/3d/scan_planner/plan_manage/scripts/scan_local_bridge.py`：订阅快照与心跳，接入 `LiveObservationFeed`；心跳仅更新实时地形评价与墙钟租约，不触碰 `cloud_at/cloud_ros_at`、`pose_*`、`localization_*`、取消与停车锁存；保留 `input_max_age_s=1.0` 与既有路线/B 样条缓存键；几何摘要变化触发新的评价与路线复验。保留旧全量观测（无 schema）兼容路径。
- **local_native 消费端** `navigation/algorithms/planning/local/3d/local_native/ros_node.py`：订阅快照与心跳，共用 `LiveObservationFeed`，保留旧全量观测兼容；不更新位姿/定位/障碍新鲜度、取消与停车锁存；`route_execution` 的命令前复核仍检查墙钟租约、ROS 时效与实时路线评价。
- **预检** `navigation/platform/nav_platform/framework/nodes/app_runner_prepare.py`：保留 `live_observation_topic` 校验并新增可选 `live_snapshot_topic` 参数保留/一致性校验（默认派生 `/nav/local/terrain_observation_snapshot`）。

## 2. 自动化验证（sim-viz 容器内，固定工作区重建后）

| 套件 | 结果 | 日志 |
| --- | --- | --- |
| traversability 全量（含新增快照/心跳协议、6000 格+100 心跳、SCAN 桥契约与 local 路线集成） | 91 tests OK, rc=0 | `evidence/tests/traversability.txt` |
| platform（publisher、preflight、app_health、carrier_mode、scan_local_role） | 各套件 rc=0（publisher 1、preflight 9、app_health 4、carrier_mode 16、scan_local_role 3） | `evidence/tests/platform.txt` |
| local_native 核心 `tests/test_local_native.py` | 32 tests OK, rc=0 | `evidence/tests/local_native.txt` |

- 固定安装树增量构建与安装：`python3 scripts/dev/dev.py build` rc=0；改动源文件与安装副本逐项 sha256 一致，见 `evidence/install_hash_check.txt`。
- 复现命令（宿主入口自动进 `sim-viz` 容器）：
  - `python3 scripts/dev/dev.py build`（固定工作区增量安装，rc=0）
  - `python3 scripts/dev/dev.py test navigation/algorithms/common/traversability/tests`（91 tests OK）
  - `python3 scripts/dev/dev.py test navigation/platform/nav_platform/framework/tests/test_live_fixture_publisher.py navigation/platform/nav_platform/framework/tests/test_traversability_preflight.py navigation/platform/nav_platform/framework/tests/test_app_health.py navigation/platform/nav_platform/framework/tests/test_app_carrier_mode.py navigation/platform/nav_platform/framework/tests/test_scan_local_role.py`（5 套件均 rc=0）
  - `python3 scripts/dev/dev.py test navigation/algorithms/planning/local/3d/local_native/tests/test_local_native.py`（32 tests OK）
- 耗时/调用计数（容器日志原文，另见 `evidence/timing.txt`）：
  - 共享协议：`live_snapshot_timing cells=6000 heartbeats=100 evaluate_calls=1 first_eval_s=0.078740 heartbeats_s=0.004533`
  - SCAN 桥端到端（含命令循环）：`scan_bridge_snapshot_timing cells=6000 heartbeats=100 evaluate_calls=0 route_live_calls=0 view_path_calls=0 elapsed_s=0.051666`（100 次同几何心跳+命令阶段相对基线增量全为 0，无全量重评、路线 live 复扫、静态/轨迹路径复扫）

## 3. 负控覆盖

- **单格变化**：共享协议测试 `test_single_cell_change_reevaluates_and_rejects_old_heartbeat` 改动单格 `unknown=True` 后要求新快照版本/摘要并重新评价一次，旧心跳重放被标记 `stale_replay`；SCAN 桥 `test_single_cell_snapshot_change_blocks_old_geometry_reuse` 在路线起始格变化后 hold/锁存且零速。
- **版本/摘要/能力/地图/代次错配**：`test_mismatched_version_digest_capability_map_and_generation` 覆盖 `snapshot_version`、`snapshot_digest`、`capability_version`、`map_id`、`publisher_generation` 错配拒用且不刷新序号/评价。SCAN 桥 `test_stale_replay_heartbeat_ignored_and_version_mismatch_holds` 覆盖版本错配 hold 零速。
- **乱序/重复**：`test_out_of_order_duplicate_and_clock_regression_do_not_refresh` 覆盖旧 seq、重复 seq、时间倒退均不刷新；SCAN 桥旧心跳重放被忽略且保持 track。
- **过期/故障**：`test_expiry_and_fault_info_hold_without_reevaluation_then_recover` 覆盖 `observation_expired`、`stale`、`packet_lost`、`clock_regressed` 全部 hold 且不增加评价次数，恢复新鲜后复用缓存；`test_heartbeat_carrying_cells_is_rejected_without_refresh` 覆盖心跳携带 `cells` 被拒。
- **重启/新代次**：`test_restart_new_generation_binds_and_old_generation_is_rejected` 覆盖新 `publisher_generation` 重新绑定/评价、旧代次心跳与旧快照重放被拒。
- **晚订阅**：`test_late_subscriber_pending_heartbeat_waits_for_snapshot`（心跳先到持有 pending、快照后到处理）与 SCAN 桥 `test_snapshot_heartbeat_late_subscriber_waits_then_tracks`。
- **真实输入陈旧/心跳不续云**：SCAN 桥 `test_heartbeat_does_not_renew_cloud_freshness_or_1s_gate` 在心跳持续更新时停止云输入并推进时间，命令仍报 `E_TRAV_INPUT_STALE` 且零速；`max_input_age_s=1.0` 未放宽。
- **local_native 实时门集成**：`test_live_snapshot_feed_reuses_geometry_but_fault_still_latches_route` 验证复用评价与故障 hold 仍撤销路线并锁存停止。

## 4. x86 受控仿真验证（启用 Traversability/live 视图）

在 `sim-viz` 容器内使用已登记的 `T20261219-BT-upstairs` 窗口目录，headless 执行（端口 11773/11774，初始窗口预检 rc=0，复用既有窗口目录仅作受控运行授权）：

```bash
python3 scripts/sim/two_floor_nav.py --case upstairs --execute \
  --window-id T20261219-BT-upstairs --local <scan_planner|local_native> \
  --traversability-view /opt/ros1-slam/subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/maps/traversability/open.x86_sim.v1.json \
  --traversability-profile /opt/ros1-slam/navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json \
  --traversability-policy /opt/ros1-slam/navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json \
  --traversability-scenario two_floor_nav \
  --port <11773|11774> --out /tmp/t20261223_sim_view/<scan_planner|local_native>.json
```

| 局部算法 | 结果 | app_rc | 到达时刻(s) | 校验与视图接线 | 证据 |
| --- | --- | --- | --- | --- | --- |
| scan_planner | ok=true, preflight_rc=0 | 0 | 38.325 | `assembly_ready/map_configured/global_path/local_arrived/carrier_at_local_goal/markers_published=true`；`validation.ok=true`；`validation_error` 缺省；trace `local_trajectory` 含 `route_id/identity/map_id/capability/traversability`（`view_id=tm-ceab888e5f5f1869`、`content_sha256=ceab888e5f5f1869...`），`local_status` 含 `track` 3371 次；master/roslaunch 记录 `require_live_terrain:=true`、`traversability_view_json` 与 `/nav/local/terrain_observation_snapshot` 的 PUB/SUB | `evidence/runtime/scan_planner.json`、`scan_planner.app.json`、`scan_planner.preflight.log`、`scan_planner.trace.json` |
| local_native | ok=true, preflight_rc=0 | 0 | 26.858 | 同上；`validation.ok=true`；`validation_error` 缺省；trace `local_status` 593 条中 539 条 `reference` 非空、0 条 `reference_error`（route_execution 视图参考实际生效），`track` 429 次；master 记录 `/nav/3d/local/local/require_live_terrain` 与 `traversability_view_json`、`/nav/local/terrain_observation_snapshot` SUB | `evidence/runtime/local_native.json`、`local_native.app.json`、`local_native.preflight.log`、`local_native.trace.json` |

原始 stdout 见 `evidence/runtime/sim_final.log`，视图绑定与 PUB/SUB 摘录/trace 计数见 `evidence/runtime/view_binding_check.txt`。两次均为声明地图 Gazebo 运动学到达实验（`scope=declared-map Gazebo kinematic planning; no physical gait`，`global_corridor_following=NOT_ESTABLISHED`），不扩展为真机/完整走廊验收。

## 5. 残余与边界

- 真机与 ARM：**NOT_RUN**。
- 旧全量观测（无 schema、带 `cells`）在两个消费端仍保留兼容分支，避免影响历史调用方；发布侧新协议始终分离快照与心跳。
- 实时地形评价仍来自 `simulation_fixture_static_geometry_heartbeat` 静态视图回放，不是传感器实测，也不证明真机能力。
- 方案二至方案四已另开串行依赖卡 `T-20261223-03`～`T-20261223-05`（A 为 `T-20261223-02`），不在本卡改动范围。
