# 系统架构 · 证据索引

> 代码基线：`06ad7450`（2026-12-22）。生成：2026-12-22。方法：只读静态追踪代码/launch/README/package 清单；未运行仿真。

## 1. 口径

- **current**：当前仓库代码、当前 launch 与当前源码分层；FAR/SCAN-BT/P4 HDL suite 已退役，不在 current 图内。
- **confidence**：`high`＝代码/launch/README 直接证据；`medium`＝代码入口与结构明确，但未逐行审计实现；`low/unknown` 未使用。
- 图中节点 `id` 与 DOT/SVG 的 `g id` 一致；步骤卡与节点通过 `build_page.py` 的 `FLOWS` 绑定。
- 运行验收状态不在本文件内；以 R5-01 出口评估、T-20261221-04 证据与 `note/进度` 为准。

## 2 · 系统全景

| 步骤 | 图中节点 | 证据 |
| --- | --- | --- |
| 01 操作者与主机面 | `ls_operator`, `ls_console_ui`, `ls_console_agent`, `ls_web`, `ls_host_note` | `subprojects/console/README.md:1-30`<br>`README.md:13-31`<br>`note/架构/项目架构与目录.md:7-27` |
| 02 编排 / 装配 | `ls_bt`, `ls_platform`, `ls_task_tools` | `navigation/platform/nav_bt/README.md:1-20`<br>`navigation/platform/nav_platform/README.md:1-40`<br>`note/架构/项目架构与目录.md:5-27` |
| 03 感知 / 建图 / 定位 | `ls_sensors`, `ls_lio`, `ls_localization`, `ls_perception` | `navigation/README.md:20-60`<br>`navigation/robots/bringup/launch/mode_mapping.launch:1-45`<br>`navigation/robots/bringup/launch/mode_localize.launch:1-45` |
| 04 规划 / 跟踪 | `ls_global`, `ls_local`, `ls_tracking` | `navigation/algorithms/planning/global/spatial/support/README.md:1-35`<br>`navigation/algorithms/planning/global/spatial/pct/README.md:1-35`<br>`navigation/algorithms/planning/local/spatial/local_native/README.md:1-30`<br>`navigation/algorithms/planning/local/spatial/scan/README.md:1-33` |
| 05 安全 / 执行 | `ls_safety`, `ls_robots` | `navigation/platform/navigation_safety/README.md:1-25`<br>`navigation/robots/bringup/launch/mode_sim_bt.launch:1-96`<br>`note/架构/项目架构与目录.md:84-95` |
| 06 契约 / 地图 / 数据 | `ls_interfaces`, `ls_maps`, `ls_trav`, `ls_data` | `navigation/interfaces/README.md:1-40`<br>`navigation/maps/nav_maps/README.md:1-5`<br>`navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json:1-65` |
| 07 仿真 / 外部依赖 | `ls_sim`, `ls_gazebo`, `ls_hw`, `ls_mujoco`, `ls_ros`, `ls_upstream` | `subprojects/simulation/README.md:1-40`<br>`note/架构/项目架构与目录.md:29-53`<br>`tooling/build/README.md:1-30` |
| 08 构建 / 验证 / 证据 | `ls_build`, `ls_docker`, `ls_ws`, `ls_verify`, `ls_evidence`, `ls_retired` | `tooling/build/README.md:1-67`<br>`docker/README.md:1-40`<br>`navigation/verification/README.md:1-35` |

## 3 · 运行时链

