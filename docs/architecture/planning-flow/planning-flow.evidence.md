# 规划算法执行逻辑 · 证据索引

> 代码基线：`06ad7450`（2026-12-22）。生成：2026-12-22。方法：只读静态追踪代码/launch/README；未运行仿真，未重跑验收。

## 1. 口径

- **current**：当前仓库代码与当前 launch 的静态执行链；FAR/SCAN-BT 已退役，不在 current 图内。
- **confidence**：`high`＝代码/launch 直接证据；`medium`＝代码入口与结构明确，但未逐行审计上游算法实现；`low/unknown` 未使用。
- 图中节点 `id` 与 DOT/SVG 的 `g id` 一致；步骤卡与节点通过 `build_page.py` 中的 `FLOWS` 绑定。
- 运行验收状态不在本文件内；以 `note/进度/00_专题/00_T-20261221-04_通行能力地图施工证据/README.md` 与 R5-01 出口评估为准。

## 2 · 总览

| 步骤 | 图中节点 | 证据 |
| --- | --- | --- |
| 01 输入 / 契约 | `ov_goal`, `ov_map`, `ov_feedback`, `ov_cloud`, `ov_cap` | `navigation/robots/bringup/launch/mode_sim_bt.launch:22-96`<br>`navigation/algorithms/planning/global/spatial/support/topic_node.py:252-329`<br>`navigation/algorithms/planning/local/spatial/local_native/ros_node.py:738-844` |
| 02 全局默认：Support A* | `ov_support` | `navigation/algorithms/planning/global/spatial/support/support_planner.py:139-510`<br>`navigation/algorithms/planning/global/spatial/support/topic_node.py:121-220` |
| 03 全局实验：PCT | `ov_pct`, `ov_map`, `ov_goal`, `ov_feedback` | `navigation/algorithms/planning/global/spatial/pct/README.md:1-35`<br>`navigation/algorithms/planning/global/spatial/pct/launch/pct_stack.launch:1-54`<br>`navigation/algorithms/planning/global/spatial/pct/pct_planner.py:126-504`<br>`navigation/algorithms/planning/global/spatial/pct/pct_node.py:90-211` |
| 04 路径交接：path_goal | `ov_path`, `ov_pathgoal` | `navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:144-251`<br>`navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:352-446` |
| 05 局部默认：Local Native | `ov_native` | `navigation/algorithms/planning/local/spatial/local_native/planner_core.py:116-686`<br>`navigation/algorithms/tracking/tracking/track.py:16-260`<br>`navigation/algorithms/planning/local/spatial/local_native/ros_node_control.py:178-330` |
| 06 局部备选：SCAN | `ov_scan` | `navigation/robots/bringup/launch/scan_local_graph.launch:1-104`<br>`navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py:384-442`<br>`navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/scan_replan_fsm.cpp:554-745`<br>`navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/planner_manager.cpp:77-310` |
| 07 输出 / 仲裁 | `ov_cmd`, `ov_mux`, `ov_drive` | `navigation/algorithms/planning/local/spatial/local_native/ros_node.py:557-576`<br>`navigation/algorithms/planning/local/spatial/local_native/ros_node.py:846-866`<br>`navigation/robots/bringup/launch/mode_sim_bt.launch:65-82` |
| 08 失败 / 取消边界 | `ov_fail`, `ov_cancel` | `navigation/algorithms/planning/local/spatial/local_native/ros_node_signals.py:29-96`<br>`navigation/algorithms/planning/local/spatial/local_native/ros_node_control.py:178-330`<br>`navigation/algorithms/planning/global/spatial/support/topic_node.py:185-220` |

## 3 · 全局规划

