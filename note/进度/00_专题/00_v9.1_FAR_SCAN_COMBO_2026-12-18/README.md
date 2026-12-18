# T-20261218-07 · FAR 全局规划与 SCAN 局部规划组合实跑

> 最新更新时间：2026-12-18；负责人：qoder；边界：仅 x86 仿真与仓内代码/证据；真机 / ARM **NOT_RUN**；只 commit 不 push；未改上游 `scan_planner` 源码、未改判据阈值与旧失败证据。

## 1. 组合改动

目标：停止以 `local_native` 作为 FAR 的测试局部规划器，改为 **FAR 全局 + `scan_planner` 局部**，在 M1 仿真复跑官方案例。

- 新增 `navigation/algorithms/planning/local/spatial/scan/scripts/far_scan_bridge.py`：
  - 订阅 FAR 的 `/nav/3d/global/path`（FAR 的 `[pose, waypoint]` 两点/滚动路径）；
  - 设置 `path_z=0.0` 将路径压到 SCAN 参考路径所需的平面，发布 `/initial_path` 给 `scan_planner`（`navi_mode=3` REFERENCE_PATH）；
  - 在 FAR 航点变化（≥0.10 m）时同步发布 `/scan_planner/goal` 给 `scan_arrival_monitor`；起点移动时按 1 s 节流刷新 `/initial_path`；纯函数含单测。
  - 不改 `scan_planner` 上游五包与 `/scan` 壳包既有 `scan_bt_bridge.py`。
- 新增 `navigation/robots/bringup/launch/scan_far_sim.launch`：
  - 链路：`m2_gazebo` → `m2_mapping(super_lio)` → `mcl_3dl` → `localization_source(mcl_3dl,mcl)` → `global_far`（`terrain_ground_z=0.0`、`terrain_flatten=false`、`path_z=0.0`）→ `far_scan_bridge` → `70_scan(navi_mode=3, ground_filter=true)` → `60_safety(mux)` → `bt_console`；
  - **不启动 `local_native`/`path_goal3d`，不消费 `/nav_support_map`**；历史 FAR+`local_native` 图保持不动供旧证据回溯；
  - BT `arrival_topic=/robot/scan/arrived`：SCAN 的 `closed_loop_controller` 在 `finish_dist=0.15` 附近停机，若 BT 用 pose `0.05 m` 判到达会与 SCAN 停车距离不匹配（首轮实跑复现）；改为 SCAN 既有到达信号（`tol_arrive=0.20 m`、`settle_s=1.0`），`p4_nav_probe` 仍独立要求 GT ≤0.15 m；
  - `waypoint_timeout_s=300`：规避首轮实跑暴露的 FAR 适配器 stale 支路 `_seq, frame = state.request_cancel(...)` 覆盖 `frame` 变量导致后续 `E_FAR_TERRAIN` 的既有缺陷（根因修复另切片）；
  - `map_pcd` 由调用方传入 map 系 MCL 地图 PCD（本次由 `prepare_map_pcd.py --transform 0,0,0.45,0,15` 从 `data/maps/collections/m1_world_20261211_175756/scan.pcd` 生成 `/tmp/m1_map.pcd`）。
- 新增 `navigation/algorithms/planning/local/spatial/scan/verify/v_scan_far.sh`（可复跑 harness）与 `verify/test_far_scan_bridge.py`（10 项纯函数检查）；`scan/CMakeLists.txt` 登记 `far_scan_bridge.py` 安装，`scan/README.md` 登记入口。

## 2. 最终实跑（x86 仿真，PASS）

- 环境：容器 `ros1-slam-sim`（镜像 `ros1-slam:noetic-sim`，canonical 目标安装代际 `d76385a5…`），隔离 `ROS_MASTER_URI=11323` / `GAZEBO_MASTER_URI=11355`，世界 `m1_world`；目标官方案例 `goal=(-0.85,-1.25,0)`（`frame=map`）；探针 `scripts/verify/p4_nav_probe.py --duration 70 --pose-topic /nav/local/pose`；BT 目标 `scripts/verify/bt_goal_once.py`；单次 `v_scan_far.sh` 实跑。
- 结果：**`verdict=PASS`**
  - `bt_outcome=reached`、`bt_arrived=true`、`bt_path_state=ready`、`/robot/scan/arrived=True`；
  - `est_dist_to_goal_m=0.1685`（探针阈值 0.50 m）、`gt_dist_to_goal_m=0.0976`（到达阈值 0.15 m）；
  - `est_travel_m=1.4656`、`gt_travel_m=1.4307`、`max_speed_mps=0.3`、`speed_frames=101`、`cmd_frames=640`、`max_cmd_gap_s=0.139`；checks 全 true；
  - `/nav/3d/global/status`：`ok=true, points=16, arrived=true, rejected_results=0, invalidations=0`。
- 证据：`probe.json`、`goal.json`、`status.txt`、`bridge.log`、`nodes.txt`、`harness.log`、`harness_stdout.txt`、`stack.log.gz`、`unit_tests.txt`、`existing_scan_bridge_test.txt`。
- 首轮/中间试跑（诊断，未作为结论）：首轮同样把机器人开到 GT 距目标 0.1013 m，但 BT pose 0.05 m 到达门未触发且 FAR stale 覆盖 `frame` 报 `E_FAR_TERRAIN`；第二轮切换 BT 外部到达信号时出现一次 FAR 身份时钟瞬时拒绝（`E_FAR_REFERENCE_RESULT`），后续按最终配置复跑 PASS。上述既有 FAR 适配器缺陷已在 §1 记录为后续切片，不在本卡扩大改 `far_node.py` 作用域。

## 3. 验证与边界

- `test_far_scan_bridge.py`：10/10 PASS（`unit_tests.txt`）；`navigation/algorithms/planning/local/spatial/scan/verify/test_scan_bt_bridge.py`：既有 19/19 PASS（`existing_scan_bridge_test.txt`）；`py_compile` 与 `bash -n v_scan_far.sh` rc=0。
- 只跑 x86 仿真；未启动真机/ARM、未重建镜像/安装代际；`scan_planner` 上游源码与 `note/` 旧失败证据未改；未改正式判据/阈值。历史 `graph_3d_m1_*_far.yaml`（FAR+local_native）保留，不被本卡删除。
- 本卡不宣称将此组合纳入 R5-01 正式验收或替换 Console 场景目录；它只验证“FAR 全局 + SCAN 局部”在 M1 官方案例上的可运行性。

## 4. 复跑命令

```bash
# 在具备目标安装与 m1 夹具的 ROS1 容器内（例：ros1-slam-sim）：
ROOT=/opt/ros1-slam
FAR_SCAN_ROOT=$ROOT \
FAR_SCAN_RUN=/tmp/far_scan_run \
FAR_SCAN_ROS_PORT=11323 FAR_SCAN_GAZEBO_PORT=11355 \
bash "$ROOT/navigation/algorithms/planning/local/spatial/scan/verify/v_scan_far.sh"
# 默认端口 11313/11345；map_pcd 缺省从 m1 collection 生成 /tmp/m1_map.pcd
```
