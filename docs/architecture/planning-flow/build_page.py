#!/usr/bin/env python3
"""Build the self-contained interactive planning-flow page."""
import html
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent

FLOWS = {
    'overview': {
        'title': '总览',
        'subtitle': '默认链 Support + Local Native；PCT 实验；SCAN 局部备选；能力视图',
        'steps': [
            {
                'id': 'inputs', 'num': '01', 'title': '输入 / 契约',
                'summary': 'BT 目标、支撑图、反馈心跳、点云、可选能力视图进入规划栈。',
                'desc': '默认链由 mode_sim_bt.launch 装配：BT 目标走 /nav/bt/goal；支撑图走 /nav_support_map；位姿、障碍与定位心跳分别走 /nav/local/pose、/nav/local/obstacles、/nav/local/localization_ok。SCAN 局部经 scan_local_bridge 消费点云/pose/goal；PCT 实验后端也消费 support_map/start/goal，但走独立 pct_stack.launch。FAR/SCAN-BT 已于 2026-12-22 退役。机器人能力层是可选输入：lite3_robot_v2 + x86_sim policy 编译成 traversability_map/v1；默认 mode_sim_bt 未提供，详见“机器人能力”页。',
                'refs': ['navigation/robots/bringup/launch/mode_sim_bt.launch:22-96',
                         'navigation/algorithms/planning/global/spatial/support/topic_node.py:252-329',
                         'navigation/algorithms/planning/local/spatial/local_native/ros_node.py:738-844'],
                'nodes': ['ov_goal', 'ov_map', 'ov_feedback', 'ov_cloud', 'ov_cap'],
            },
            {
                'id': 'global-default', 'num': '02', 'title': '全局默认：Support A*',
                'summary': '支撑面 × XY 栅格，有界 A*，显式跨面边。',
                'desc': 'Support planner 把每个支撑面栅格化，面内走八邻域，跨面只走声明的 edges（step/slope/portal），并做障碍、净空与可通行视图检查。输出 Path 与 JSON status，不直接产生底盘命令。',
                'refs': ['navigation/algorithms/planning/global/spatial/support/support_planner.py:139-510',
                         'navigation/algorithms/planning/global/spatial/support/topic_node.py:121-220'],
                'nodes': ['ov_support'],
            },
            {
                'id': 'global-pct', 'num': '03', 'title': '全局实验：PCT',
                'summary': '每 XY 多层 tomogram + transition_cost；独立 launch，未接入默认模式。',
                'desc': 'PCT 不在 mode_sim_bt.launch（该 launch 已固定 support）；pct_stack.launch 独立启动。pct_planner 先为每个 XY 建多层 tomogram，再在层间按 transition_cost 做 A*，输出 Path、path_task、Route 与 status。Console two_floor 已把 pct 注册为可选全局算法（support/pct × local_native/scan_planner）。',
                'refs': ['navigation/algorithms/planning/global/spatial/pct/README.md:1-35',
                         'navigation/algorithms/planning/global/spatial/pct/launch/pct_stack.launch:1-54',
                         'navigation/algorithms/planning/global/spatial/pct/pct_planner.py:126-504',
                         'navigation/algorithms/planning/global/spatial/pct/pct_node.py:90-211'],
                'nodes': ['ov_pct', 'ov_map', 'ov_goal', 'ov_feedback'],
            },
            {
                'id': 'handoff', 'num': '04', 'title': '路径交接：path_goal',
                'summary': '/global_path 按首个未到达点转成局部目标。',
                'desc': 'path_goal 读取 Path，按 _first_unreached() 选择下一个点，使用 (index, xyz) 去重；到达或卡住超时后推进。原子通道发布 goal_task + goal_meta，带 mission/revision 身份。',
                'refs': ['navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:144-251',
                         'navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:352-446'],
                'nodes': ['ov_path', 'ov_pathgoal'],
            },
            {
                'id': 'local-default', 'num': '05', 'title': '局部默认：Local Native',
                'summary': '有限时域时空 A* + track_segment。',
                'desc': '在“支撑面 × XY 栅格 × 未来时刻”上搜索等待/面内移动/显式转层，检查扫掠碰撞、台阶/坡限与可通行视图。track_segment 用实际反馈和不确定度复核剩余段，任何过期/失配都 fail-closed。',
                'refs': ['navigation/algorithms/planning/local/spatial/local_native/planner_core.py:116-686',
                         'navigation/algorithms/tracking/tracking/track.py:16-260',
                         'navigation/algorithms/planning/local/spatial/local_native/ros_node_control.py:178-330'],
                'nodes': ['ov_native'],
            },
            {
                'id': 'local-alt', 'num': '06', 'title': '局部备选：SCAN',
                'summary': 'scan_local_graph + scan_local_bridge；无 BT 桥。',
                'desc': 'SCAN 用状态机驱动 GEN/REPLAN/EXEC，SCANPlannerManager 先做 min-snap/B 样条初值，再用 A* 绕行与 L-BFGS 优化，最后做时间重分配与动态可行性检查。当前由 scan_local_graph.launch + scan_local_bridge 接入平台 local 契约，无 BT 桥；scan_bt_nav/scan_far_sim/scan_bt_bridge 已退役。',
                'refs': ['navigation/robots/bringup/launch/scan_local_graph.launch:1-104',
                         'navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py:384-442',
                         'navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/scan_replan_fsm.cpp:554-745',
                         'navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/planner_manager.cpp:77-310'],
                'nodes': ['ov_scan'],
            },
            {
                'id': 'output', 'num': '07', 'title': '输出 / 仲裁',
                'summary': '局部命令经 safety mux 唯一写 /cmd_vel。',
                'desc': 'Local Native 输出 TwistStamped /nav/local/cmd_vel_3d，可选同时镜像 plain Twist /cmd_vel_raw；最终由 safety mux 作为唯一 /cmd_vel 写者。SCAN 链由 scan_local_bridge 门控后同样写 /nav/local/cmd_vel_3d，再进 safety mux。',
                'refs': ['navigation/algorithms/planning/local/spatial/local_native/ros_node.py:557-576',
                         'navigation/algorithms/planning/local/spatial/local_native/ros_node.py:846-866',
                         'navigation/robots/bringup/launch/mode_sim_bt.launch:65-82'],
                'nodes': ['ov_cmd', 'ov_mux', 'ov_drive'],
            },
            {
                'id': 'guard', 'num': '08', 'title': '失败 / 取消边界',
                'summary': '心跳/时钟/代次失效 → 零速；cancel → 撤销旧任务。',
                'desc': 'pose、obstacles、localization 任一过期或时钟异常，控制周期输出零速并锁存；cancel 或新任务使 generation 递增，旧任务不得复活。两条链的具体拒绝码见各自详图。',
                'refs': ['navigation/algorithms/planning/local/spatial/local_native/ros_node_signals.py:29-96',
                         'navigation/algorithms/planning/local/spatial/local_native/ros_node_control.py:178-330',
                         'navigation/algorithms/planning/global/spatial/support/topic_node.py:185-220'],
                'nodes': ['ov_fail', 'ov_cancel'],
            },
        ],
    },
    'global': {
        'title': '全局规划',
        'subtitle': 'Support A* 默认链；PCT 实验另页；FAR 已退役',
        'steps': [
            {
                'id': 'trigger', 'num': '01', 'title': '输入与重规划触发',
                'summary': '回调更新输入；replan 取消旧 job 并启动新线程。',
                'desc': 'topic_node 接收地图 JSON、start 位姿和原子 goal_task。每次 replan() 都 generation++，取消上一轮 cancel Event，并对输入做快照后启动线程，保证旧结果不能覆盖新请求。',
                'refs': ['navigation/algorithms/planning/global/spatial/support/topic_node.py:121-220',
                         'navigation/algorithms/planning/global/spatial/support/topic_node.py:252-329'],
                'nodes': ['g_map', 'g_start', 'g_goal', 'g_cb', 'g_replan'],
            },
            {
                'id': 'contract', 'num': '02', 'title': '契约与身份校验',
                'summary': '地图契约、地图版本、Route reference 先过闸。',
                'desc': 'run() 先做地图/版本/reference 身份校验；support_planner.plan() 再校验 map contract 与 kind=support_map，失败直接返回 E_PLAN_MAP_INVALID 或 E_PLAN_MAP_KIND。',
                'refs': ['navigation/algorithms/planning/global/spatial/support/topic_node.py:121-150',
                         'navigation/algorithms/planning/global/spatial/support/support_planner.py:139-158'],
                'nodes': ['g_run', 'g_plan', 'g_validate', 'g_fail_map'],
            },
            {
                'id': 'resolve', 'num': '03', 'title': '端点支撑关联',
                'summary': 'start/goal 落到支撑面，并核包络/净空。',
                'desc': '按足迹与高度窗把起点/终点关联到支撑面；可选 surface_id 消歧。起终点包络撞障碍、净空不足或高度窗不匹配分别拒绝，不把未知当自由。',
                'refs': ['navigation/algorithms/planning/global/spatial/support/support_planner.py:175-295'],
                'nodes': ['g_resolve', 'g_fail_goal'],
            },
            {
                'id': 'graph', 'num': '04', 'title': '格集与跨面桥',
                'summary': '每面格集过滤；显式 edges 生成最近格对桥。',
                'desc': '每个支撑面生成栅格，按净空、障碍和可通行视图过滤；跨面只按声明 edges 找最近格对，并检查障碍、净空、坡限与双向性。若提供 traversability_map/v1，格与边还要过 view passability；默认未提供。',
                'refs': ['navigation/algorithms/planning/global/spatial/support/support_planner.py:304-428'],
                'nodes': ['g_cells', 'g_bridges', 'g_cap'],
            },
            {
                'id': 'astar', 'num': '05', 'title': 'A* 搜索与终止',
                'summary': '8 邻域 + 跨面桥；预算/取消/无路分开报错。',
                'desc': 'A* 在 (surface, ix, iy) 上展开：面内八邻域，跨面只走桥；跨面固定附加 0.1 代价。每轮检查 budget 与 cancel；无路、超预算、取消分别返回 E_PLAN_NO_ROUTE / E_PLAN_BUDGET_EXCEEDED / E_PLAN_CANCELLED。',
                'refs': ['navigation/algorithms/planning/global/spatial/support/support_planner.py:430-510'],
                'nodes': ['g_astar', 'g_astar_d', 'g_fail_astar'],
            },
            {
                'id': 'publish', 'num': '06', 'title': '回溯路径与发布',
                'summary': '生成 segments/transitions/length；旧代次不覆盖。',
                'desc': '从 came 链回溯出 path、segments、transitions 与 length；schema>=2 保留精确端点。发布 Path 与 status 前再次检查 generation 与 cancel，旧线程结果直接丢弃。',
                'refs': ['navigation/algorithms/planning/global/spatial/support/support_planner.py:513-536',
                         'navigation/algorithms/planning/global/spatial/support/topic_node.py:157-183'],
                'nodes': ['g_result', 'g_publish'],
            },
            {
                'id': 'pathgoal', 'num': '07', 'title': '路径 → 局部目标',
                'summary': 'path_goal 选首个未到达点并带任务身份下发。',
                'desc': 'path_goal 以 _first_unreached() 选择下一个未到达点，使用 (index, xyz) 去重；原子模式下发 goal_task + goal_meta，reference_type=path，让 local 能按 mission/revision 撤销旧任务。',
                'refs': ['navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:144-251',
                         'navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:352-446'],
                'nodes': ['g_pathgoal'],
            },
        ],
    },
    'pct': {
        'title': 'PCT 实验',
        'subtitle': '每 XY 多层 tomogram 全局后端；独立 pct_stack.launch',
        'steps': [
            {
                'id': 'inputs', 'num': '01', 'title': '输入与触发',
                'summary': 'support_map + start/goal + 可选 request/identity + cancel。',
                'desc': 'pct_node 接收地图 JSON、start/goal、goal_task、可选 plan_request/identity 与 cancel。trigger() 对输入做快照，维护 in_flight/pending；新目标变化时取消旧搜索，再启动线程执行。',
                'refs': ['navigation/algorithms/planning/global/spatial/pct/pct_node.py:90-211',
                         'navigation/algorithms/planning/global/spatial/pct/pct_node.py:213-323',
                         'navigation/algorithms/planning/global/spatial/pct/launch/pct_stack.launch:1-54'],
                'nodes': ['p_map', 'p_start', 'p_goal', 'p_request', 'p_cancel', 'p_cb', 'p_trigger'],
            },
            {
                'id': 'tomogram', 'num': '02', 'title': 'tomogram 构建与契约',
                'summary': '每 XY 堆叠多层；columns 按 z 排序；v3 尊重 cells。',
                'desc': 'build_tomogram() 先过 map contract 与 kind=support_map；每个支撑面栅格化后按 XY 聚成 column，层按 z 排序。v1/v2/v3 都支持；v3 的实测 cells 不被重采样。',
                'refs': ['navigation/algorithms/planning/global/spatial/pct/pct_planner.py:126-161',
                         'navigation/algorithms/planning/global/spatial/pct/pct_planner.py:164-190'],
                'nodes': ['p_plan', 'p_build', 'p_validate', 'p_fail_map'],
            },
            {
                'id': 'resolve', 'num': '03', 'title': '端点支撑关联',
                'summary': 'start/goal 关联支撑面，并核包络/净空。',
                'desc': 'resolve() 按足迹、z 窗口与可选 surface_id 把 start/goal 关联到支撑层；起终点包络撞障碍、净空不足或目标面歧义分别拒绝。',
                'refs': ['navigation/algorithms/planning/global/spatial/pct/pct_planner.py:258-300'],
                'nodes': ['p_resolve', 'p_fail_goal'],
            },
            {
                'id': 'graph', 'num': '04', 'title': '格集与跨面桥',
                'summary': '过滤 cells；显式 edges 生成最近格对桥。',
                'desc': '每个支撑层过滤净空、障碍与可通行视图；跨面仍只走声明 edges，检查 step 高度、slope 角度、portal 净空与双向性。若提供 traversability_map/v1，cell/edge 还要过 view passability；pct_stack 默认未提供。',
                'refs': ['navigation/algorithms/planning/global/spatial/pct/pct_planner.py:302-430'],
                'nodes': ['p_cells', 'p_bridges', 'p_cap'],
            },
            {
                'id': 'astar', 'num': '05', 'title': 'tomogram A*',
                'summary': '8 邻域 + 跨面桥 + transition_cost。',
                'desc': 'A* 在 (surface, ix, iy) 上展开：面内八邻域（斜向不切未知角），跨面只走桥；跨面附加 transition_cost（默认 0.1）。budget/cancel/无路分别拒绝。',
                'refs': ['navigation/algorithms/planning/global/spatial/pct/pct_planner.py:432-504'],
                'nodes': ['p_astar', 'p_astar_d', 'p_fail_astar'],
            },
            {
                'id': 'publish', 'num': '06', 'title': '结果与发布',
                'summary': 'Path + path_task + Route + status。',
                'desc': '回溯 path/transitions/length，保留精确起点/终点；pct_node 发布 Path /global_path、path_task、Route /nav/local/route 与 status。Route 走 route_contract 的 reference_route 校验。',
                'refs': ['navigation/algorithms/planning/global/spatial/pct/pct_planner.py:440-504',
                         'navigation/algorithms/planning/global/spatial/pct/pct_node.py:154-194',
                         'navigation/algorithms/planning/global/spatial/pct/pct_planner.py:507-611'],
                'nodes': ['p_result', 'p_publish'],
            },
            {
                'id': 'consumers', 'num': '07', 'title': '下游消费（可选）',
                'summary': 'path_goal 消费 Path；local_native route_execution 消费 Route。',
                'desc': 'PCT 同时给 Path/path_task 与 Route。path_goal 可像 Support 一样消费 Path；local_native 的 Route 通道是可选的 route_execution，不是默认 path_goal 链。',
                'refs': ['navigation/algorithms/planning/global/spatial/pct/pct_node.py:163-194',
                         'navigation/algorithms/planning/local/spatial/local_native/ros_node.py:752-781',
                         'navigation/algorithms/planning/local/spatial/local_native/README.md:5-9'],
                'nodes': ['p_consumers'],
            },
            {
                'id': 'boundary', 'num': '08', 'title': '边界与当前装配',
                'summary': '独立 launch；Console two_floor 可选 pct；真机/ARM NOT_RUN。',
                'desc': 'PCT 没有接入 mode_sim_bt.launch（该 launch 已固定 support）；用 pct_stack.launch 独立启动。Console two_floor 已把 pct 注册为可选全局算法，T-20261221-04 最终代际 b56d5222 的 8 跑里 pct × local_native/scan_planner 均到达 PASS（generic_sim 载体，仅到达实验）。PCT README 仍写“尚未接入现有场景图”，属文档滞后；不产出 WaypointStream，真机/ARM NOT_RUN。',
                'refs': ['navigation/algorithms/planning/global/spatial/pct/README.md:24-35',
                         'navigation/algorithms/planning/global/spatial/pct/launch/pct_stack.launch:1-54',
                         'subprojects/console/console/scenarios.json:5-52',
                         'note/进度/00_专题/00_T-20261221-04_通行能力地图施工证据/README.md:41-54'],
                'nodes': ['p_boundary', 'p_note'],
            },
        ],
    },
    'local': {
        'title': '局部规划',
        'subtitle': 'Local Native 时空 A* 默认链',
        'steps': [
            {
                'id': 'pathgoal', 'num': '01', 'title': '路径 → 局部目标',
                'summary': 'path_goal 选点、去重、到达/超时推进。',
                'desc': 'path_goal 0.2 s tick 检查当前目标；到达或卡住超时后跳到下一个“够远”的点，末点按墙钟周期重发。原子通道发 goal_task + goal_meta，reference_type=path。',
                'refs': ['navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:103-118',
                         'navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:144-251',
                         'navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:352-446'],
                'nodes': ['l_path', 'l_pg_path', 'l_pg_tick', 'l_goal'],
            },
            {
                'id': 'inputs', 'num': '02', 'title': '输入与共享状态',
                'summary': 'pose/obstacles/localization/map/cancel → 共享状态。',
                'desc': '位姿、可选规划参考点、障碍心跳、定位心跳、版本化地图与 cancel 都进入共享状态。新输入/心跳 generation++ 并 plan_wake；cancel 立即清空 goal/result 并置 stop_latched。',
                'refs': ['navigation/algorithms/planning/local/spatial/local_native/ros_node.py:596-736',
                         'navigation/algorithms/planning/local/spatial/local_native/ros_node.py:738-844',
                         'navigation/algorithms/planning/local/spatial/local_native/ros_node_signals.py:29-96'],
                'nodes': ['l_inputs', 'l_shared'],
            },
            {
                'id': 'worker', 'num': '03', 'title': '后台规划 worker',
                'summary': 'fork 子进程跑 planner_core.plan()，回调不阻塞。',
                'desc': 'PlannerWorker 用 fork 进程执行规划，父进程继续处理 ROS 回调与控制。同一时刻只接受一个 pending 请求；结果按 seq/generation 匹配后才进入共享状态。',
                'refs': ['navigation/algorithms/planning/local/spatial/local_native/ros_node_inputs.py:60-105',
                         'navigation/algorithms/planning/local/spatial/local_native/ros_node.py:880-958'],
                'nodes': ['l_worker', 'l_plan'],
            },
            {
                'id': 'validate', 'num': '04', 'title': '输入 / 支撑校验',
                'summary': '地图/机器人包络；start/goal 支撑关联；有向可达。',
                'desc': '校验 Config、地图契约与 robot profile；start 用 support_assoc_tol_m、goal 用 support_tol_m 关联支撑面，低顶/未知/包络不满足拒绝；再沿显式有向边检查目标面是否可达。若提供 traversability_view_json，先用 view 收紧 max_step/slope/radius/height/clearance 并检查 runtime speed；默认未提供。',
                'refs': ['navigation/algorithms/planning/local/spatial/local_native/planner_core.py:116-157',
                         'navigation/algorithms/planning/local/spatial/local_native/planner_core.py:285-381'],
                'nodes': ['l_validate', 'l_fail_in', 'l_reach', 'l_fail_reach', 'l_cap'],
            },
            {
                'id': 'search', 'num': '05', 'title': '时空 A*',
                'summary': '等待/面内移动/显式转层；扫掠碰撞与可通行视图。',
                'desc': '搜索状态是 (surface, ix, iy, tick)，地图锚定格、时间层 horizon=horizon_s/tick_s。邻居包含等待、面内移动与显式转层；逐段检查扫掠碰撞、台阶/坡限、低顶与可通行视图。到达或有真实前进才接受，否则报 NO_ROUTE/BUDGET。',
                'refs': ['navigation/algorithms/planning/local/spatial/local_native/planner_core.py:383-518'],
                'nodes': ['l_lattice', 'l_search', 'l_term', 'l_fail_search'],
            },
            {
                'id': 'check', 'num': '06', 'title': '末端保持与 checker',
                'summary': '追加 hold；支撑/净空/台阶/坡/碰撞/运动学检查。',
                'desc': '轨迹末尾追加一个 hold 段；checker 复核支撑、净空、台阶/坡、碰撞与运动学。结果带绝对时间、valid_until、地图身份、estimated_pose 与 contact_pose，供控制层逐周期复核。',
                'refs': ['navigation/algorithms/planning/local/spatial/local_native/planner_core.py:519-686'],
                'nodes': ['l_check', 'l_result'],
            },
            {
                'id': 'control', 'num': '07', 'title': '控制与跟踪',
                'summary': '20/50 ms tick：freshness → track_segment → 锁内复核。',
                'desc': 'LocalControl.tick 先检查 pose/obstacles/localization 心跳、stop latch、时钟与 generation；track_segment 用实际反馈、不确定度与停车尾段复核剩余轨迹。所有检查通过后才在锁内发布 TwistStamped /nav/local/cmd_vel_3d（可选 plain Twist）与 status。',
                'refs': ['navigation/algorithms/planning/local/spatial/local_native/ros_node_control.py:178-330',
                         'navigation/algorithms/tracking/tracking/track.py:16-260',
                         'navigation/algorithms/planning/local/spatial/local_native/ros_node.py:846-866'],
                'nodes': ['l_tick', 'l_track', 'l_gate', 'l_pub', 'l_status', 'l_mux'],
            },
            {
                'id': 'fail', 'num': '08', 'title': '失败 / 完成 / 取消',
                'summary': '任何 fail-closed → 零速锁存；到达需支撑复核。',
                'desc': '任一 fail-closed 原因都会输出零速并锁存；task_arrival 还要通过支撑复核才允许完成。cancel 撤销 mission，旧任务即使带新时间戳也不得复活。',
                'refs': ['navigation/algorithms/planning/local/spatial/local_native/ros_node_signals.py:29-96',
                         'navigation/algorithms/planning/local/spatial/local_native/ros_node_control.py:220-283',
                         'navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py:123-142'],
                'nodes': ['l_zero', 'l_arrive'],
            },
        ],
    },
    'scan': {
        'title': 'SCAN 备选',
        'subtitle': '平台 local 角色；scan_local_graph + scan_local_bridge，无 BT 桥',
        'steps': [
            {
                'id': 'inputs', 'num': '01', 'title': '平台 local 输入与桥',
                'summary': '/nav/local/{goal,pose,route} + cloud/map → scan_local_bridge。',
                'desc': 'scan_local_bridge 把平台 local 契约翻译成 SCAN 的 /scan_local/{odom,cloud_world} 与 /scan_planner/goal 或 /initial_path；只翻译，不规划。scan_local_graph.launch 同时装配 70_scan 与 scan_planner。',
                'refs': ['navigation/robots/bringup/launch/scan_local_graph.launch:1-60',
                         'navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py:384-442',
                         'navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py:941-1076'],
                'nodes': ['s_local_goal', 's_pose', 's_cloud', 's_map', 's_cap', 's_local_bridge'],
            },
            {
                'id': 'fsm', 'num': '02', 'title': 'FSM 状态机',
                'summary': 'WAIT → GEN → EXEC ↔ REPLAN；异常进 EMERGENCY_STOP。',
                'desc': 'SCANReplanFSM 以 10 ms 定时器推进：有目标后 GEN_NEW_TRAJ；成功后 EXEC_TRAJ；超过重规划阈值或新目标进 REPLAN_TRAJ；碰撞/超时进 EMERGENCY_STOP，fail-safe 后回 GEN 或 WAIT。',
                'refs': ['navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/scan_replan_fsm.cpp:26-118',
                         'navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/scan_replan_fsm.cpp:554-745'],
                'nodes': ['s_wait', 's_gen', 's_exec', 's_repl', 's_stop'],
            },
            {
                'id': 'init', 'num': '03', 'title': '初始轨迹',
                'summary': 'min-snap 初值或上一段轨迹采样 → B 样条参数化。',
                'desc': 'reboundReplan STEP1：首调用/强制多项式时用 min-snap 生成初值，否则从当前轨迹采样；按控制点距离重采样，再 parameterizeToBspline 得到均匀 B 样条控制点。',
                'refs': ['navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/planner_manager.cpp:77-252'],
                'nodes': ['s_init', 's_bspline'],
            },
            {
                'id': 'astar', 'num': '04', 'title': 'A* 绕行控制点',
                'summary': '碰撞段用 A* 生成绕行路径，替换控制点。',
                'desc': 'B 样条优化器对碰撞段调用 AStar::AstarSearch，把绕行路径映射回控制点；grid map 由 plan_env 提供。',
                'refs': ['navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/planner_manager.cpp:252-263',
                         'navigation/algorithms/planning/local/spatial/scan_planner/bspline_opt/src/bspline_optimizer.cpp:128-363'],
                'nodes': ['s_astar'],
            },
            {
                'id': 'optimize', 'num': '05', 'title': 'L-BFGS + 时间重分配',
                'summary': '平滑/距离/可行性优化；不可行则 refine 或放弃。',
                'desc': 'STEP2 用 L-BFGS 优化平滑、距离与可行性代价；STEP3 若速度/加速度检查不可行，就做时间重分配/refine；仍不安全或动态不可行则放弃本段并累计失败。',
                'refs': ['navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/planner_manager.cpp:263-310',
                         'navigation/algorithms/planning/local/spatial/scan_planner/bspline_opt/src/bspline_optimizer.cpp:930-1002'],
                'nodes': ['s_lbfgs', 's_refine', 's_dyn', 's_fail'],
            },
            {
                'id': 'output', 'num': '06', 'title': '轨迹与跟踪',
                'summary': '/planning/bspline → closed_loop_controller。',
                'desc': '成功轨迹发 /planning/bspline；扫描壳内的 closed_loop_controller 做位置/速度跟踪，输出 /scan_local/cmd_vel。',
                'refs': ['navigation/algorithms/planning/local/spatial/scan/launch/70_scan.launch:99-126',
                         'navigation/robots/bringup/launch/scan_local_graph.launch:85-96'],
                'nodes': ['s_bs_out', 's_ctrl'],
            },
            {
                'id': 'command', 'num': '07', 'title': '命令门控与仲裁',
                'summary': 'scan_local_bridge 校验实际 bspline/速度 → /nav/local/cmd_vel_3d。',
                'desc': 'scan_local_bridge 订阅 /planning/bspline 与实际速度，按 Route/身份/实时视图/实际轨迹门控后发布 /nav/local/cmd_vel_3d，并写 trajectory/status；最终由 safety mux 唯一写 /cmd_vel。',
                'refs': ['navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py:1166-1273',
                         'navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py:1471-1560',
                         'navigation/robots/bringup/launch/scan_local_graph.launch:34-60'],
                'nodes': ['s_local_bridge', 's_cmd', 's_mux', 's_out'],
            },
            {
                'id': 'arrival', 'num': '08', 'title': '到达观测',
                'summary': 'scan_arrival_monitor 观测 /scan_planner/goal。',
                'desc': 'scan_arrival_monitor 以请求的 /scan_planner/goal 为参考，发布 /robot/scan/arrived 与距离；scan_local_bridge 消费到达信号。',
                'refs': ['navigation/robots/bringup/launch/scan_local_graph.launch:98-103',
                         'navigation/algorithms/planning/local/spatial/scan/scripts/scan_arrival_monitor.py:64-67'],
                'nodes': ['s_arrive'],
            },
            {
                'id': 'boundary', 'num': '09', 'title': '边界与退役',
                'summary': '无 BT 桥；SCAN-BT/FAR 已退役；上游原样保留。',
                'desc': 'SCAN 上游五包原样保留；当前装配是 scan_local_graph + scan_local_bridge，无 BT 桥。scan_bt_nav / scan_far_sim / scan_bt_bridge / far_scan_bridge 已于 2026-12-22 退役；真机执行 NOT_RUN。',
                'refs': ['navigation/algorithms/planning/local/spatial/scan/README.md:1-38',
                         'navigation/robots/bringup/launch/scan_local_graph.launch:1-104'],
                'nodes': ['s_note'],
            },
        ],
    },
    'capability': {
        'title': '机器人能力',
        'subtitle': 'lite3_robot_v2 + x86_sim policy → traversability_map/v1 → 四条规划链（可选）',
        'steps': [
            {
                'id': 'profile-policy', 'num': '01', 'title': '能力源与策略',
                'summary': 'Lite3 profile 唯一数值源 + x86_sim scoped policy；policy digest 绑定视图。',
                'desc': 'lite3_robot_v2.json 是数值唯一来源：足迹 0.62 × 0.38 m、高 0.436 m、max slope 15°、max step 0.12 m、roughness 0.03 m、min clearance 0.35 m、brake 1.0 m/s² / 0.1 s。但所有能力块都是 level=declared + composition_use=prohibited，evidence.sample_size=0。lite3_x86_sim_policy.json 只对 x86_sim + simulation + 允许场景接受 declared 字段，grants_motion=false、real_robot=prohibited。policy_sha256 绑定既有视图：改 allowlist（如删 scan_nav）会改变 digest，必须同步重建 views/证据；当前 policy 仍列 scan_nav，清理场景不要顺手改 policy。',
                'refs': ['navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json:1-65',
                         'navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json:1-77',
                         'note/进度/00_专题/00_T-20261221-04_通行能力地图施工证据/README.md:1-9'],
                'nodes': ['c_profile', 'c_policy', 'c_scope', 'c_policy_digest'],
            },
            {
                'id': 'resolve', 'num': '02', 'title': '能力解析',
                'summary': 'policy schema/target/域/robot/model/场景/摘要对账。',
                'desc': 'resolve_capability() 检查 policy schema、grants_motion=false、real_robot=prohibited、execution_domain=simulation、target=x86_sim、robot/model allowlist、scenario allowlist、profile/policy sha256 对账，并解析 limits 与 required conditions；任一不符即报 E_TRAV_*。',
                'refs': ['navigation/algorithms/common/traversability/navigation_traversability/map_v1.py:86-251',
                         'navigation/algorithms/common/traversability/navigation_traversability/builder.py:98-130'],
                'nodes': ['c_resolve', 'c_fail'],
            },
            {
                'id': 'compile', 'num': '03', 'title': '视图编译',
                'summary': 'support_map + observation + limits → cells/edges。',
                'desc': 'compile_view() 逐格评估 slope/step/roughness/clearance；缺测/覆盖边界保持 unknown 且 passable=false（static_unknown_passable=false）；跨面边按 step/slope/portal 判定。输出 traversability_map/v1，带 capability.limits、conditions、view_id/content_sha256。',
                'refs': ['navigation/algorithms/common/traversability/navigation_traversability/map_v1.py:380-520',
                         'navigation/algorithms/common/traversability/navigation_traversability/assessment.py:23-40, 97-137',
                         'navigation/algorithms/common/traversability/navigation_traversability/builder.py:98-130'],
                'nodes': ['c_map', 'c_obs', 'c_compile', 'c_view'],
            },
            {
                'id': 'global', 'num': '04', 'title': '全局消费：Support / PCT',
                'summary': '可选 view；只消费 cell/edge passable 并回显身份。',
                'desc': 'Support 与 PCT 都可接收 traversability_map：先 verify_view_for_map 对账原图/视图，再用 cell_passable/edge_passable 过滤格与有向边；输出前用 verify_route_path 复核。默认 mode_sim_bt / pct_stack 不提供 view。',
                'refs': ['navigation/algorithms/planning/global/spatial/support/support_planner.py:149-155, 332-335, 484-494',
                         'navigation/algorithms/planning/global/spatial/pct/pct_planner.py:181-186, 317-320, 480-490'],
                'nodes': ['c_support', 'c_pct'],
            },
            {
                'id': 'local', 'num': '05', 'title': '局部消费：Local Native',
                'summary': 'view 收紧限值；cell/sweep/segment/kinematics 全链复核。',
                'desc': 'local_native 加载 traversability_view_json 时要求 simulation-only + require_live_terrain=true；有 view 时用 capability.limits 收紧 max_step/slope/radius/height/clearance，检查 runtime speed，并在规划、扫掠、跨面、末端和运动学检查中复用同一视图。默认未传。',
                'refs': ['navigation/algorithms/planning/local/spatial/local_native/ros_node.py:488-517',
                         'navigation/algorithms/planning/local/spatial/local_native/planner_core.py:97-156, 173-264, 634-686',
                         'note/进度/00_专题/00_T-20261221-04_通行能力地图施工证据/README.md:11'],
                'nodes': ['c_local'],
            },
            {
                'id': 'scan', 'num': '06', 'title': 'SCAN 消费',
                'summary': 'view args；runtime speed / path / live route 复核。',
                'desc': 'scan_local_bridge 可选加载 traversability_view_json/profile/policy，要求 require_live_terrain=true；用 runtime_speed_error 检查 max_vel，用 view_path_error / live_path_error 复核 Route、参考切片与实际 bspline，失效时撤销并锁存。默认 scan_local_graph 未提供 view。',
                'refs': ['navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py:275-321, 403-431, 594-599',
                         'navigation/robots/bringup/launch/scan_local_graph.launch:16-23'],
                'nodes': ['c_scan'],
            },
            {
                'id': 'default', 'num': '07', 'title': '默认链未接入',
                'summary': '默认 mode_sim_bt 不传 profile/view；profile 本身 prohibited。',
                'desc': 'mode_sim_bt.launch 的 local_native 节点没有 robot_profile_json / traversability_view_json；local_native 用 local_native.yaml 的实验运动学值（max_step 0.15、slope 40°、radius 0.35、height 0.436、clearance 0.10），Support/PCT 用调用方参数。直接把 lite3_robot_v2 代入会被 capability.usable() 以 E_TRAJ_CAPABILITY_UNVERIFIED 拒绝。',
                'refs': ['navigation/robots/bringup/launch/mode_sim_bt.launch:77-82',
                         'navigation/platform/nav_platform/configs/robot/local_native.yaml:1-26',
                         'navigation/robots/capability/robots_capability/capability.py:26-40',
                         'navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json:22-64'],
                'nodes': ['c_default', 'c_prohibited'],
            },
            {
                'id': 'boundary', 'num': '08', 'title': '验收与授权边界',
                'summary': 'view 绑定 8 跑到达实验；FAR/SCAN-BT 退役；真机/ARM NOT_RUN。',
                'desc': 'T-20261221-04 最终代际 b56d5222 做了 Support/PCT × local_native/SCAN 四组合 × 两轮 = 8 跑 view 绑定到达实验，均 PASS；但载体是 generic_sim，不是真机，scan_nav 新视图策略 NOT_RUN，真机/ARM 始终 NOT_RUN。FAR / far_planner / visibility_graph_msg 与 scan_bt_nav / scan_far_sim / scan_bt_bridge / far_scan_bridge 已于 2026-12-22 退役（b7150bac + 06ad7450）；SCAN 局部保留 scan_local_bridge + scan_planner。能力相容不等于运动许可，最终授权/停止归 Safety。',
                'refs': ['note/进度/00_专题/00_T-20261221-04_通行能力地图施工证据/README.md:3, 41-58',
                         'navigation/robots/capability/robots_capability/capability.py:1-4',
                         'navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json:1-77'],
                'nodes': ['c_safety', 'c_run', 'c_retired'],
            },
        ],
    },
}

