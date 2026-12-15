#!/usr/bin/env python3
"""生成 Foxglove 三类诊断布局（定位 / 导航 / 任务）。

为什么单独三份（2026-11-27）：M2 出问题时看的东西完全不同——定位要看 z 与
reason/detail；导航要看全局/局部路径、障碍与速度；任务要看 BT 事件序列与取消确认。
一份"什么都放一点"的布局在故障时反而看不清。

只生成 JSON（不连桥、不改 ROS 状态）。话题名按**实际图**核过，不按默认猜。
用法：gen_foxglove_layouts.py [输出目录，默认 docker/foxglove]
"""
import json
import os
import sys

PCD_TOPICS = {"/cloud_registered": {"visible": True, "colorBy": "z", "pointShape": "circle",
                                    "pointSize": 0.04, "decayTime": 0}}


def panel_3d(name, title, topics, pcd=True):
    t = dict(PCD_TOPICS) if pcd else {}
    t.update(topics)
    t["/tf"] = {"visible": True, "axisScale": 1}
    # ★configById 的值就是**面板自身配置**★，不能再包 {id,title,config}：
    # 面板类型由 key 前缀（"3D!"）表达，包一层会让客户端认不出类型，
    # 报"未知的面板类型：{...}"（2026-11-27 实测）。
    return {name: {"cameraState": {"distance": 12, "fovy": 0.7853981852531433,
                                              "near": 0.1, "far": 5000, "perspective": True,
                                              "phi": 0.7853981852531433, "target": [0, 0, 0],
                                              "targetOffset": [0, 0, 0], "thetaOffset": 0},
                              "followMode": "follow-pose",
                              "scene": {"enableStats": False,
                                        "grid": {"color": "#248eff", "divisions": 10, "size": 40},
                                        "labelScaleFactor": 1},
            "topics": t, "transforms": {}}}


def panel_raw(name, title, topic):
    return {name: {"topicName": topic}}  # 只读文本


def mk(lid, lname, panels, tree):
    """Foxglove 布局的**顶层**格式（2026-11-27 实测：包一层 id/name/data 会报"不兼容的布局"）。

    客户端认的是顶层 `configById` + `layout`（JSON 字符串）+ 三个空容器；
    多余的外壳字段会让它判定为"不是 Foxglove 布局"。
    """
    return {"configById": panels,
            "globalVariables": {},
            "userNodes": {},
            "playbackConfig": {"speed": 1},
            "layout": json.dumps(tree, ensure_ascii=False)}


def replay_layouts(out_dir):
    """R4-01C 归档回放布局：EST/规划/任务身份/Safety/命令镜像，GT 默认关闭。

    RECORDER 未录点云，回放域无 /cloud_registered；GT 用独立标签并默认隐藏。
    命令与目标只出现在 /visualization/replay/... 镜像，不绑生产话题名。
    """
    nav = {}
    nav.update(panel_3d("3D!replay", "3D · R4-01C 回放（EST/规划/目标）",
                        {"/nav/local/pose": {"visible": True},
                         "/nav/3d/global/path": {"visible": True},
                         "/visualization/replay/goal": {"visible": True},
                         "/visualization/replay/local_goal": {"visible": False},
                         "/sim/odom_gt": {"visible": False}}, pcd=False))
    nav.update(panel_raw("RawMessages!safety", "Safety status（REPLAY）", "/nav/safety/status"))
    nav_tree = {"direction": "row", "first": "3D!replay",
                "second": "RawMessages!safety", "splitPercentage": 70}

    task = {}
    task.update(panel_raw("RawMessages!goal_task", "任务身份（mission/goal_task）", "/nav/bt/goal_task"))
    task.update(panel_raw("RawMessages!bt", "BT status", "/nav/bt/status"))
    task_tree = {"direction": "row", "first": "RawMessages!goal_task",
                 "second": "RawMessages!bt", "splitPercentage": 50}

    stop = {}
    stop.update(panel_raw("RawMessages!stop", "Safety stop_status", "/nav/safety/stop_status"))
    stop.update(panel_raw("RawMessages!cmd", "命令镜像（display-only）",
                          "/visualization/replay/cmd_vel"))
    stop_tree = {"direction": "row", "first": "RawMessages!stop",
                 "second": "RawMessages!cmd", "splitPercentage": 50}

    files = {
        'ros1_slam_replay_layout.json': mk('ros1-slam-replay', 'ros1-slam R4-01C 回放 · 导航', nav, nav_tree),
        'ros1_slam_replay_task_layout.json': mk('ros1-slam-replay-task', 'ros1-slam R4-01C 回放 · 任务', task, task_tree),
        'ros1_slam_replay_stop_layout.json': mk('ros1-slam-replay-stop', 'ros1-slam R4-01C 回放 · 停稳', stop, stop_tree),
    }
    for fname, payload in files.items():
        path = os.path.join(out_dir, fname)
        with open(path, 'w', encoding='utf-8') as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=1)
        print('wrote', path)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    replay = '--replay' in sys.argv[1:]
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__),
                                             '..', '..', '..', '..'))
    out_dir = args[0] if args else os.path.join(repo_root, 'docker', 'foxglove')
    os.makedirs(out_dir, exist_ok=True)
    if replay:
        replay_layouts(out_dir)
        return 0

    loc = {}
    loc.update(panel_3d("3D!loc", "3D · 定位（pose/TF/点云）",
                        {"/nav/local/pose": {"visible": True},
                         "/sim/odom_gt": {"visible": True},
                         "/rslidar_points": {"visible": False}}))
    loc.update(panel_raw("RawMessages!loc_status", "local status（reason/detail/age）",
                         "/nav/local/status"))
    loc_tree = {"direction": "row", "first": "3D!loc",
                "second": "RawMessages!loc_status", "splitPercentage": 65}

    nav = {}
    nav.update(panel_3d("3D!nav", "3D · 导航（路径/障碍/地形）",
                        {"/nav/3d/global/path": {"visible": True},
                         "/nav/gait_guard/path": {"visible": True},
                         "/nav/local/trajectory": {"visible": True},
                         "/nav/local/obstacles": {"visible": True},
                         "/terrain_cloud": {"visible": False, "colorBy": "z"}}))
    nav.update(panel_raw("RawMessages!nav_status", "local status", "/nav/local/status"))
    nav_tree = {"direction": "row", "first": "3D!nav",
                "second": "RawMessages!nav_status", "splitPercentage": 70}

    task = {}
    task.update(panel_raw("RawMessages!bt", "BT status（event/seq/outcome）", "/nav/bt/status"))
    task.update(panel_raw("RawMessages!cancel", "local cancel_ack", "/nav/local/cancel_ack"))
    task_tree = {"direction": "row", "first": "RawMessages!bt",
                 "second": "RawMessages!cancel", "splitPercentage": 60}

    files = {
        'ros1_slam_sim_loc_layout.json': mk('ros1-slam-sim-loc', 'ros1-slam 仿真 · 定位诊断', loc, loc_tree),
        'ros1_slam_sim_nav_layout.json': mk('ros1-slam-sim-nav', 'ros1-slam 仿真 · 导航诊断', nav, nav_tree),
        'ros1_slam_sim_task_layout.json': mk('ros1-slam-sim-task', 'ros1-slam 仿真 · 任务生命周期', task, task_tree),
    }
    for fname, payload in files.items():
        path = os.path.join(out_dir, fname)
        with open(path, 'w', encoding='utf-8') as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=1)
        print('wrote', path)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
