#!/usr/bin/env python3
"""Build the self-contained system architecture page."""
import html
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent

FLOWS = {
    'landscape': {
        'title': '系统全景',
        'subtitle': '操作者 / 主机面 → ROS1-SLAM 运行系统 → 仿真 / 外部 / 构建证据',
        'steps': [
            {'id': 'host', 'num': '01', 'title': '操作者与主机面',
             'summary': 'Console UI/agent 白名单启停；web 只作文档面。',
             'desc': 'Console UI :8780 与 host agent 负责白名单启停 demo 栈、只读订阅 ROS 和任务下发；web/ 与 data/console 是 host-only，不进 Lite3/M20 target 或机器人镜像。',
             'refs': ['subprojects/console/README.md:1-30', 'README.md:13-31', 'note/架构/项目架构与目录.md:7-27'],
             'nodes': ['ls_operator', 'ls_console_ui', 'ls_console_agent', 'ls_web', 'ls_host_note']},
            {'id': 'orchestration', 'num': '02', 'title': '编排 / 装配',
             'summary': 'nav_bt 目标顺序；nav_platform manifest/graph/Assembly；task_tools 不在运行链。',
             'desc': 'nav_bt 拥有任务顺序、取消与有界恢复；nav_platform 负责 manifest/graph、组件组合、执行域/身份守卫与 ProcessRunner；task_tools 是位点录制/步态/UDP 工具，不在导航运行链。',
             'refs': ['navigation/platform/nav_bt/README.md:1-20', 'navigation/platform/nav_platform/README.md:1-40', 'note/架构/项目架构与目录.md:5-27'],
             'nodes': ['ls_bt', 'ls_platform', 'ls_task_tools']},
            {'id': 'perception', 'num': '03', 'title': '感知 / 建图 / 定位',
             'summary': 'Mid360/IMU → Super-LIO（默认）/Faster-LIO；MCL/HDL/NDT。',
             'desc': 'drivers 提供传感器与 qnx2ros；mapping 默认 Super-LIO，Faster-LIO 是显式对比入口；localization 承载 MCL 3DL/HDL，NDT 只是 monitor；perception 提供障碍/语义/高程桥。',
             'refs': ['navigation/README.md:20-60', 'navigation/robots/bringup/launch/mode_mapping.launch:1-45', 'navigation/robots/bringup/launch/mode_localize.launch:1-45'],
             'nodes': ['ls_sensors', 'ls_lio', 'ls_localization', 'ls_perception']},
            {'id': 'planning', 'num': '04', 'title': '规划 / 跟踪',
             'summary': 'Support（默认）/ PCT（实验）；Local Native（默认）/ SCAN（可选）。',
             'desc': '全局默认 Support A*，PCT 为多层 tomogram 实验后端；局部默认 Local Native 时空 A*，SCAN 通过 scan_local_graph/scan_local_bridge 作为可选 local 角色；tracking 负责轨迹切片与命令适配。',
             'refs': ['navigation/algorithms/planning/global/spatial/support/README.md:1-35', 'navigation/algorithms/planning/global/spatial/pct/README.md:1-35', 'navigation/algorithms/planning/local/spatial/local_native/README.md:1-30', 'navigation/algorithms/planning/local/spatial/scan/README.md:1-33'],
             'nodes': ['ls_global', 'ls_local', 'ls_tracking']},
            {'id': 'safety', 'num': '05', 'title': '安全 / 执行',
             'summary': 'navigation_safety 唯一 /cmd_vel 写者；carrier/drivers/gait 执行。',
             'desc': 'navigation_safety 提供唯一最终运动授权与速度仲裁（mux/supervisor/hold）；robots/bringup 与 carrier/drivers/gait 负责 Gazebo/Lite3 执行边界与反馈；仿真/真机各有独立入口和授权边界。',
             'refs': ['navigation/platform/navigation_safety/README.md:1-25', 'navigation/robots/bringup/launch/mode_sim_bt.launch:1-96', 'note/架构/项目架构与目录.md:84-95'],
             'nodes': ['ls_safety', 'ls_robots']},
            {'id': 'data', 'num': '06', 'title': '契约 / 地图 / 数据',
             'summary': 'schemas、nav_maps/map_service、可选能力视图、host-local 数据。',
             'desc': 'navigation/interfaces 是 map/task/robot/route schema 与校验器的公共面；navigation/maps 提供注册、版本、摘要、查询/缓存/增量；traversability view 是可选能力层；data/maps 是 host-local 数据面。',
             'refs': ['navigation/interfaces/README.md:1-40', 'navigation/maps/nav_maps/README.md:1-5', 'navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json:1-65'],
             'nodes': ['ls_interfaces', 'ls_maps', 'ls_trav', 'ls_data']},
            {'id': 'external', 'num': '07', 'title': '仿真 / 外部依赖',
             'summary': 'Gazebo/仿真分仓、ROS1 Noetic、Lite3/Mid360、MuJoCo、第三方算法。',
             'desc': 'subprojects/simulation 自持 Gazebo world/carrier/资产与 Mid360 插件；ROS1 Noetic、Gazebo、Lite3/Mid360 硬件、MuJoCo 资产与第三方算法原件是外部依赖；仿真结果不能当真实定位/真机能力。',
             'refs': ['subprojects/simulation/README.md:1-40', 'note/架构/项目架构与目录.md:29-53', 'tooling/build/README.md:1-30'],
             'nodes': ['ls_sim', 'ls_gazebo', 'ls_hw', 'ls_mujoco', 'ls_ros', 'ls_upstream']},
            {'id': 'build', 'num': '08', 'title': '构建 / 验证 / 证据',
             'summary': 'target_workspace → workspaces 代际；Docker；verification/gates；note 证据。',
             'desc': 'tooling/build 从 navigation + simulation 生成 robot/x86_sim 安装代际；Docker builder/runtime/sim-viz 共用同一计划器；verification + scripts/verify 是统一验证/门禁；note/进度 保存证据与失败原件。FAR/SCAN-BT/P4 HDL suite 已于 2026-12-22 退役。',
             'refs': ['tooling/build/README.md:1-67', 'docker/README.md:1-40', 'navigation/verification/README.md:1-35'],
             'nodes': ['ls_build', 'ls_docker', 'ls_ws', 'ls_verify', 'ls_evidence', 'ls_retired']},
        ],
    },
    'runtime': {
        'title': '运行时链',
        'subtitle': '传感器 → 建图/定位 → 全局/局部 → 安全仲裁 → 载体；含 Console/验证/失败边界',
        'steps': [
            {'id': 'sensors', 'num': '01', 'title': '传感器 / 输入',
             'summary': 'Mid360/IMU、底盘 odom、map/registry、BT goal。',
             'desc': 'Mid360/IMU 与 qnx2ros 提供点云/IMU/odom；data/maps + registry 提供 support_map 与地图身份；/nav/bt/goal 是任务入口。',
             'refs': ['navigation/robots/bringup/launch/mode_mapping.launch:1-45', 'navigation/robots/bringup/launch/mode_sim_bt.launch:1-96'],
             'nodes': ['rt_mid360', 'rt_odom', 'rt_map_in', 'rt_goal']},
            {'id': 'state', 'num': '02', 'title': '建图 / 定位 / 感知',
             'summary': 'Super-LIO（默认）/Faster-LIO；MCL/HDL；障碍/语义/高程；TF/cloud。',
             'desc': 'LIO 输出 /Odometry、/cloud_registered 与 TF；localization 提供 pose/localization_ok；perception 提供障碍/语义/高程；三者共同给规划提供状态与地图更新。',
             'refs': ['navigation/robots/bringup/launch/mode_mapping.launch:1-45', 'navigation/robots/bringup/launch/mode_localize.launch:1-45', 'note/架构/项目架构与目录.md:29-53'],
             'nodes': ['rt_lio', 'rt_loc', 'rt_perc', 'rt_tf']},
            {'id': 'orchestration', 'num': '03', 'title': '装配与 BT',
             'summary': 'Assembly 启动节点；BT 拥有目标顺序/取消/恢复。',
             'desc': 'nav_platform Assembly 从 manifest/graph 启动 ROS 节点，执行域/身份守卫在启动前生效；BT 接收 /nav/bt/goal，负责目标顺序、取消与有界恢复，不重实现规划。',
             'refs': ['navigation/platform/nav_platform/README.md:1-40', 'navigation/platform/nav_bt/README.md:1-20', 'navigation/platform/nav_bt/launch/bt_console.launch:1-30'],
             'nodes': ['rt_assembly', 'rt_bt']},
            {'id': 'global', 'num': '04', 'title': '全局规划与路径交接',
             'summary': 'Support（默认）/PCT（实验）→ Path/Route → path_goal。',
             'desc': 'Support 在支撑面栅格上做有界 A*；PCT 在每 XY 多层 tomogram 上按 transition_cost 搜索；path_goal 只取首个未到达点，带 mission/revision 身份下发。',
             'refs': ['navigation/algorithms/planning/global/spatial/support/support_planner.py:139-510', 'navigation/algorithms/planning/global/spatial/pct/pct_planner.py:126-504', 'navigation/algorithms/planning/global/spatial/support/README.md:1-35'],
             'nodes': ['rt_global', 'rt_pathgoal']},
            {'id': 'local', 'num': '05', 'title': '局部规划 / 跟踪',
             'summary': 'Local Native（默认）/SCAN（可选）→ tracking。',
             'desc': 'Local Native 在支撑面 × 栅格 × 时间上搜有限时域，track_segment 按反馈执行；SCAN 通过 scan_local_graph/scan_local_bridge 接入，FSM+B 样条；tracking 做轨迹切片与命令适配。',
             'refs': ['navigation/algorithms/planning/local/spatial/local_native/planner_core.py:116-686', 'navigation/robots/bringup/launch/scan_local_graph.launch:1-104', 'navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py:384-442'],
             'nodes': ['rt_local', 'rt_scan', 'rt_track']},
            {'id': 'safety', 'num': '06', 'title': '安全仲裁与执行',
             'summary': '候选速度 → navigation_safety → /cmd_vel → carrier/drivers/gait。',
             'desc': 'navigation_safety 是唯一最终运动授权和 /cmd_vel 写者；carrier/drivers/gait 发往 Gazebo 或 Lite3；反馈 odom/传感回灌。',
             'refs': ['navigation/platform/navigation_safety/README.md:1-25', 'navigation/robots/bringup/launch/mode_sim_bt.launch:1-96', 'navigation/platform/navigation_safety/config/cmd_vel_mux.yaml:1-40'],
             'nodes': ['rt_safety', 'rt_carrier', 'rt_robot']},
            {'id': 'observability', 'num': '07', 'title': '能力 / Console / 验证',
             'summary': '可选能力视图；Console 只读；verification/gates。',
             'desc': 'traversability view 是可选能力层，默认未接；Console 只读 ROS + 白名单启停；verification/catalog 与 scripts/verify 做 preflight、gate 和回归。',
             'refs': ['navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json:1-77', 'subprojects/console/README.md:1-30', 'navigation/verification/README.md:1-35'],
             'nodes': ['rt_trav', 'rt_console', 'rt_verify']},
            {'id': 'boundary', 'num': '08', 'title': '失败 / 退役边界',
             'summary': '心跳/时钟/代次/有效期失效 → 零速；FAR/SCAN-BT 已退役。',
             'desc': 'pose/obstacles/localization 心跳、时钟、地图代次、轨迹有效期任一失效都会零速/stop latch；FAR、SCAN-BT bridges、P4 HDL suite 已于 2026-12-22 退役。',
             'refs': ['navigation/algorithms/planning/local/spatial/local_native/ros_node_signals.py:29-96', 'navigation/algorithms/planning/local/spatial/local_native/ros_node_control.py:178-330', 'navigation/platform/navigation_safety/README.md:1-25'],
             'nodes': ['rt_fail', 'rt_retired']},
        ],
    },
    'layers': {
        'title': '源码分层',
        'subtitle': '导航源码唯一权威根 → 算法/平台/机器人/地图/仿真/Console → 构建与证据',
        'steps': [
            {'id': 'contracts', 'num': '01', 'title': '契约 / 数据面',
             'summary': 'interfaces、maps/map_service、data/maps registry。',
             'desc': 'navigation/interfaces 是公共 schema/消息/校验器；navigation/maps 负责注册、版本、摘要、查询/缓存/增量；data/maps 是 host-local 数据。',
             'refs': ['navigation/interfaces/README.md:1-40', 'navigation/maps/nav_maps/README.md:1-5', 'navigation/README.md:1-20'],
             'nodes': ['ly_interfaces', 'ly_maps', 'ly_data']},
            {'id': 'common', 'num': '02', 'title': '公共算法底座',
             'summary': 'geometry、pose_safety、trajectory_validation、traversability、local_motion。',
             'desc': 'geometry 提供格索引/RLE/support_map；pose_safety 提供位姿/时钟/命令适配；trajectory_validation 做支撑/净空/运动学检查；traversability 是能力视图；local_motion 提供 cmd3d/仲裁适配。',
             'refs': ['navigation/algorithms/common/geometry/README.md:1-40', 'navigation/algorithms/common/traversability/navigation_traversability/map_v1.py:86-251', 'navigation/algorithms/common/pose_safety/pose_safety/__init__.py:1-40'],
             'nodes': ['ly_geometry', 'ly_pose', 'ly_traj', 'ly_trav', 'ly_motion']},
            {'id': 'algorithms', 'num': '03', 'title': '算法域',
             'summary': 'mapping/localization/perception/planning/tracking。',
             'desc': 'mapping 含 Super-LIO/Faster-LIO/pcd2grid；localization 含 MCL/HDL/NDT monitor；planning 含 Support/PCT 与 Local Native/SCAN；tracking 负责片段跟踪与命令适配。',
             'refs': ['navigation/README.md:20-60', 'note/架构/项目架构与目录.md:29-53', 'navigation/algorithms/planning/local/spatial/local_native/README.md:1-30'],
             'nodes': ['ly_mapping', 'ly_loc', 'ly_perc', 'ly_global', 'ly_local', 'ly_track']},
            {'id': 'platform', 'num': '04', 'title': '平台域',
             'summary': 'nav_platform、nav_bt、navigation_safety、task_tools。',
             'desc': 'nav_platform 负责 manifest/graph/Assembly/运行；nav_bt 负责任务顺序/取消/恢复；navigation_safety 是唯一最终运动授权与 /cmd_vel 写者；task_tools 不在导航运行链。',
             'refs': ['navigation/platform/nav_platform/README.md:1-40', 'navigation/platform/nav_bt/README.md:1-20', 'navigation/platform/navigation_safety/README.md:1-25'],
             'nodes': ['ly_navplatform', 'ly_bt', 'ly_safety', 'ly_tasks']},
            {'id': 'robots', 'num': '05', 'title': '机器人域',
             'summary': 'drivers/bringup、capability、gait/calibration。',
             'desc': 'drivers/bringup 提供传感器、mode_*.launch 与 carrier；capability 提供 robot.v2/能力查询（当前 declared+prohibited）；gait/calibration 提供步态、标定与外参。',
             'refs': ['navigation/robots/bringup/README.md:1-40', 'navigation/robots/capability/robots_capability/capability.py:1-45', 'navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json:1-65'],
             'nodes': ['ly_robots', 'ly_cap', 'ly_gait']},
            {'id': 'sim-console', 'num': '06', 'title': '仿真 / Console',
             'summary': 'simulation 独立 ws；Console host-only。',
             'desc': 'subprojects/simulation 是独立 catkin 工作区（world/asset/Mid360 插件）；subprojects/console 是 host-only agent/UI/scenario；二者不互相 import P1 源码。',
             'refs': ['subprojects/simulation/README.md:1-40', 'subprojects/console/README.md:1-30', 'note/架构/项目架构与目录.md:7-27'],
             'nodes': ['ly_sim', 'ly_console']},
            {'id': 'build', 'num': '07', 'title': '构建 / 验证 / 证据',
             'summary': 'target_workspace → workspaces；verification/gates；note 证据。',
             'desc': 'tooling/build 从 navigation + simulation 生成 robot/x86_sim 安装代际；workspaces/navigation/<target>/<abi>/<key> 含 install.ready/identity；verification+scripts/verify 做编目/门禁；note/进度 存证据与失败原件。',
             'refs': ['tooling/build/README.md:1-67', 'navigation/verification/README.md:1-35', 'README.md:23-31'],
             'nodes': ['ly_build', 'ly_ws', 'ly_verify', 'ly_evidence']},
        ],
    },
}