EVIDENCE = [
    ('运行装配', 'navigation/robots/bringup/launch/mode_sim_bt.launch', '22-96', '固定 support + local_native；path_goal 与 cmd 链', 'high'),
    ('运行装配', 'navigation/robots/bringup/launch/scan_local_graph.launch', '1-104', 'SCAN 平台 local 装配（scan_local_bridge + 70_scan）', 'high'),
    ('SCAN 备选', 'navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py', '384-442, 941-1273, 1471-1560', 'local↔SCAN 契约、bspline/命令门控', 'high'),
    ('SCAN 备选', 'navigation/algorithms/planning/local/spatial/scan/launch/70_scan.launch', '99-126', 'closed_loop_controller / arrival monitor', 'high'),
    ('全局默认', 'navigation/algorithms/planning/global/spatial/support/topic_node.py', '121-220, 252-329', 'replan generation/cancel；地图/start/goal 回调', 'high'),
    ('全局默认', 'navigation/algorithms/planning/global/spatial/support/support_planner.py', '139-536', '支撑图 A*、端点关联、跨面桥、回溯与诊断', 'high'),
    ('局部默认', 'navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py', '103-118, 144-251, 352-446', 'Path→局部目标、去重、tick 推进', 'high'),
    ('局部默认', 'navigation/algorithms/planning/local/spatial/local_native/ros_node.py', '557-576, 596-844, 846-958', '输入回调、发布、控制/规划循环', 'high'),
    ('局部默认', 'navigation/algorithms/planning/local/spatial/local_native/ros_node_control.py', '178-330', '控制 tick、fail-closed、锁内最终复核', 'high'),
    ('局部默认', 'navigation/algorithms/planning/local/spatial/local_native/planner_core.py', '116-686', '时空 A*、末端 hold、checker、结果', 'high'),
    ('局部默认', 'navigation/algorithms/planning/local/spatial/local_native/ros_node_inputs.py', '60-105', 'PlannerWorker fork 子进程', 'high'),
    ('局部默认', 'navigation/algorithms/tracking/tracking/track.py', '16-260', 'track_segment 与 command 的 fail-closed 检查', 'high'),
    ('SCAN 备选', 'navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/scan_replan_fsm.cpp', '26-118, 554-745', 'FSM 初始化、状态转移、重规划/急停', 'high'),
    ('SCAN 备选', 'navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/planner_manager.cpp', '77-310', 'reboundReplan：初值、B 样条、A*、L-BFGS、refine', 'high'),
    ('SCAN 备选', 'navigation/algorithms/planning/local/spatial/scan_planner/bspline_opt/src/bspline_optimizer.cpp', '128-363, 930-1002', 'A* 控制点与 B 样条优化入口', 'medium'),
    ('边界', 'navigation/algorithms/planning/global/spatial/support/README.md', '1-51', 'Support 有效域与错误码', 'high'),
    ('边界', 'navigation/algorithms/planning/local/spatial/local_native/README.md', '1-92', 'Local Native 有效域、命令链与边界', 'high'),
    ('边界', 'navigation/algorithms/planning/local/spatial/scan/README.md', '1-38', 'SCAN 当前装配、scan_local_bridge 与上游保留', 'high'),
    ('边界', 'note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_EXIT_ASSESSMENT.md', '24-63', 'R5-01 出口评估：SCAN/LIO 等未闭合项', 'high'),
    ('PCT 实验', 'navigation/algorithms/planning/global/spatial/pct/README.md', '1-35', '多层 tomogram；未接入 mode_sim_bt.launch；Gazebo NOT_RUN', 'high'),
    ('PCT 实验', 'navigation/algorithms/planning/global/spatial/pct/launch/pct_stack.launch', '1-54', '独立 PCT 节点与话题装配', 'high'),
    ('PCT 实验', 'navigation/algorithms/planning/global/spatial/pct/pct_node.py', '90-211, 213-323', 'trigger/in-flight/pending、发布 Path/Route/status、回调', 'high'),
    ('PCT 实验', 'navigation/algorithms/planning/global/spatial/pct/pct_planner.py', '126-504', 'tomogram 构建、端点关联、跨面桥、A*、回溯', 'high'),
    ('PCT 实验', 'navigation/algorithms/planning/global/spatial/pct/pct_planner.py', '507-611', 'reference_route / plan_request 输出', 'high'),
    ('能力 Profile', 'navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json', '1-65', 'Lite3 足迹/台阶/坡度/净空/制动；declared+prohibited', 'high'),
    ('能力策略', 'navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json', '1-77', 'x86_sim simulation-only；grants_motion=false；real_robot=prohibited', 'high'),
    ('能力视图', 'navigation/algorithms/common/traversability/navigation_traversability/builder.py', '98-130', 'build_view：support_map + observation + profile + policy → view', 'high'),
    ('能力视图', 'navigation/algorithms/common/traversability/navigation_traversability/map_v1.py', '86-251, 380-520, 530-590', 'resolve_capability / compile_view / validate_view', 'high'),
    ('能力视图', 'navigation/algorithms/common/traversability/navigation_traversability/assessment.py', '23-40, 97-137', 'tested+allowed 与 cell 限值判定', 'high'),
    ('能力消费', 'navigation/robots/capability/robots_capability/capability.py', '26-40', 'prohibited 能力值不得用于判定', 'high'),
    ('能力消费', 'navigation/algorithms/planning/local/spatial/local_native/ros_node.py', '488-517', '加载 robot_profile_json / traversability_view_json；simulation-only', 'high'),
    ('能力消费', 'navigation/algorithms/planning/local/spatial/local_native/planner_core.py', '97-156, 173-264, 634-686', 'profile limits + view 收紧/扫掠/运动学', 'high'),
    ('能力消费', 'navigation/algorithms/planning/global/spatial/support/support_planner.py', '149-155, 332-335, 484-494', 'Support 可选 view cell/edge passable', 'high'),
    ('能力消费', 'navigation/algorithms/planning/global/spatial/pct/pct_planner.py', '181-186, 317-320, 480-490', 'PCT 可选 view cell/edge passable', 'high'),
    ('能力消费', 'navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py', '275-321, 403-431, 594-599', 'SCAN view 加载/速度/路径复核', 'high'),
    ('能力装配', 'navigation/robots/bringup/launch/scan_local_graph.launch', '16-23', 'SCAN view/profile/policy 参数', 'high'),
    ('能力边界', 'navigation/robots/bringup/launch/mode_sim_bt.launch', '77-82', '默认 local_native 未传 robot_profile_json/view', 'high'),
    ('能力边界', 'navigation/platform/nav_platform/configs/robot/local_native.yaml', '1-26', '默认实验运动学值，不是 Lite3 能力', 'high'),
    ('能力证据', 'note/进度/00_专题/00_T-20261221-04_通行能力地图施工证据/README.md', '1-9, 41-58', 'b56d5222 8 跑 view 绑定到达实验；真机/ARM NOT_RUN', 'high'),
]