| 步骤 | 图中节点 | 证据 |
| --- | --- | --- |
| 01 输入与重规划触发 | `g_map`, `g_start`, `g_goal`, `g_cb`, `g_replan` | `navigation/algorithms/planning/global/spatial/support/topic_node.py:121-220`<br>`navigation/algorithms/planning/global/spatial/support/topic_node.py:252-329` |
| 02 契约与身份校验 | `g_run`, `g_plan`, `g_validate`, `g_fail_map` | `navigation/algorithms/planning/global/spatial/support/topic_node.py:121-150`<br>`navigation/algorithms/planning/global/spatial/support/support_planner.py:139-158` |
| 03 端点支撑关联 | `g_resolve`, `g_fail_goal` | `navigation/algorithms/planning/global/spatial/support/support_planner.py:175-295` |
| 04 格集与跨面桥 | `g_cells`, `g_bridges`, `g_cap` | `navigation/algorithms/planning/global/spatial/support/support_planner.py:304-428` |
| 05 A* 搜索与终止 | `g_astar`, `g_astar_d`, `g_fail_astar` | `navigation/algorithms/planning/global/spatial/support/support_planner.py:430-510` |
| 06 回溯路径与发布 | `g_result`, `g_publish` | `navigation/algorithms/planning/global/spatial/support/support_planner.py:513-536`<br>`navigation/algorithms/planning/global/spatial/support/topic_node.py:157-183` |
| 07 路径 → 局部目标 | `g_pathgoal` | `navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:144-251`<br>`navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:352-446` |

## 4 · PCT 实验

| 步骤 | 图中节点 | 证据 |
| --- | --- | --- |
| 01 输入与触发 | `p_map`, `p_start`, `p_goal`, `p_request`, `p_cancel`, `p_cb`, `p_trigger` | `navigation/algorithms/planning/global/spatial/pct/pct_node.py:90-211`<br>`navigation/algorithms/planning/global/spatial/pct/pct_node.py:213-323`<br>`navigation/algorithms/planning/global/spatial/pct/launch/pct_stack.launch:1-54` |
| 02 tomogram 构建与契约 | `p_plan`, `p_build`, `p_validate`, `p_fail_map` | `navigation/algorithms/planning/global/spatial/pct/pct_planner.py:126-161`<br>`navigation/algorithms/planning/global/spatial/pct/pct_planner.py:164-190` |
| 03 端点支撑关联 | `p_resolve`, `p_fail_goal` | `navigation/algorithms/planning/global/spatial/pct/pct_planner.py:258-300` |
| 04 格集与跨面桥 | `p_cells`, `p_bridges`, `p_cap` | `navigation/algorithms/planning/global/spatial/pct/pct_planner.py:302-430` |
| 05 tomogram A* | `p_astar`, `p_astar_d`, `p_fail_astar` | `navigation/algorithms/planning/global/spatial/pct/pct_planner.py:432-504` |
| 06 结果与发布 | `p_result`, `p_publish` | `navigation/algorithms/planning/global/spatial/pct/pct_planner.py:440-504`<br>`navigation/algorithms/planning/global/spatial/pct/pct_node.py:154-194`<br>`navigation/algorithms/planning/global/spatial/pct/pct_planner.py:507-611` |
| 07 下游消费（可选） | `p_consumers` | `navigation/algorithms/planning/global/spatial/pct/pct_node.py:163-194`<br>`navigation/algorithms/planning/local/spatial/local_native/ros_node.py:752-781`<br>`navigation/algorithms/planning/local/spatial/local_native/README.md:5-9` |
| 08 边界与当前装配 | `p_boundary`, `p_note` | `navigation/algorithms/planning/global/spatial/pct/README.md:24-35`<br>`navigation/algorithms/planning/global/spatial/pct/launch/pct_stack.launch:1-54`<br>`subprojects/console/console/scenarios.json:5-52`<br>`note/进度/00_专题/00_T-20261221-04_通行能力地图施工证据/README.md:41-54` |

## 5 · 局部规划