| 步骤 | 图中节点 | 证据 |
| --- | --- | --- |
| 01 传感器 / 输入 | `rt_mid360`, `rt_odom`, `rt_map_in`, `rt_goal` | `navigation/robots/bringup/launch/mode_mapping.launch:1-45`<br>`navigation/robots/bringup/launch/mode_sim_bt.launch:1-96` |
| 02 建图 / 定位 / 感知 | `rt_lio`, `rt_loc`, `rt_perc`, `rt_tf` | `navigation/robots/bringup/launch/mode_mapping.launch:1-45`<br>`navigation/robots/bringup/launch/mode_localize.launch:1-45`<br>`note/架构/项目架构与目录.md:29-53` |
| 03 装配与 BT | `rt_assembly`, `rt_bt` | `navigation/platform/nav_platform/README.md:1-40`<br>`navigation/platform/nav_bt/README.md:1-20`<br>`navigation/platform/nav_bt/launch/bt_console.launch:1-30` |
| 04 全局规划与路径交接 | `rt_global`, `rt_pathgoal` | `navigation/algorithms/planning/global/spatial/support/support_planner.py:139-510`<br>`navigation/algorithms/planning/global/spatial/pct/pct_planner.py:126-504`<br>`navigation/algorithms/planning/global/spatial/support/README.md:1-35` |
| 05 局部规划 / 跟踪 | `rt_local`, `rt_scan`, `rt_track` | `navigation/algorithms/planning/local/spatial/local_native/planner_core.py:116-686`<br>`navigation/robots/bringup/launch/scan_local_graph.launch:1-104`<br>`navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py:384-442` |
| 06 安全仲裁与执行 | `rt_safety`, `rt_carrier`, `rt_robot` | `navigation/platform/navigation_safety/README.md:1-25`<br>`navigation/robots/bringup/launch/mode_sim_bt.launch:1-96`<br>`navigation/platform/navigation_safety/config/cmd_vel_mux.yaml:1-40` |
| 07 能力 / Console / 验证 | `rt_trav`, `rt_console`, `rt_verify` | `navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json:1-77`<br>`subprojects/console/README.md:1-30`<br>`navigation/verification/README.md:1-35` |
| 08 失败 / 退役边界 | `rt_fail`, `rt_retired` | `navigation/algorithms/planning/local/spatial/local_native/ros_node_signals.py:29-96`<br>`navigation/algorithms/planning/local/spatial/local_native/ros_node_control.py:178-330`<br>`navigation/platform/navigation_safety/README.md:1-25` |

## 4 · 源码分层

| 步骤 | 图中节点 | 证据 |
| --- | --- | --- |
| 01 契约 / 数据面 | `ly_interfaces`, `ly_maps`, `ly_data` | `navigation/interfaces/README.md:1-40`<br>`navigation/maps/nav_maps/README.md:1-5`<br>`navigation/README.md:1-20` |
| 02 公共算法底座 | `ly_geometry`, `ly_pose`, `ly_traj`, `ly_trav`, `ly_motion` | `navigation/algorithms/common/geometry/README.md:1-40`<br>`navigation/algorithms/common/traversability/navigation_traversability/map_v1.py:86-251`<br>`navigation/algorithms/common/pose_safety/pose_safety/__init__.py:1-40` |
| 03 算法域 | `ly_mapping`, `ly_loc`, `ly_perc`, `ly_global`, `ly_local`, `ly_track` | `navigation/README.md:20-60`<br>`note/架构/项目架构与目录.md:29-53`<br>`navigation/algorithms/planning/local/spatial/local_native/README.md:1-30` |
| 04 平台域 | `ly_navplatform`, `ly_bt`, `ly_safety`, `ly_tasks` | `navigation/platform/nav_platform/README.md:1-40`<br>`navigation/platform/nav_bt/README.md:1-20`<br>`navigation/platform/navigation_safety/README.md:1-25` |
| 05 机器人域 | `ly_robots`, `ly_cap`, `ly_gait` | `navigation/robots/bringup/README.md:1-40`<br>`navigation/robots/capability/robots_capability/capability.py:1-45`<br>`navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json:1-65` |
| 06 仿真 / Console | `ly_sim`, `ly_console` | `subprojects/simulation/README.md:1-40`<br>`subprojects/console/README.md:1-30`<br>`note/架构/项目架构与目录.md:7-27` |
| 07 构建 / 验证 / 证据 | `ly_build`, `ly_ws`, `ly_verify`, `ly_evidence` | `tooling/build/README.md:1-67`<br>`navigation/verification/README.md:1-35`<br>`README.md:23-31` |

## 5. 证据表