def svg_inline(name, prefix):
    text = (BASE / name).read_text(encoding='utf-8')
    text = re.sub(r'<\?xml[^>]*\?>\s*', '', text)
    text = re.sub(r'<!DOCTYPE[^>]*>\s*', '', text)
    # Inline all SVGs into one document: namespace their internal IDs.
    text = text.replace('id="graph0"', 'id="%s-graph"' % prefix)
    for kind in ('edge', 'node', 'clust'):
        text = re.sub(r'id="(%s\d+)"' % kind,
                      lambda m: 'id="%s-%s"' % (prefix, m.group(1)), text)
    return text.strip()


def step_cards(flow_id):
    flow = FLOWS[flow_id]
    out = []
    for step in flow['steps']:
        refs = ''.join('<code>%s</code>' % html.escape(r) for r in step['refs'])
        out.append(
            '<button class="step" data-step="%s" type="button">'
            '<span class="num">%s</span>'
            '<span class="body">'
            '<span class="title">%s</span>'
            '<span class="summary">%s</span>'
            '<span class="detail"><span class="desc">%s</span><span class="refs">%s</span></span>'
            '</span></button>' % (
                html.escape(step['id']), html.escape(step['num']),
                html.escape(step['title']), html.escape(step['summary']),
                html.escape(step['desc']), refs))
    return '\n'.join(out)


