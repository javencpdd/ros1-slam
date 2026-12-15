# T-20261215-04 旧名→新名对照表（话题、组件 ID、文件名、节点名）

> 依据总说明书 §1.2/§1.3；`v8.`→`nav.`，`lite3_/_lite3` 机器名段去除，
> 裸段 `.lite3` 按“去机器名段”删除（`nav.global_localization`、`nav.safety_arbiter`）。

## 1. 话题（物理名，层级其余逐字保留）

| 旧 | 新 | 例 |
| --- | --- | --- |
| `/v8/...` | `/nav/...` | `/v8/bt/cancel`→`/nav/bt/cancel`；`/v8/local/goal`→`/nav/local/goal` |
| `/lite3/...` | `/robot/...` | `/lite3/supervisor/hold`→`/robot/supervisor/hold`；`/lite3/liveness/m1_slam`→`/robot/liveness/m1_slam` |
| `/v8_<x>` | `/nav_<x>` | `/v8_support_map`→`/nav_support_map`；`/v8_map_status`→`/nav_map_status`；`/v8_ctl`→`/nav_ctl` |
| `/v8/cache_a/v8_map_cache/flush` | `/nav/cache_a/nav_map_cache/flush` | 段内子命名同步 |

既有无前缀契约话题（`/Odometry`、`/cloud_registered`、`/cmd_vel`、`/global_path` 等）不动；不设旧名别名、不加 relay。

## 2. 组件 ID（manifest `id`、graph/registry/configs 键）

| 旧 | 新 |
| --- | --- |
| `v8.fw.carrier_lite3` | `nav.fw.carrier` |
| `v8.fw.robot_lite3` | `nav.fw.robot` |
| `v8.fw.safety_mux_lite3` | `nav.fw.safety_mux` |
| `v8.odometry.lite3_slam` | `nav.odometry.slam` |
| `v8.global_localization.lite3` | `nav.global_localization` |
| `v8.safety_arbiter.lite3` | `nav.safety_arbiter` |
| `v8.simulator.lite3_gazebo` | `nav.simulator.gazebo` |
| 其余 `v8.*`（如 `v8.fw.map_file`、`v8.fw.bt_console`、`v8.controller.dwa_adapter`、`v8.support_graph.astar`） | `nav.*`（其余段不动） |

## 3. 文件/可执行名

| 类别 | 旧 | 新 |
| --- | --- | --- |
| registry manifest | manifest_carrier_lite3.json / manifest_robot_lite3（fixture） / manifest_safety_mux_lite3（fixture） / manifest_safety_arbiter_lite3.json / manifest_odometry_lite3_slam.json / manifest_global_localization_lite3.json / manifest_local_planner_lite3_scan.json / manifest_simulator_lite3_gazebo.json | manifest_carrier.json / manifest_robot.json / manifest_safety_mux.json / manifest_safety_arbiter.json / manifest_odometry_slam.json / manifest_global_localization.json / manifest_local_planner_scan.json / manifest_simulator_gazebo.json |
| contracts fixture | robot_lite3_design.json / robot_lite3_v2_declared.json | robot_design.json / robot_v2_declared.json |
| 可执行（CMake RENAME，T-03 漏面补完） | v8_global_planner.py / v8_path_goal.py / v8_local_planner.py | global_planner.py / path_goal.py / local_planner.py |
| 模块导入（T-03 漏面补完） | `import lite3_track` | `import track`（track.py 于 T-03 已改名，导入同步） |

## 4. 节点名与运行时前缀

| 旧 | 新 |
| --- | --- |
| v8_goal_gate / v8_hdl_status_adapter / v8_global_far / v8_map_file / v8_global_planner / v8_path_goal / v8_local_planner / v8_real_preflight_guard | goal_gate / hdl_status_adapter / global_far / map_file / global_planner / path_goal / local_planner / real_preflight_guard |
| lite3_supervisor | supervisor |
| spawn_lite3_planar | spawn_planar（Gazebo 模型名 lite3_planar 保留） |
| v8_lite3_carrier | nav_carrier |
| v8_safety_candidate_adapter / v8_localization_source / v8_delta_map / v8_native_local_planner / v8_mujoco_truth / v8_gazebo_truth / v8_group_mgr 等 | nav_*（`v8_`→`nav_`，段名不变） |
| 临时前缀 v8_nodelet_group_ / v8_param_exec_ / v8_swap_ / v8_iso_ / v8_install_ / v8_a5_gazebo_ / v8_accept_obs_ | nav_*（同名替换） |
| 探针键 v8_nodes_after / v8_nodes / alive_v8_nodes；前缀判据 `^/v8`、`startswith('/v8')` | nav_nodes_after / nav_nodes / alive_nav_nodes；`^/nav`、`startswith('/nav')` |

## 5. schema 字符串（结构不变，仅品牌 token）

`v8_port_truth/v1`→`nav_port_truth/v1`；`v8_maps/v1`→`nav_maps/v1`；
`v8_3d_runs/v1`→`nav_3d_runs/v1`；MuJoCo fixture 模型 `v8_truth_drop`→`nav_truth_drop`。

## 6. 白名单（活面允许残留，逐类）

1) 数据资产 id/文件名：`v8_m1_hdl`/`v8_m1_hdl_v1`/`v8_m1_hdl_v2`（data/maps/generated，data/ 不在卡 scope）、`lite3.pcd`/`lite3_real`/`lite3_real_v4_task`、`lite3_ceshi1006`/`lite3_1006_1759`/`lite3_mine`/`lite3_bad_backup`/`lite3_raw_master`、`lite3_turn_20261208`。
2) 硬件专名/模型：`lite3_planar`/`lite3_planar_drive`/`Lite3*.urdf`/`lite3_visual`、`lite3_ros_bridge(2)` 部署进程名、主机 `lite3-01`、`lite3.local`。
3) 历史/退役叙事（含叙述性 “v8/BT”“BT+v8 链”等架构代号字样，非标识符）：`lite3_navigation`、`lite3_costmap_layers`、`lite3_task`、`v8_algorithm`/`v8_platform`/`v8_ndt_odom`/`v8_msgs`、`v8_flat2d_*` 实验产物名、`lite3_slam`（迁移叙述）、`lite3_safety` 行、`pyst_face/syn_face/_window_receipt` 基线清单内的 `note/进度/v8/` 路径。
4) 冻结件：`scripts/verify/v3_isolation.sh`（哈希冻结，`lite3_bringup/lite3_gazebo_sim/lite3_nav/lite3_X` 为沙箱夹具 token）、`nav_isolation` 批准快照。
5) 研究代号：`a5_v8x1_*`。
6) 协议/接口名：`lite3_console_mission/v1`（console 任务载荷 schema，按“不改协议 schema”保留）、环境变量 `V8_SIM_ROOT`/`V8_CONSOLE_ROOT`/`V8_PROBE`/`V8_SIM_LAUNCH`（既有外部接口名）、计划书版本号 `v8.1`。
7) 范围外：`note/计划书v9.1/`、`note/05` 历史证据段、`note/进度/`（除 00_专题 本卡目录）历史面。
8) 历史路径引用（非话题/ID，正文保留）：`note/进度/v8/`、`note/计划书v8/`、`00_专题/v8_map_loc_*`、
   `ws/src/.../v8_*`（v8_platform/v8_algorithm/v8_ndt_odom/v8_msgs 等旧目录）。