EVIDENCE = [
    ('系统边界', 'README.md', '13-31', '源码根、仿真/Console、构建与文档入口', 'high'),
    ('系统边界', 'note/架构/项目架构与目录.md', '1-120', '两条装配链、源码分层、运行入口与数据边界', 'high'),
    ('导航总览', 'navigation/README.md', '1-80', 'Navigation 目标源码根、组件职责与入口', 'high'),
    ('默认运行', 'navigation/robots/bringup/launch/mode_sim_bt.launch', '1-96', '固定 support + local_native + BT/安全链', 'high'),
    ('建图', 'navigation/robots/bringup/launch/mode_mapping.launch', '1-45', 'SUP + drivers + Super-LIO（默认）/Faster-LIO', 'high'),
    ('定位', 'navigation/robots/bringup/launch/mode_localize.launch', '1-45', 'SUP + drivers + HDL + safety', 'high'),
    ('平台', 'navigation/platform/nav_platform/README.md', '1-40', 'manifest/graph/Assembly/运行/回归', 'high'),
    ('BT', 'navigation/platform/nav_bt/README.md', '1-20', 'BT 拥有任务顺序/取消/恢复', 'high'),
    ('安全', 'navigation/platform/navigation_safety/README.md', '1-25', '唯一授权与 /cmd_vel 写者', 'high'),
    ('全局默认', 'navigation/algorithms/planning/global/spatial/support/README.md', '1-35', 'Support 支撑图 A*', 'high'),
    ('全局实验', 'navigation/algorithms/planning/global/spatial/pct/README.md', '1-35', 'PCT 多层 tomogram；Console two_floor 可选', 'high'),
    ('局部默认', 'navigation/algorithms/planning/local/spatial/local_native/README.md', '1-30', 'Local Native 时空 A* 与命令边界', 'high'),
    ('SCAN 局部', 'navigation/robots/bringup/launch/scan_local_graph.launch', '1-104', 'scan_local_bridge + 70_scan + scan_planner', 'high'),
    ('地图', 'navigation/maps/nav_maps/README.md', '1-5', '注册/版本/摘要/发布', 'high'),
    ('契约', 'navigation/interfaces/README.md', '1-40', '公共 schema/消息/校验器', 'high'),
    ('仿真', 'subprojects/simulation/README.md', '1-40', '独立 ws、world/asset、Mid360 插件', 'high'),
    ('Console', 'subprojects/console/README.md', '1-30', 'host-only agent/UI/scenario', 'high'),
    ('构建', 'tooling/build/README.md', '1-67', 'target_workspace/phases/profiles/隔离空间', 'high'),
    ('Docker', 'docker/README.md', '1-40', 'builder/runtime/sim-viz 容器', 'high'),
    ('验证', 'navigation/verification/README.md', '1-35', 'catalog/runner/evaluator/退出码', 'high'),
    ('能力', 'navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json', '1-65', 'Lite3 declared+prohibited 能力', 'high'),
    ('能力策略', 'navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json', '1-77', 'x86_sim scoped policy；grants_motion=false', 'high'),
]