def evidence_rows():
    out = []
    for group, path, lines, purpose, confidence in EVIDENCE:
        out.append(
            '<tr><td><span class="tag">%s</span></td>'
            '<td><code>%s</code><span class="lines">%s</span></td>'
            '<td>%s</td><td><span class="conf %s">%s</span></td></tr>' % (
                html.escape(group), html.escape(path), html.escape(lines),
                html.escape(purpose), confidence, confidence.upper()))
    return '\n'.join(out)


flow_json = json.dumps(FLOWS, ensure_ascii=False)

CSS = r"""
:root{
  --bg:#f4f7f5; --panel:#ffffff; --ink:#0f172a; --muted:#64748b; --line:#dbe4e0;
  --green:#16a34a; --green-soft:#e8f7ee; --teal:#0d9488; --amber:#d97706;
  --violet:#7c3aed; --red:#dc2626; --blue:#0284c7; --shadow:0 18px 50px rgba(15,23,42,.08);
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:radial-gradient(1200px 600px at 12% -10%,#e5f6ec 0,transparent 55%),var(--bg);
  color:var(--ink);font-family:"Noto Sans CJK SC","Source Han Sans SC","PingFang SC","Microsoft YaHei",system-ui,sans-serif;
  line-height:1.55}
a{color:var(--teal);text-decoration:none}
header.top{padding:34px 40px 18px;max-width:1680px;margin:0 auto}
.eyebrow{font-size:11px;letter-spacing:.22em;text-transform:uppercase;color:var(--green);font-weight:700}
h1{font-size:clamp(26px,3.2vw,42px);line-height:1.12;margin:10px 0 8px;letter-spacing:-.02em}
.sub{color:#334155;font-size:15px;margin:0 0 14px}
.meta{display:flex;gap:14px;flex-wrap:wrap;color:var(--muted);font-size:12px}
.meta code{background:#eaf1ed;border:1px solid #d6e3db;border-radius:6px;padding:1px 6px;color:#14532d}
nav.tabs{max-width:1680px;margin:0 auto;padding:0 40px;display:flex;gap:8px;flex-wrap:wrap;position:sticky;top:0;z-index:20;
  background:rgba(244,247,245,.92);backdrop-filter:blur(12px);padding-top:10px;padding-bottom:10px}
.tab{border:1px solid var(--line);background:#fff;color:#334155;border-radius:999px;padding:9px 16px;
  font-size:13px;font-weight:600;cursor:pointer;transition:.18s}
.tab:hover{border-color:#9ed8b5;color:#166534}
.tab.active{background:#0f2e20;border-color:#0f2e20;color:#fff;box-shadow:0 8px 20px rgba(15,46,32,.18)}
main{max-width:1680px;margin:0 auto;padding:8px 40px 50px}
.tab-panel{display:none}
.tab-panel.active{display:block;animation:rise .22s ease-out}
@keyframes rise{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.workspace{display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:18px;align-items:start}
.diagram-panel{background:var(--panel);border:1px solid var(--line);border-radius:18px;box-shadow:var(--shadow);overflow:hidden}
.panel-head{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;padding:16px 18px;border-bottom:1px solid #edf2ef}
.panel-head h2{font-size:18px;margin:0}
.panel-head p{font-size:12px;color:var(--muted);margin:2px 0 0}
.toolbar{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:10px 14px;border-bottom:1px solid #edf2ef;
  background:linear-gradient(#fbfdfc,#f6faf8);font-size:11.5px;color:var(--muted);flex-wrap:wrap}
.legend{display:flex;gap:12px;flex-wrap:wrap;align-items:center}
.legend span{display:inline-flex;align-items:center;gap:5px}
.dot{width:22px;height:0;border-top:2px solid #64748b;display:inline-block}
.dot.dash{border-top-style:dashed}
.dot.red{border-color:var(--red);border-top-style:dashed}
.zoom-controls{display:flex;gap:6px;align-items:center}
.zbtn{border:1px solid var(--line);background:#fff;border-radius:8px;padding:4px 9px;font-size:12px;cursor:pointer;color:#334155}
.zbtn:hover{border-color:#9ed8b5;color:#166534}
.zoom-label{min-width:44px;text-align:center;font-variant-numeric:tabular-nums;color:#334155;font-weight:600}
.diagram-scroll{overflow:auto;max-height:calc(100vh - 250px);padding:14px;background:
  linear-gradient(#fff,#fff) padding-box, repeating-linear-gradient(0deg,#f1f5f3 0 1px,transparent 1px 24px);
  background-blend-mode:normal}
.diagram-stage{position:relative}
.diagram-stage svg{display:block;max-width:none!important;height:auto}
.steps-panel{background:var(--panel);border:1px solid var(--line);border-radius:18px;box-shadow:var(--shadow);overflow:hidden;
  position:sticky;top:70px;max-height:calc(100vh - 86px);display:flex;flex-direction:column}
.steps-panel .panel-head{padding:16px 18px}
.steps{overflow:auto;padding:10px 12px 16px}
.step{display:flex;gap:10px;width:100%;text-align:left;border:1px solid transparent;border-left:3px solid transparent;
  background:transparent;border-radius:10px;padding:10px 10px 10px 8px;cursor:pointer;font:inherit;color:inherit;transition:.16s}
.step:hover{background:#f7fbf8;border-color:#e2efe7}
.step.active{background:#f0fbf4;border-color:#b7e4c7;border-left-color:var(--green);box-shadow:0 4px 14px rgba(22,163,74,.08)}
.step .num{font-size:10px;font-weight:800;color:#94a3b8;letter-spacing:.08em;padding-top:3px;min-width:18px}
.step.active .num{color:var(--green)}
.step .body{display:flex;flex-direction:column;gap:4px;min-width:0}
.step .title{font-size:13px;font-weight:700;color:#1e293b}
.step .summary{font-size:11.5px;color:var(--muted);line-height:1.45}
.step .detail{display:none;margin-top:6px;padding-top:8px;border-top:1px dashed #cfe5d8}
.step.active .detail{display:block}
.step .desc{display:block;font-size:11.5px;color:#334155;line-height:1.6}
.step .refs{display:flex;flex-direction:column;gap:2px;margin-top:8px}
.step .refs code{font-size:10px;color:#166534;background:#eaf6ee;border:1px solid #d3ead9;border-radius:5px;padding:2px 5px;
  white-space:normal;word-break:break-all}
svg .node{cursor:pointer;transition:opacity .18s, filter .18s}
svg .node:hover{filter:drop-shadow(0 0 5px rgba(22,163,74,.45))}
svg.has-focus .edge{opacity:.15}
svg.has-focus .node{opacity:.22}
svg.has-focus .node.active{opacity:1}
svg .node.active polygon,svg .node.active path,svg .node.active ellipse{stroke:#f59e0b!important;stroke-width:2.6!important}
svg .node.active text{font-weight:700}
.evidence-wrap{display:grid;grid-template-columns:1fr 320px;gap:18px;align-items:start}
.evidence-card{background:var(--panel);border:1px solid var(--line);border-radius:18px;box-shadow:var(--shadow);overflow:hidden}
.evidence-card h2{font-size:17px;margin:0;padding:16px 18px;border-bottom:1px solid #edf2ef}
.table-scroll{overflow:auto}
table{border-collapse:collapse;width:100%;font-size:12px}
th,td{text-align:left;padding:10px 12px;border-bottom:1px solid #edf2ef;vertical-align:top}
th{position:sticky;top:0;background:#f7fbf9;color:#475569;font-size:10.5px;text-transform:uppercase;letter-spacing:.08em}
td code{font-family:"SFMono-Regular",Consolas,"Liberation Mono",monospace;font-size:11px;color:#0f3d2e}
.lines{display:block;color:#94a3b8;font-size:10px;margin-top:2px}
.tag{display:inline-block;background:#eef7f1;border:1px solid #d6eadc;color:#166534;border-radius:999px;padding:2px 8px;font-size:10.5px;white-space:nowrap}
.conf{font-size:10px;font-weight:800;letter-spacing:.06em;border-radius:999px;padding:2px 7px}
.conf.high{background:#dcfce7;color:#166534}
.conf.medium{background:#fef3c7;color:#92400e}
.side{display:flex;flex-direction:column;gap:18px}
.note-card{background:var(--panel);border:1px solid var(--line);border-radius:18px;box-shadow:var(--shadow);padding:18px}
.note-card h3{font-size:14px;margin:0 0 8px}
.note-card p,.note-card li{font-size:12px;color:#475569;line-height:1.65}
.note-card ul{margin:6px 0 0 18px;padding:0}
.note-card code{font-family:"SFMono-Regular",Consolas,monospace;font-size:11px;color:#0f3d2e;background:#eef7f1;border-radius:4px;padding:1px 4px}
.footer{max-width:1680px;margin:0 auto;padding:0 40px 40px;color:#94a3b8;font-size:11px}
@media (max-width:1120px){
  .workspace,.evidence-wrap{grid-template-columns:1fr}
  .steps-panel{position:static;max-height:none}
  .diagram-scroll{max-height:none}
  header.top,nav.tabs,main,.footer{padding-left:18px;padding-right:18px}
}
"""