| 步骤 | 图中节点 | 证据 |
| --- | --- | --- |
| 01 路径 → 局部目标 | `l_path`, `l_pg_path`, `l_pg_tick`, `l_goal` | `navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:103-118`<br>`navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:144-251`<br>`navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:352-446` |
| 02 输入与共享状态 | `l_inputs`, `l_shared` | `navigation/algorithms/planning/local/spatial/local_native/ros_node.py:596-736`<br>`navigation/algorithms/planning/local/spatial/local_native/ros_node.py:738-844`<br>`navigation/algorithms/planning/local/spatial/local_native/ros_node_signals.py:29-96` |
| 03 后台规划 worker | `l_worker`, `l_plan` | `navigation/algorithms/planning/local/spatial/local_native/ros_node_inputs.py:60-105`<br>`navigation/algorithms/planning/local/spatial/local_native/ros_node.py:880-958` |
| 04 输入 / 支撑校验 | `l_validate`, `l_fail_in`, `l_reach`, `l_fail_reach`, `l_cap` | `navigation/algorithms/planning/local/spatial/local_native/planner_core.py:116-157`<br>`navigation/algorithms/planning/local/spatial/local_native/planner_core.py:285-381` |
| 05 时空 A* | `l_lattice`, `l_search`, `l_term`, `l_fail_search` | `navigation/algorithms/planning/local/spatial/local_native/planner_core.py:383-518` |
| 06 末端保持与 checker | `l_check`, `l_result` | `navigation/algorithms/planning/local/spatial/local_native/planner_core.py:519-686` |
| 07 控制与跟踪 | `l_tick`, `l_track`, `l_gate`, `l_pub`, `l_status`, `l_mux` | `navigation/algorithms/planning/local/spatial/local_native/ros_node_control.py:178-330`<br>`navigation/algorithms/tracking/tracking/track.py:16-260`<br>`navigation/algorithms/planning/local/spatial/local_native/ros_node.py:846-866` |
| 08 失败 / 完成 / 取消 | `l_zero`, `l_arrive` | `navigation/algorithms/planning/local/spatial/local_native/ros_node_signals.py:29-96`<br>`navigation/algorithms/planning/local/spatial/local_native/ros_node_control.py:220-283`<br>`navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:123-142` |

## 6 · SCAN 局部

| 步骤 | 图中节点 | 证据 |
| --- | --- | --- |
| 01 平台 local 输入与桥 | `s_local_goal`, `s_pose`, `s_cloud`, `s_map`, `s_cap`, `s_local_bridge` | `navigation/robots/bringup/launch/scan_local_graph.launch:1-60`<br>`navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py:384-442`<br>`navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py:941-1076` |
| 02 FSM 状态机 | `s_wait`, `s_gen`, `s_exec`, `s_repl`, `s_stop` | `navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/scan_replan_fsm.cpp:26-118`<br>`navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/scan_replan_fsm.cpp:554-745` |
| 03 初始轨迹 | `s_init`, `s_bspline` | `navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/planner_manager.cpp:77-252` |
| 04 A* 绕行控制点 | `s_astar` | `navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/planner_manager.cpp:252-263`<br>`navigation/algorithms/planning/local/spatial/scan_planner/bspline_opt/src/bspline_optimizer.cpp:128-363` |
| 05 L-BFGS + 时间重分配 | `s_lbfgs`, `s_refine`, `s_dyn`, `s_fail` | `navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/planner_manager.cpp:263-310`<br>`navigation/algorithms/planning/local/spatial/scan_planner/bspline_opt/src/bspline_optimizer.cpp:930-1002` |
| 06 轨迹与跟踪 | `s_bs_out`, `s_ctrl` | `navigation/algorithms/planning/local/spatial/scan/launch/70_scan.launch:99-126`<br>`navigation/robots/bringup/launch/scan_local_graph.launch:85-96` |
| 07 命令门控与仲裁 | `s_local_bridge`, `s_cmd`, `s_mux`, `s_out` | `navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py:1166-1273`<br>`navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py:1471-1560`<br>`navigation/robots/bringup/launch/scan_local_graph.launch:34-60` |
| 08 到达观测 | `s_arrive` | `navigation/robots/bringup/launch/scan_local_graph.launch:98-103`<br>`navigation/algorithms/planning/local/spatial/scan/scripts/scan_arrival_monitor.py:64-67` |
| 09 边界与退役 | `s_note` | `navigation/algorithms/planning/local/spatial/scan/README.md:1-38`<br>`navigation/robots/bringup/launch/scan_local_graph.launch:1-104` |