def svg_inline(name, prefix):
    text = (BASE / name).read_text(encoding='utf-8')
    text = re.sub(r'<\?xml[^>]*\?>\s*', '', text)
    text = re.sub(r'<!DOCTYPE[^>]*>\s*', '', text)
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
            '<span class="num">%s</span><span class="body">'
            '<span class="title">%s</span><span class="summary">%s</span>'
            '<span class="detail"><span class="desc">%s</span><span class="refs">%s</span></span>'
            '</span></button>' % (
                html.escape(step['id']), html.escape(step['num']),
                html.escape(step['title']), html.escape(step['summary']),
                html.escape(step['desc']), refs))
    return '\n'.join(out)


def evidence_rows():
    out = []
    for group, path, lines, purpose, confidence in EVIDENCE:
        out.append('<tr><td><span class="tag">%s</span></td><td><code>%s</code><span class="lines">%s</span></td><td>%s</td><td><span class="conf %s">%s</span></td></tr>' % (
            html.escape(group), html.escape(path), html.escape(lines), html.escape(purpose), confidence, confidence.upper()))
    return '\n'.join(out)


CSS = r"""
:root{--bg:#f4f7f5;--panel:#fff;--ink:#0f172a;--muted:#64748b;--line:#dbe4e0;--green:#16a34a;--teal:#0d9488;--amber:#d97706;--violet:#7c3aed;--red:#dc2626;--blue:#0284c7;--shadow:0 18px 50px rgba(15,23,42,.08)}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:radial-gradient(1200px 600px at 12% -10%,#e5f6ec 0,transparent 55%),var(--bg);color:var(--ink);font-family:"Noto Sans CJK SC","Source Han Sans SC","PingFang SC","Microsoft YaHei",system-ui,sans-serif;line-height:1.55}
header.top{padding:34px 40px 18px;max-width:1680px;margin:0 auto}.eyebrow{font-size:11px;letter-spacing:.22em;text-transform:uppercase;color:var(--green);font-weight:700}
h1{font-size:clamp(26px,3.2vw,42px);line-height:1.12;margin:10px 0 8px;letter-spacing:-.02em}.sub{color:#334155;font-size:15px;margin:0 0 14px}.meta{display:flex;gap:14px;flex-wrap:wrap;color:var(--muted);font-size:12px}.meta code{background:#eaf1ed;border:1px solid #d6e3db;border-radius:6px;padding:1px 6px;color:#14532d}
nav.tabs{max-width:1680px;margin:0 auto;padding:10px 40px;display:flex;gap:8px;flex-wrap:wrap;position:sticky;top:0;z-index:20;background:rgba(244,247,245,.92);backdrop-filter:blur(12px)}
.tab{border:1px solid var(--line);background:#fff;color:#334155;border-radius:999px;padding:9px 16px;font-size:13px;font-weight:600;cursor:pointer;transition:.18s}.tab:hover{border-color:#9ed8b5;color:#166534}.tab.active{background:#0f2e20;border-color:#0f2e20;color:#fff;box-shadow:0 8px 20px rgba(15,46,32,.18)}
main{max-width:1680px;margin:0 auto;padding:8px 40px 50px}.tab-panel{display:none}.tab-panel.active{display:block;animation:rise .22s ease-out}@keyframes rise{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.workspace{display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:18px;align-items:start}.diagram-panel,.steps-panel,.evidence-card,.note-card{background:var(--panel);border:1px solid var(--line);border-radius:18px;box-shadow:var(--shadow);overflow:hidden}.diagram-panel{overflow:hidden}
.panel-head{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;padding:16px 18px;border-bottom:1px solid #edf2ef}.panel-head h2{font-size:18px;margin:0}.panel-head p{font-size:12px;color:var(--muted);margin:2px 0 0}
.toolbar{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:10px 14px;border-bottom:1px solid #edf2ef;background:linear-gradient(#fbfdfc,#f6faf8);font-size:11.5px;color:var(--muted);flex-wrap:wrap}.legend{display:flex;gap:12px;flex-wrap:wrap;align-items:center}.legend span{display:inline-flex;align-items:center;gap:5px}.dot{width:22px;height:0;border-top:2px solid #64748b;display:inline-block}.dot.dash{border-top-style:dashed}.dot.red{border-color:var(--red);border-top-style:dashed}.zoom-controls{display:flex;gap:6px;align-items:center}.zbtn{border:1px solid var(--line);background:#fff;border-radius:8px;padding:4px 9px;font-size:12px;cursor:pointer;color:#334155}.zbtn:hover{border-color:#9ed8b5;color:#166534}.zoom-label{min-width:44px;text-align:center;font-variant-numeric:tabular-nums;color:#334155;font-weight:600}
.diagram-scroll{overflow:auto;max-height:calc(100vh - 250px);padding:14px;background:linear-gradient(#fff,#fff) padding-box,repeating-linear-gradient(0deg,#f1f5f3 0 1px,transparent 1px 24px)}.diagram-stage{position:relative}.diagram-stage svg{display:block;max-width:none!important;height:auto}
.steps-panel{position:sticky;top:70px;max-height:calc(100vh - 86px);display:flex;flex-direction:column}.steps{overflow:auto;padding:10px 12px 16px}.step{display:flex;gap:10px;width:100%;text-align:left;border:1px solid transparent;border-left:3px solid transparent;background:transparent;border-radius:10px;padding:10px 10px 10px 8px;cursor:pointer;font:inherit;color:inherit;transition:.16s}.step:hover{background:#f7fbf8;border-color:#e2efe7}.step.active{background:#f0fbf4;border-color:#b7e4c7;border-left-color:var(--green);box-shadow:0 4px 14px rgba(22,163,74,.08)}.step .num{font-size:10px;font-weight:800;color:#94a3b8;letter-spacing:.08em;padding-top:3px;min-width:18px}.step.active .num{color:var(--green)}.step .body{display:flex;flex-direction:column;gap:4px;min-width:0}.step .title{font-size:13px;font-weight:700;color:#1e293b}.step .summary{font-size:11.5px;color:var(--muted);line-height:1.45}.step .detail{display:none;margin-top:6px;padding-top:8px;border-top:1px dashed #cfe5d8}.step.active .detail{display:block}.step .desc{display:block;font-size:11.5px;color:#334155;line-height:1.6}.step .refs{display:flex;flex-direction:column;gap:2px;margin-top:8px}.step .refs code{font-size:10px;color:#166534;background:#eaf6ee;border:1px solid #d3ead9;border-radius:5px;padding:2px 5px;white-space:normal;word-break:break-all}
svg .node{cursor:pointer;transition:opacity .18s,filter .18s}svg .node:hover{filter:drop-shadow(0 0 5px rgba(22,163,74,.45))}svg.has-focus .edge{opacity:.15}svg.has-focus .node{opacity:.22}svg.has-focus .node.active{opacity:1}svg .node.active polygon,svg .node.active path,svg .node.active ellipse{stroke:#f59e0b!important;stroke-width:2.6!important}svg .node.active text{font-weight:700}
.evidence-wrap{display:grid;grid-template-columns:1fr 320px;gap:18px;align-items:start}.evidence-card h2{font-size:17px;margin:0;padding:16px 18px;border-bottom:1px solid #edf2ef}.table-scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-size:12px}th,td{text-align:left;padding:10px 12px;border-bottom:1px solid #edf2ef;vertical-align:top}th{position:sticky;top:0;background:#f7fbf9;color:#475569;font-size:10.5px;text-transform:uppercase;letter-spacing:.08em}td code{font-family:"SFMono-Regular",Consolas,"Liberation Mono",monospace;font-size:11px;color:#0f3d2e}.lines{display:block;color:#94a3b8;font-size:10px;margin-top:2px}.tag{display:inline-block;background:#eef7f1;border:1px solid #d6eadc;color:#166534;border-radius:999px;padding:2px 8px;font-size:10.5px;white-space:nowrap}.conf{font-size:10px;font-weight:800;letter-spacing:.06em;border-radius:999px;padding:2px 7px}.conf.high{background:#dcfce7;color:#166534}.conf.medium{background:#fef3c7;color:#92400e}
.side{display:flex;flex-direction:column;gap:18px}.note-card{padding:18px}.note-card h3{font-size:14px;margin:0 0 8px}.note-card p,.note-card li{font-size:12px;color:#475569;line-height:1.65}.note-card ul{margin:6px 0 0 18px;padding:0}.note-card code{font-family:"SFMono-Regular",Consolas,monospace;font-size:11px;color:#0f3d2e;background:#eef7f1;border-radius:4px;padding:1px 4px}
.footer{max-width:1680px;margin:0 auto;padding:0 40px 40px;color:#94a3b8;font-size:11px}@media(max-width:1120px){.workspace,.evidence-wrap{grid-template-columns:1fr}.steps-panel{position:static;max-height:none}.diagram-scroll{max-height:none}header.top,nav.tabs,main,.footer{padding-left:18px;padding-right:18px}}
"""