| 分组 | 文件 | 行 | 用途 | 置信度 |
| --- | --- | --- | --- | --- |
| 系统边界 | `README.md` | 13-31 | 源码根、仿真/Console、构建与文档入口 | HIGH |
| 系统边界 | `note/架构/项目架构与目录.md` | 1-120 | 两条装配链、源码分层、运行入口与数据边界 | HIGH |
| 导航总览 | `navigation/README.md` | 1-80 | Navigation 目标源码根、组件职责与入口 | HIGH |
| 默认运行 | `navigation/robots/bringup/launch/mode_sim_bt.launch` | 1-96 | 固定 support + local_native + BT/安全链 | HIGH |
| 建图 | `navigation/robots/bringup/launch/mode_mapping.launch` | 1-45 | SUP + drivers + Super-LIO（默认）/Faster-LIO | HIGH |
| 定位 | `navigation/robots/bringup/launch/mode_localize.launch` | 1-45 | SUP + drivers + HDL + safety | HIGH |
| 平台 | `navigation/platform/nav_platform/README.md` | 1-40 | manifest/graph/Assembly/运行/回归 | HIGH |
| BT | `navigation/platform/nav_bt/README.md` | 1-20 | BT 拥有任务顺序/取消/恢复 | HIGH |
| 安全 | `navigation/platform/navigation_safety/README.md` | 1-25 | 唯一授权与 /cmd_vel 写者 | HIGH |
| 全局默认 | `navigation/algorithms/planning/global/spatial/support/README.md` | 1-35 | Support 支撑图 A* | HIGH |
| 全局实验 | `navigation/algorithms/planning/global/spatial/pct/README.md` | 1-35 | PCT 多层 tomogram；Console two_floor 可选 | HIGH |
| 局部默认 | `navigation/algorithms/planning/local/spatial/local_native/README.md` | 1-30 | Local Native 时空 A* 与命令边界 | HIGH |
| SCAN 局部 | `navigation/robots/bringup/launch/scan_local_graph.launch` | 1-104 | scan_local_bridge + 70_scan + scan_planner | HIGH |
| 地图 | `navigation/maps/nav_maps/README.md` | 1-5 | 注册/版本/摘要/发布 | HIGH |
| 契约 | `navigation/interfaces/README.md` | 1-40 | 公共 schema/消息/校验器 | HIGH |
| 仿真 | `subprojects/simulation/README.md` | 1-40 | 独立 ws、world/asset、Mid360 插件 | HIGH |
| Console | `subprojects/console/README.md` | 1-30 | host-only agent/UI/scenario | HIGH |
| 构建 | `tooling/build/README.md` | 1-67 | target_workspace/phases/profiles/隔离空间 | HIGH |
| Docker | `docker/README.md` | 1-40 | builder/runtime/sim-viz 容器 | HIGH |
| 验证 | `navigation/verification/README.md` | 1-35 | catalog/runner/evaluator/退出码 | HIGH |
| 能力 | `navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json` | 1-65 | Lite3 declared+prohibited 能力 | HIGH |
| 能力策略 | `navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json` | 1-77 | x86_sim scoped policy；grants_motion=false | HIGH |

## 6. 边界与未验证

- 本页是当前态结构模型，不是部署拓扑、风险评审或迁移计划；未重跑仿真。
- `mode_sim_bt.launch` 固定 support + local_native；PCT 是 Console two_floor 可选实验；SCAN 是 scan_local_graph + scan_local_bridge 的可选 local 角色。
- FAR、SCAN-BT bridges、P4 HDL suite 已于 2026-12-22 退役（b7150bac + 06ad7450）；本页不把它们当现行入口。
- Console/web/data/console 是 host-only，不进 Lite3/M20 target 或机器人镜像。
- 机器人能力视图是可选/独立装配；默认未传 profile/view；lite3_robot_v2 能力块 declared+prohibited；policy_sha256 绑定视图。
- 仿真结果不能当真实定位、四足动力学或真机能力；M20/ARM/真机按现有记录仍 NOT_RUN/不支持。
- ROS 话题为异步 pub/sub；图中虚线表示装配/只读/可选/反馈，不表示同步 RPC。
- 行号以当前工作树为准；文件变动后需重算。