## 7 · 机器人能力 / 通行视图

| 步骤 | 图中节点 | 证据 |
| --- | --- | --- |
| 01 能力源与策略 | `c_profile`, `c_policy`, `c_scope`, `c_policy_digest` | `navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json:1-65`<br>`navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json:1-77`<br>`note/进度/00_专题/00_T-20261221-04_通行能力地图施工证据/README.md:1-9` |
| 02 能力解析 | `c_resolve`, `c_fail` | `navigation/algorithms/common/traversability/navigation_traversability/map_v1.py:86-251`<br>`navigation/algorithms/common/traversability/navigation_traversability/builder.py:98-130` |
| 03 视图编译 | `c_map`, `c_obs`, `c_compile`, `c_view` | `navigation/algorithms/common/traversability/navigation_traversability/map_v1.py:380-520`<br>`navigation/algorithms/common/traversability/navigation_traversability/assessment.py:23-40, 97-137`<br>`navigation/algorithms/common/traversability/navigation_traversability/builder.py:98-130` |
| 04 全局消费：Support / PCT | `c_support`, `c_pct` | `navigation/algorithms/planning/global/spatial/support/support_planner.py:149-155, 332-335, 484-494`<br>`navigation/algorithms/planning/global/spatial/pct/pct_planner.py:181-186, 317-320, 480-490` |
| 05 局部消费：Local Native | `c_local` | `navigation/algorithms/planning/local/spatial/local_native/ros_node.py:488-517`<br>`navigation/algorithms/planning/local/spatial/local_native/planner_core.py:97-156, 173-264, 634-686`<br>`note/进度/00_专题/00_T-20261221-04_通行能力地图施工证据/README.md:11` |
| 06 SCAN 消费 | `c_scan` | `navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py:275-321, 403-431, 594-599`<br>`navigation/robots/bringup/launch/scan_local_graph.launch:16-23` |
| 07 默认链未接入 | `c_default`, `c_prohibited` | `navigation/robots/bringup/launch/mode_sim_bt.launch:77-82`<br>`navigation/platform/nav_platform/configs/robot/local_native.yaml:1-26`<br>`navigation/robots/capability/robots_capability/capability.py:26-40`<br>`navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json:22-64` |
| 08 验收与授权边界 | `c_safety`, `c_run`, `c_retired` | `note/进度/00_专题/00_T-20261221-04_通行能力地图施工证据/README.md:3, 41-58`<br>`navigation/robots/capability/robots_capability/capability.py:1-4`<br>`navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json:1-77` |

## 8. 证据表