JS = r"""
const FLOWS = __FLOWS__;
const state = {flow:null, zoom:{}, fitted:{}, step:{}};
const $ = (s,el=document)=>el.querySelector(s);
const $$ = (s,el=document)=>Array.from(el.querySelectorAll(s));

function showTab(id){
  $$('.tab').forEach(b=>b.classList.toggle('active', b.dataset.tab===id));
  $$('.tab-panel').forEach(p=>p.classList.toggle('active', p.id==='panel-'+id));
  state.flow=id;
  const panel=document.getElementById('panel-'+id);
  if(!panel || !FLOWS[id]) return;
  if(!state.zoom[id]) requestAnimationFrame(()=>applyZoom(id,.9));
}

function activateStep(flowId, stepId){
  const flow=FLOWS[flowId]; if(!flow) return;
  const step=flow.steps.find(s=>s.id===stepId); if(!step) return;
  const panel=document.getElementById('panel-'+flowId); if(!panel) return;
  const svg=$('svg',panel); if(!svg) return;
  svg.classList.add('has-focus');
  $$('g.node',svg).forEach(n=>n.classList.toggle('active', step.nodes.includes(n.id)));
  $$('.step',panel).forEach(c=>c.classList.toggle('active', c.dataset.step===stepId));
  state.step[flowId]=stepId;
  const card=$('.step[data-step="'+stepId+'"]',panel);
  if(card) card.scrollIntoView({block:'nearest',behavior:'smooth'});
}

function clearFocus(flowId){
  const panel=document.getElementById('panel-'+flowId); if(!panel) return;
  const svg=$('svg',panel); if(!svg) return;
  svg.classList.remove('has-focus');
  $$('g.node',svg).forEach(n=>n.classList.remove('active'));
  $$('.step',panel).forEach(c=>c.classList.remove('active'));
  state.step[flowId]=null;
}

function applyZoom(flowId,z){
  const panel=document.getElementById('panel-'+flowId); if(!panel) return;
  const stage=$('.diagram-stage',panel); const svg=$('svg',stage); if(!svg) return;
  const vb=svg.viewBox.baseVal; const w=vb.width, h=vb.height;
  z=Math.max(.28,Math.min(2.6,z));
  state.zoom[flowId]=z;
  stage.style.width=(w*z)+'px'; stage.style.height=(h*z)+'px';
  svg.style.width=w+'px'; svg.style.height=h+'px';
  svg.style.transformOrigin='top left'; svg.style.transform='scale('+z+')';
  const lab=$('.zoom-label',panel); if(lab) lab.textContent=Math.round(z*100)+'%';
}

function fitWidth(flowId){
  const panel=document.getElementById('panel-'+flowId); if(!panel) return;
  const scroller=$('.diagram-scroll',panel); const svg=$('svg',panel); if(!scroller||!svg) return;
  const w=svg.viewBox.baseVal.width || svg.getBoundingClientRect().width;
  const avail=Math.max(320, scroller.clientWidth-28);
  applyZoom(flowId, Math.min(1, avail/w));
}

function init(){
  $$('.tab').forEach(b=>b.addEventListener('click',()=>showTab(b.dataset.tab)));
  $$('.diagram-panel').forEach(panel=>{
    const flowId=panel.dataset.flow; const svg=$('svg',panel);
    if(svg){
      $$('g.node',svg).forEach(node=>{
        node.addEventListener('click',()=>{
          const step=FLOWS[flowId].steps.find(s=>s.nodes.includes(node.id));
          if(step) activateStep(flowId, step.id);
          else clearFocus(flowId);
        });
      });
      applyZoom(flowId, .9);
    }
    const minus=$('.zbtn[data-zoom="out"]',panel), plus=$('.zbtn[data-zoom="in"]',panel), fit=$('.zbtn[data-zoom="fit"]',panel);
    if(minus) minus.addEventListener('click',()=>applyZoom(flowId,(state.zoom[flowId]||1)-.12));
    if(plus) plus.addEventListener('click',()=>applyZoom(flowId,(state.zoom[flowId]||1)+.12));
    if(fit) fit.addEventListener('click',()=>fitWidth(flowId));
  });
  $$('.steps-panel').forEach(panel=>{
    const flowId=panel.closest('.tab-panel').id.replace('panel-','');
    $$('.step',panel).forEach(card=>card.addEventListener('click',()=>activateStep(flowId,card.dataset.step)));
  });
  showTab('overview');
  window.addEventListener('resize',()=>{ if(state.flow && state.zoom[state.flow]) applyZoom(state.flow,state.zoom[state.flow]); });
}
document.addEventListener('DOMContentLoaded',init);
"""

HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ROS1-SLAM 规划算法执行逻辑</title>
<style>__CSS__</style>
</head>
<body>
<header class="top">
  <div class="eyebrow">Architecture Flow · ROS1-SLAM</div>
  <h1>全局规划与局部规划：执行逻辑</h1>
  <p class="sub">Support A* 全局（默认）· PCT 实验 · Local Native 时空 A* 局部 · SCAN 局部备选 · 机器人能力视图</p>
  <div class="meta">
    <span>代码基线 <code>06ad7450</code></span>
    <span>生成 2026-12-22</span>
    <span>场景技能 flow-visualizer + graphviz</span>
    <span>点击节点或右侧步骤查看证据</span>
  </div>
</header>
<nav class="tabs" aria-label="视图切换">
  <button class="tab active" data-tab="overview" type="button">总览</button>
  <button class="tab" data-tab="global" type="button">全局规划</button>
  <button class="tab" data-tab="pct" type="button">PCT 实验</button>
  <button class="tab" data-tab="local" type="button">局部规划</button>
  <button class="tab" data-tab="scan" type="button">SCAN 备选</button>
  <button class="tab" data-tab="capability" type="button">机器人能力</button>
  <button class="tab" data-tab="evidence" type="button">证据与边界</button>
</nav>
<main>
  <section class="tab-panel active" id="panel-overview">
    <div class="workspace">
      <div class="diagram-panel" data-flow="overview">
        <div class="panel-head"><div><h2>规划栈总览</h2><p>实线默认链 · 虚线备选/反馈 · 红色失败/取消</p></div></div>
        <div class="toolbar">
          <div class="legend"><span><i class="dot"></i>默认执行</span><span><i class="dot" style="border-color:#a855f7;border-top-style:dashed"></i>PCT 实验</span><span><i class="dot dash"></i>备选/异步</span><span><i class="dot red"></i>失败/取消</span></div>
          <div class="zoom-controls"><button class="zbtn" data-zoom="out" type="button">−</button><span class="zoom-label">90%</span><button class="zbtn" data-zoom="in" type="button">+</button><button class="zbtn" data-zoom="fit" type="button">适应宽度</button></div>
        </div>
        <div class="diagram-scroll"><div class="diagram-stage">__SVG_OVERVIEW__</div></div>
      </div>
      <aside class="steps-panel">
        <div class="panel-head"><div><h2>执行步骤</h2><p>点击步骤或图中节点</p></div></div>
        <div class="steps">__STEPS_OVERVIEW__</div>
      </aside>
    </div>
  </section>

  <section class="tab-panel" id="panel-global">
    <div class="workspace">
      <div class="diagram-panel" data-flow="global">
        <div class="panel-head"><div><h2>全局规划：Support A*（默认）</h2><p>输入 → 契约/关联 → 格集/桥 → A* → Path → path_goal；PCT 实验另页，FAR 已退役</p></div></div>
        <div class="toolbar">
          <div class="legend"><span><i class="dot"></i>主路径</span><span><i class="dot dash"></i>循环 / 取消 / 可选视图</span><span>黄色菱形＝判断</span><span>PCT 见“PCT 实验”页；FAR 已退役</span></div>
          <div class="zoom-controls"><button class="zbtn" data-zoom="out" type="button">−</button><span class="zoom-label">90%</span><button class="zbtn" data-zoom="in" type="button">+</button><button class="zbtn" data-zoom="fit" type="button">适应宽度</button></div>
        </div>
        <div class="diagram-scroll"><div class="diagram-stage">__SVG_GLOBAL__</div></div>
      </div>
      <aside class="steps-panel">
        <div class="panel-head"><div><h2>执行步骤</h2><p>点击步骤或图中节点</p></div></div>
        <div class="steps">__STEPS_GLOBAL__</div>
      </aside>
    </div>
  </section>

  <section class="tab-panel" id="panel-pct">
    <div class="workspace">
      <div class="diagram-panel" data-flow="pct">
        <div class="panel-head"><div><h2>PCT 实验：多层 tomogram 全局规划</h2><p>独立 pct_stack.launch；未接入 mode_sim_bt.launch；输出 Path / path_task / Route / status</p></div></div>
        <div class="toolbar">
          <div class="legend"><span><i class="dot"></i>主路径</span><span><i class="dot dash"></i>循环 / 取消 / 可选消费</span><span>紫色虚线＝实验后端</span></div>
          <div class="zoom-controls"><button class="zbtn" data-zoom="out" type="button">−</button><span class="zoom-label">90%</span><button class="zbtn" data-zoom="in" type="button">+</button><button class="zbtn" data-zoom="fit" type="button">适应宽度</button></div>
        </div>
        <div class="diagram-scroll"><div class="diagram-stage">__SVG_PCT__</div></div>
      </div>
      <aside class="steps-panel">
        <div class="panel-head"><div><h2>执行步骤</h2><p>点击步骤或图中节点</p></div></div>
        <div class="steps">__STEPS_PCT__</div>
      </aside>
    </div>
  </section>

  <section class="tab-panel" id="panel-local">
    <div class="workspace">
      <div class="diagram-panel" data-flow="local">
        <div class="panel-head"><div><h2>局部规划：Local Native 时空 A*（默认）</h2><p>path_goal → 共享状态 → fork worker → 时空 A* → checker → 控制/跟踪 → cmd</p></div></div>
        <div class="toolbar">
          <div class="legend"><span><i class="dot"></i>主路径</span><span><i class="dot dash"></i>反馈 / 完成 / 取消</span><span>红色＝零速锁存</span></div>
          <div class="zoom-controls"><button class="zbtn" data-zoom="out" type="button">−</button><span class="zoom-label">90%</span><button class="zbtn" data-zoom="in" type="button">+</button><button class="zbtn" data-zoom="fit" type="button">适应宽度</button></div>
        </div>
        <div class="diagram-scroll"><div class="diagram-stage">__SVG_LOCAL__</div></div>
      </div>
      <aside class="steps-panel">
        <div class="panel-head"><div><h2>执行步骤</h2><p>点击步骤或图中节点</p></div></div>
        <div class="steps">__STEPS_LOCAL__</div>
      </aside>
    </div>
  </section>

  <section class="tab-panel" id="panel-scan">
    <div class="workspace">
      <div class="diagram-panel" data-flow="scan">
        <div class="panel-head"><div><h2>SCAN 局部：scan_local_bridge + scan_planner</h2><p>平台 local 契约 → SCAN FSM/B 样条 → bspline/命令门控 → /nav/local/cmd_vel_3d；无 BT 桥</p></div></div>
        <div class="toolbar">
          <div class="legend"><span><i class="dot"></i>主路径</span><span><i class="dot dash"></i>重试 / fail-safe / 门控</span><span>红色＝急停/放弃</span></div>
          <div class="zoom-controls"><button class="zbtn" data-zoom="out" type="button">−</button><span class="zoom-label">90%</span><button class="zbtn" data-zoom="in" type="button">+</button><button class="zbtn" data-zoom="fit" type="button">适应宽度</button></div>
        </div>
        <div class="diagram-scroll"><div class="diagram-stage">__SVG_SCAN__</div></div>
      </div>
      <aside class="steps-panel">
        <div class="panel-head"><div><h2>执行步骤</h2><p>点击步骤或图中节点</p></div></div>
        <div class="steps">__STEPS_SCAN__</div>
      </aside>
    </div>
  </section>

  <section class="tab-panel" id="panel-capability">
    <div class="workspace">
      <div class="diagram-panel" data-flow="capability">
        <div class="panel-head"><div><h2>机器人能力 / 通行视图</h2><p>lite3_robot_v2 + x86_sim policy → traversability_map/v1 → Support/PCT/local_native/SCAN（可选）</p></div></div>
        <div class="toolbar">
          <div class="legend"><span><i class="dot"></i>能力链</span><span><i class="dot dash"></i>可选消费 / 默认未接入</span><span>红色＝prohibited / 拒绝</span></div>
          <div class="zoom-controls"><button class="zbtn" data-zoom="out" type="button">−</button><span class="zoom-label">90%</span><button class="zbtn" data-zoom="in" type="button">+</button><button class="zbtn" data-zoom="fit" type="button">适应宽度</button></div>
        </div>
        <div class="diagram-scroll"><div class="diagram-stage">__SVG_CAPABILITY__</div></div>
      </div>
      <aside class="steps-panel">
        <div class="panel-head"><div><h2>执行步骤</h2><p>点击步骤或图中节点</p></div></div>
        <div class="steps">__STEPS_CAPABILITY__</div>
      </aside>
    </div>
  </section>

  <section class="tab-panel" id="panel-evidence">
    <div class="evidence-wrap">
      <div class="evidence-card">
        <h2>代码 / launch 证据</h2>
        <div class="table-scroll">
          <table>
            <thead><tr><th>分组</th><th>文件:行</th><th>用途</th><th>置信度</th></tr></thead>
            <tbody>__EVIDENCE_ROWS__</tbody>
          </table>
        </div>
      </div>
      <aside class="side">
        <div class="note-card">
          <h3>边界与未验证</h3>
          <ul>
            <li>本页基于 <code>06ad7450</code> 的代码与 launch 静态追踪，<strong>未重跑仿真</strong>；FAR/SCAN-BT 已于 2026-12-22 退役，运行验收状态以 R5-01 出口评估为准。</li>
            <li>默认链是 <code>mode_sim_bt.launch</code> 的 <code>global_backend=support</code> + <code>local_native</code>；FAR 和 SCAN 都是备选/独立链。</li>
            <li>FAR / far_planner / visibility_graph_msg 与 scan_bt_nav / scan_far_sim / scan_bt_bridge / far_scan_bridge 已于 2026-12-22 退役（b7150bac + 06ad7450）；当前 SCAN 只保留 scan_local_bridge + scan_planner。</li>
            <li>SCAN 上游五包只做执行链摘要，未逐行审计参数与数值行为。</li>
            <li>PCT 是实验后端，未接入默认 launch；已单列“PCT 实验”页，不与默认链混读。</li>
            <li>默认 <code>mode_sim_bt.launch</code> 不传 <code>robot_profile_json</code> / <code>traversability_view_json</code>；能力视图是可选/独立装配，<code>lite3_robot_v2</code> 的能力块为 declared+prohibited，不能直接当判定值。</li>
            <li><code>policy_sha256</code> 绑定既有视图；改 allowlist 会改变 digest，必须同步重建 views/证据。当前 policy 仍列 <code>scan_nav</code>，清理退役场景不要顺手改 policy。</li>
          </ul>
        </div>
        <div class="note-card">
          <h3>如何复现图</h3>
          <p>从仓库根执行：</p>
          <p><code>dot -Tsvg docs/architecture/planning-flow/planning-overview.dot -o docs/architecture/planning-flow/planning-overview.svg</code></p>
          <p>其余三张图同理。交互页直接打开 <code>planning-flow.html</code>，无需服务器。</p>
        </div>
        <div class="note-card">
          <h3>配套文件</h3>
          <p><a href="README.md">README.md</a> · <a href="planning-flow.evidence.md">planning-flow.evidence.md</a> · <a href="planning-flow.summary.md">planning-flow.summary.md</a></p>
        </div>
      </aside>
    </div>
  </section>