JS = r"""
const FLOWS=__FLOWS__;const state={flow:null,zoom:{},step:{}};const $=(s,el=document)=>el.querySelector(s);const $$=(s,el=document)=>Array.from(el.querySelectorAll(s));
function showTab(id){$$('.tab').forEach(b=>b.classList.toggle('active',b.dataset.tab===id));$$('.tab-panel').forEach(p=>p.classList.toggle('active',p.id==='panel-'+id));state.flow=id;const p=document.getElementById('panel-'+id);if(p&&FLOWS[id]&&!state.zoom[id])requestAnimationFrame(()=>applyZoom(id,.9));}
function activateStep(flowId,stepId){const flow=FLOWS[flowId];if(!flow)return;const step=flow.steps.find(s=>s.id===stepId);if(!step)return;const p=document.getElementById('panel-'+flowId);if(!p)return;const svg=$('svg',p);if(!svg)return;svg.classList.add('has-focus');$$('g.node',svg).forEach(n=>n.classList.toggle('active',step.nodes.includes(n.id)));$$('.step',p).forEach(c=>c.classList.toggle('active',c.dataset.step===stepId));state.step[flowId]=stepId;const card=$('.step[data-step="'+stepId+'"]',p);if(card)card.scrollIntoView({block:'nearest',behavior:'smooth'});}
function clearFocus(flowId){const p=document.getElementById('panel-'+flowId);if(!p)return;const svg=$('svg',p);if(!svg)return;svg.classList.remove('has-focus');$$('g.node',svg).forEach(n=>n.classList.remove('active'));$$('.step',p).forEach(c=>c.classList.remove('active'));state.step[flowId]=null;}
function applyZoom(flowId,z){const p=document.getElementById('panel-'+flowId);if(!p)return;const stage=$('.diagram-stage',p);const svg=$('svg',stage);if(!svg)return;const vb=svg.viewBox.baseVal,w=vb.width,h=vb.height;z=Math.max(.25,Math.min(2.6,z));state.zoom[flowId]=z;stage.style.width=(w*z)+'px';stage.style.height=(h*z)+'px';svg.style.width=w+'px';svg.style.height=h+'px';svg.style.transformOrigin='top left';svg.style.transform='scale('+z+')';const lab=$('.zoom-label',p);if(lab)lab.textContent=Math.round(z*100)+'%';}
function fitWidth(flowId){const p=document.getElementById('panel-'+flowId);if(!p)return;const sc=$('.diagram-scroll',p),svg=$('svg',p);if(!sc||!svg)return;const w=svg.viewBox.baseVal.width||svg.getBoundingClientRect().width;applyZoom(flowId,Math.min(1,Math.max(320,sc.clientWidth-28)/w));}
function init(){$$('.tab').forEach(b=>b.addEventListener('click',()=>showTab(b.dataset.tab)));$$('.diagram-panel').forEach(p=>{const flowId=p.dataset.flow,svg=$('svg',p);if(svg){$$('g.node',svg).forEach(n=>n.addEventListener('click',()=>{const step=FLOWS[flowId].steps.find(s=>s.nodes.includes(n.id));if(step)activateStep(flowId,step.id);else clearFocus(flowId);}));applyZoom(flowId,.9);}const minus=$('.zbtn[data-zoom="out"]',p),plus=$('.zbtn[data-zoom="in"]',p),fit=$('.zbtn[data-zoom="fit"]',p);if(minus)minus.addEventListener('click',()=>applyZoom(flowId,(state.zoom[flowId]||.9)-.12));if(plus)plus.addEventListener('click',()=>applyZoom(flowId,(state.zoom[flowId]||.9)+.12));if(fit)fit.addEventListener('click',()=>fitWidth(flowId));});$$('.steps-panel').forEach(p=>{const flowId=p.closest('.tab-panel').id.replace('panel-','');$$('.step',p).forEach(c=>c.addEventListener('click',()=>activateStep(flowId,c.dataset.step)));});showTab('landscape');window.addEventListener('resize',()=>{if(state.flow&&state.zoom[state.flow])applyZoom(state.flow,state.zoom[state.flow]);});}
document.addEventListener('DOMContentLoaded',init);
"""