| 分组 | 文件 | 行 | 用途 | 置信度 |
| --- | --- | --- | --- | --- |
| 运行装配 | `navigation/robots/bringup/launch/mode_sim_bt.launch` | 22-96 | 固定 support + local_native；path_goal 与 cmd 链 | HIGH |
| 运行装配 | `navigation/robots/bringup/launch/scan_local_graph.launch` | 1-104 | SCAN 平台 local 装配（scan_local_bridge + 70_scan） | HIGH |
| SCAN 备选 | `navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py` | 384-442, 941-1273, 1471-1560 | local↔SCAN 契约、bspline/命令门控 | HIGH |
| SCAN 备选 | `navigation/algorithms/planning/local/spatial/scan/launch/70_scan.launch` | 99-126 | closed_loop_controller / arrival monitor | HIGH |
| 全局默认 | `navigation/algorithms/planning/global/spatial/support/topic_node.py` | 121-220, 252-329 | replan generation/cancel；地图/start/goal 回调 | HIGH |
| 全局默认 | `navigation/algorithms/planning/global/spatial/support/support_planner.py` | 139-536 | 支撑图 A*、端点关联、跨面桥、回溯与诊断 | HIGH |
| 局部默认 | `navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py` | 103-118, 144-251, 352-446 | Path→局部目标、去重、tick 推进 | HIGH |
| 局部默认 | `navigation/algorithms/planning/local/spatial/local_native/ros_node.py` | 557-576, 596-844, 846-958 | 输入回调、发布、控制/规划循环 | HIGH |
| 局部默认 | `navigation/algorithms/planning/local/spatial/local_native/ros_node_control.py` | 178-330 | 控制 tick、fail-closed、锁内最终复核 | HIGH |
| 局部默认 | `navigation/algorithms/planning/local/spatial/local_native/planner_core.py` | 116-686 | 时空 A*、末端 hold、checker、结果 | HIGH |
| 局部默认 | `navigation/algorithms/planning/local/spatial/local_native/ros_node_inputs.py` | 60-105 | PlannerWorker fork 子进程 | HIGH |
| 局部默认 | `navigation/algorithms/tracking/tracking/track.py` | 16-260 | track_segment 与 command 的 fail-closed 检查 | HIGH |
| SCAN 备选 | `navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/scan_replan_fsm.cpp` | 26-118, 554-745 | FSM 初始化、状态转移、重规划/急停 | HIGH |
| SCAN 备选 | `navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/planner_manager.cpp` | 77-310 | reboundReplan：初值、B 样条、A*、L-BFGS、refine | HIGH |
| SCAN 备选 | `navigation/algorithms/planning/local/spatial/scan_planner/bspline_opt/src/bspline_optimizer.cpp` | 128-363, 930-1002 | A* 控制点与 B 样条优化入口 | MEDIUM |
| 边界 | `navigation/algorithms/planning/global/spatial/support/README.md` | 1-51 | Support 有效域与错误码 | HIGH |
| 边界 | `navigation/algorithms/planning/local/spatial/local_native/README.md` | 1-92 | Local Native 有效域、命令链与边界 | HIGH |
| 边界 | `navigation/algorithms/planning/local/spatial/scan/README.md` | 1-38 | SCAN 当前装配、scan_local_bridge 与上游保留 | HIGH |
| 边界 | `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_EXIT_ASSESSMENT.md` | 24-63 | R5-01 出口评估：SCAN/LIO 等未闭合项 | HIGH |
| PCT 实验 | `navigation/algorithms/planning/global/spatial/pct/README.md` | 1-35 | 多层 tomogram；未接入 mode_sim_bt.launch；Gazebo NOT_RUN | HIGH |
| PCT 实验 | `navigation/algorithms/planning/global/spatial/pct/launch/pct_stack.launch` | 1-54 | 独立 PCT 节点与话题装配 | HIGH |
| PCT 实验 | `navigation/algorithms/planning/global/spatial/pct/pct_node.py` | 90-211, 213-323 | trigger/in-flight/pending、发布 Path/Route/status、回调 | HIGH |
| PCT 实验 | `navigation/algorithms/planning/global/spatial/pct/pct_planner.py` | 126-504 | tomogram 构建、端点关联、跨面桥、A*、回溯 | HIGH |
| PCT 实验 | `navigation/algorithms/planning/global/spatial/pct/pct_planner.py` | 507-611 | reference_route / plan_request 输出 | HIGH |
| 能力 Profile | `navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json` | 1-65 | Lite3 足迹/台阶/坡度/净空/制动；declared+prohibited | HIGH |
| 能力策略 | `navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json` | 1-77 | x86_sim simulation-only；grants_motion=false；real_robot=prohibited | HIGH |
| 能力视图 | `navigation/algorithms/common/traversability/navigation_traversability/builder.py` | 98-130 | build_view：support_map + observation + profile + policy → view | HIGH |
| 能力视图 | `navigation/algorithms/common/traversability/navigation_traversability/map_v1.py` | 86-251, 380-520, 530-590 | resolve_capability / compile_view / validate_view | HIGH |
| 能力视图 | `navigation/algorithms/common/traversability/navigation_traversability/assessment.py` | 23-40, 97-137 | tested+allowed 与 cell 限值判定 | HIGH |
| 能力消费 | `navigation/robots/capability/robots_capability/capability.py` | 26-40 | prohibited 能力值不得用于判定 | HIGH |
| 能力消费 | `navigation/algorithms/planning/local/spatial/local_native/ros_node.py` | 488-517 | 加载 robot_profile_json / traversability_view_json；simulation-only | HIGH |
| 能力消费 | `navigation/algorithms/planning/local/spatial/local_native/planner_core.py` | 97-156, 173-264, 634-686 | profile limits + view 收紧/扫掠/运动学 | HIGH |
| 能力消费 | `navigation/algorithms/planning/global/spatial/support/support_planner.py` | 149-155, 332-335, 484-494 | Support 可选 view cell/edge passable | HIGH |
| 能力消费 | `navigation/algorithms/planning/global/spatial/pct/pct_planner.py` | 181-186, 317-320, 480-490 | PCT 可选 view cell/edge passable | HIGH |
| 能力消费 | `navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py` | 275-321, 403-431, 594-599 | SCAN view 加载/速度/路径复核 | HIGH |
| 能力装配 | `navigation/robots/bringup/launch/scan_local_graph.launch` | 16-23 | SCAN view/profile/policy 参数 | HIGH |
| 能力边界 | `navigation/robots/bringup/launch/mode_sim_bt.launch` | 77-82 | 默认 local_native 未传 robot_profile_json/view | HIGH |
| 能力边界 | `navigation/platform/nav_platform/configs/robot/local_native.yaml` | 1-26 | 默认实验运动学值，不是 Lite3 能力 | HIGH |
| 能力证据 | `note/进度/00_专题/00_T-20261221-04_通行能力地图施工证据/README.md` | 1-9, 41-58 | b56d5222 8 跑 view 绑定到达实验；真机/ARM NOT_RUN | HIGH |