</main>
<div class="footer">Flow Visualizer + Graphviz · 只读代码证据 · 生成于 2026-12-22 · 未执行构建或仿真</div>
<script>__JS__</script>
</body>
</html>
"""


def main():
    doc = HTML
    doc = doc.replace('__CSS__', CSS)
    doc = doc.replace('__SVG_OVERVIEW__', svg_inline('planning-overview.svg', 'ov'))
    doc = doc.replace('__SVG_GLOBAL__', svg_inline('planning-global.svg', 'g'))
    doc = doc.replace('__SVG_PCT__', svg_inline('planning-pct.svg', 'p'))
    doc = doc.replace('__SVG_LOCAL__', svg_inline('planning-local.svg', 'l'))
    doc = doc.replace('__SVG_SCAN__', svg_inline('planning-scan.svg', 's'))
    doc = doc.replace('__SVG_CAPABILITY__', svg_inline('planning-capability.svg', 'c'))
    doc = doc.replace('__STEPS_OVERVIEW__', step_cards('overview'))
    doc = doc.replace('__STEPS_GLOBAL__', step_cards('global'))
    doc = doc.replace('__STEPS_PCT__', step_cards('pct'))
    doc = doc.replace('__STEPS_LOCAL__', step_cards('local'))
    doc = doc.replace('__STEPS_SCAN__', step_cards('scan'))
    doc = doc.replace('__STEPS_CAPABILITY__', step_cards('capability'))
    doc = doc.replace('__EVIDENCE_ROWS__', evidence_rows())
    doc = doc.replace('__FLOWS__', flow_json)
    doc = doc.replace('__JS__', JS.replace('__FLOWS__', flow_json))
    (BASE / 'planning-flow.html').write_text(doc, encoding='utf-8')
    print('wrote', BASE / 'planning-flow.html', len(doc), 'chars')


if __name__ == '__main__':
    main()