HTML = r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>ROS1-SLAM 系统架构</title><style>__CSS__</style></head><body>
<header class="top"><div class="eyebrow">Architecture Model · ROS1-SLAM</div><h1>ROS1-SLAM 系统架构</h1><p class="sub">操作者 / Console → 感知/定位 → 规划/跟踪 → 安全仲裁 → Gazebo / Lite3；含源码分层与构建证据</p><div class="meta"><span>代码基线 <code>06ad7450</code></span><span>生成 2026-12-22</span><span>场景技能 system-modeler + graphviz</span><span>点击节点或右侧步骤查看证据</span></div></header>
<nav class="tabs"><button class="tab active" data-tab="landscape" type="button">系统全景</button><button class="tab" data-tab="runtime" type="button">运行时链</button><button class="tab" data-tab="layers" type="button">源码分层</button><button class="tab" data-tab="evidence" type="button">证据与边界</button></nav>
<main>
<section class="tab-panel active" id="panel-landscape"><div class="workspace"><div class="diagram-panel" data-flow="landscape"><div class="panel-head"><div><h2>系统全景</h2><p>主机面 / ROS1-SLAM 运行系统 / 仿真 / 构建证据 / 外部依赖</p></div></div><div class="toolbar"><div class="legend"><span><i class="dot"></i>运行/依赖</span><span><i class="dot dash"></i>装配/只读/可选</span><span><i class="dot red"></i>退役/拒绝</span></div><div class="zoom-controls"><button class="zbtn" data-zoom="out" type="button">−</button><span class="zoom-label">90%</span><button class="zbtn" data-zoom="in" type="button">+</button><button class="zbtn" data-zoom="fit" type="button">适应宽度</button></div></div><div class="diagram-scroll"><div class="diagram-stage">__SVG_LANDSCAPE__</div></div></div><aside class="steps-panel"><div class="panel-head"><div><h2>系统分区</h2><p>点击步骤或图中节点</p></div></div><div class="steps">__STEPS_LANDSCAPE__</div></aside></div></section>
<section class="tab-panel" id="panel-runtime"><div class="workspace"><div class="diagram-panel" data-flow="runtime"><div class="panel-head"><div><h2>运行时链</h2><p>传感器 → 建图/定位 → 全局/局部 → 安全 → carrier；含 Console/验证/失败边界</p></div></div><div class="toolbar"><div class="legend"><span><i class="dot"></i>数据/命令</span><span><i class="dot dash"></i>装配/只读/可选</span><span><i class="dot red"></i>失败/退役</span></div><div class="zoom-controls"><button class="zbtn" data-zoom="out" type="button">−</button><span class="zoom-label">90%</span><button class="zbtn" data-zoom="in" type="button">+</button><button class="zbtn" data-zoom="fit" type="button">适应宽度</button></div></div><div class="diagram-scroll"><div class="diagram-stage">__SVG_RUNTIME__</div></div></div><aside class="steps-panel"><div class="panel-head"><div><h2>执行步骤</h2><p>点击步骤或图中节点</p></div></div><div class="steps">__STEPS_RUNTIME__</div></aside></div></section>
<section class="tab-panel" id="panel-layers"><div class="workspace"><div class="diagram-panel" data-flow="layers"><div class="panel-head"><div><h2>源码分层</h2><p>契约/数据 → 公共算法 → 算法域 → 平台/机器人 → 仿真/Console → 构建/证据</p></div></div><div class="toolbar"><div class="legend"><span><i class="dot"></i>依赖/使用</span><span><i class="dot dash"></i>构建/观测/可选</span><span><i class="dot red"></i>能力/退役</span></div><div class="zoom-controls"><button class="zbtn" data-zoom="out" type="button">−</button><span class="zoom-label">90%</span><button class="zbtn" data-zoom="in" type="button">+</button><button class="zbtn" data-zoom="fit" type="button">适应宽度</button></div></div><div class="diagram-scroll"><div class="diagram-stage">__SVG_LAYERS__</div></div></div><aside class="steps-panel"><div class="panel-head"><div><h2>分层</h2><p>点击步骤或图中节点</p></div></div><div class="steps">__STEPS_LAYERS__</div></aside></div></section>
<section class="tab-panel" id="panel-evidence"><div class="evidence-wrap"><div class="evidence-card"><h2>代码 / launch / 文档证据</h2><div class="table-scroll"><table><thead><tr><th>分组</th><th>文件:行</th><th>用途</th><th>置信度</th></tr></thead><tbody>__EVIDENCE_ROWS__</tbody></table></div></div><aside class="side"><div class="note-card"><h3>边界与未验证</h3><ul><li>本页基于 <code>06ad7450</code> 的代码/launch/README 静态追踪，未重跑仿真，不构成验收或真机许可。</li><li>FAR / far_planner / visibility_graph_msg、scan_bt_nav / scan_far_sim / scan_bt_bridge / far_scan_bridge、P4 HDL suite 已于 2026-12-22 退役；当前 SCAN 只保留 scan_local_graph + scan_local_bridge + scan_planner。</li><li>默认链是 <code>mode_sim_bt.launch</code> 的固定 support + local_native；PCT 是 Console two_floor 可选实验；SCAN 是可选 local 角色。</li><li>机器人能力视图是可选/独立装配；默认未传 <code>robot_profile_json</code>/<code>traversability_view_json</code>，且 <code>lite3_robot_v2</code> 能力块为 declared+prohibited。</li><li>policy_sha256 绑定既有视图；改 allowlist 会改变 digest，必须同步重建 views/证据。</li></ul></div><div class="note-card"><h3>如何复现</h3><p>从仓库根执行：</p><p><code>dot -Tsvg docs/architecture/system-architecture/system-landscape.dot -o docs/architecture/system-architecture/system-landscape.svg</code></p><p>运行时/分层图同理，再执行 <code>python3 build_page.py</code>。</p></div></aside></div></section>
</main><div class="footer">System Modeler + Graphviz · 只读代码证据 · 生成于 2026-12-22 · 未执行构建或仿真</div><script>__JS__</script></body></html>"""


def main():
    doc = HTML.replace('__CSS__', CSS)
    doc = doc.replace('__SVG_LANDSCAPE__', svg_inline('system-landscape.svg', 'ls'))
    doc = doc.replace('__SVG_RUNTIME__', svg_inline('system-runtime.svg', 'rt'))
    doc = doc.replace('__SVG_LAYERS__', svg_inline('system-layers.svg', 'ly'))
    doc = doc.replace('__STEPS_LANDSCAPE__', step_cards('landscape'))
    doc = doc.replace('__STEPS_RUNTIME__', step_cards('runtime'))
    doc = doc.replace('__STEPS_LAYERS__', step_cards('layers'))
    doc = doc.replace('__EVIDENCE_ROWS__', evidence_rows())
    doc = doc.replace('__JS__', JS.replace('__FLOWS__', json.dumps(FLOWS, ensure_ascii=False)))
    (BASE / 'system-architecture.html').write_text(doc, encoding='utf-8')
    print('wrote', BASE / 'system-architecture.html', len(doc), 'chars')


if __name__ == '__main__':
    main()