## 9. 边界与未验证

- 本文件不声称任何运行时验收通过；运行读数另见 R5-01 出口评估与 T-20261221-04 施工证据。
- **FAR/SCAN-BT 已退役**：`far`、`far_planner`、`visibility_graph_msg`、`scan_bt_nav`、`scan_far_sim`、`scan_bt_bridge`、`far_scan_bridge` 由 `b7150bac` + `06ad7450` 于 2026-12-22 清理；本页不把它们当现行入口。
- **默认 launch 已收口**：`mode_sim_bt.launch` 固定 support + local_native，不再有 `global_backend` 二选一。
- **PCT 当前可选**：Console `two_floor` 注册 `support/pct` 两种全局算法；T-20261221-04 b56d5222 的 8 跑里 pct 组合到达 PASS（generic_sim，仅到达实验）。PCT README 的“尚未接入现有场景图”已滞后。
- **SCAN 当前局部角色**：`scan_local_graph.launch` + `scan_local_bridge` + `scan_planner`；无 BT 桥，真机执行 NOT_RUN。
- **机器人能力层不是默认在线输入**：`mode_sim_bt.launch` 未传 `robot_profile_json`/`traversability_view_json`；`lite3_robot_v2` 能力块全部 declared+prohibited，不能直接判定。
- **policy digest 风险**：`policy_sha256` 绑定视图；改 allowlist（如删 `scan_nav`）会改变 digest，既有视图 preflight 报 `E_TRAV_DIGEST`；当前 policy 仍列 `scan_nav`，不要顺手改。
- ROS 话题为异步 pub/sub；图中虚线表示实验/可选/异步/反馈，不表示同步 RPC。
- 行号以当前工作树为准；文件变动后需重算。
