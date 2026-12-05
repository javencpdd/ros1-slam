#!/usr/bin/env python3
"""R3-02 真实 ROS 线参考负控探针（隔离 master，自带编排，一条命令可复跑）。

切片 1 的负控没采到，当时的归因是 status latch 让 wait_for_message 拿到缓存帧。
复查后根因不止一条：控制循环**每帧都覆写 last_error**（无任务时写 E_LOCAL_NOT_READY），
参考被拒的错误只闪一帧就被盖掉。本片已让 accept_reference 单独维护
reference_error / reference_error_at（规划循环不覆盖），本探针据此采集。

做法：起独立 roscore + 本地执行节点，持续订阅 status（不读 latch 首帧），
逐条注入非法参考，只认注入时刻**之后**发布的那帧，比对 reference_error。

判据：八类错误码逐项命中才算 PASS；任一项超时或命中错码即 FAIL。
不起地图、不起规划循环，只验证参考消费的拒绝语义。
"""
import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

TOPICS = {
    'route': '/r302n/route',
    'waypoint_stream': '/r302n/waypoint_stream',
    'trajectory': '/r302n/trajectory_ref',
    'status': '/r302n/status',
}


def _route(mission, **over):
    # 不带 map_id / map_version：本探针只验与地图无关的拒绝语义，
    # 带上就会先撞 E_LOCAL_REFERENCE_MAP，把要测的那一条盖掉。
    payload = {
        'type_id': 'v9.route/1', 'schema_version': 1,
        'identity': {'mission_id': mission, 'path_revision': 1,
                     'execution_generation': 1},
        'route_id': 'r302-%d' % mission, 'frame_id': 'map',
        'valid_until': time.time() + 60.0,
        'waypoints': [[1.0, 0.0, 0.0, 's0']],
        'waypoint_index': 0,
    }
    payload.update(over)
    return payload


def _stream(mission, seq, **over):
    payload = {
        'type_id': 'v9.waypoint_stream/1', 'schema_version': 1,
        'identity': {'mission_id': mission, 'path_revision': 1,
                     'execution_generation': 1},
        'seq': seq,
        'validity': {'valid_until': time.time() + 60.0},
        'waypoints': [[1.0, 0.0, 0.0, 's0']],
        'waypoint_index': 0,
    }
    payload.update(over)
    return payload


def cases():
    """(名称, 通道, 原始载荷, 期望错误码)。载荷先编码成 JSON，非 dict 的用原文。"""
    return [
        ('malformed', 'route', 'not-json-at-all', 'E_LOCAL_REFERENCE_MALFORMED'),
        ('unknown_type', 'route',
         json.dumps(_route(11, type_id='v9.unknown/1')), 'E_LOCAL_REFERENCE_TYPE'),
        ('wrong_channel', 'waypoint_stream',
         json.dumps(_route(12)), 'E_LOCAL_REFERENCE_CHANNEL'),
        # 2026-12-04：Route 已是完整 v1 信封，identity/expired/empty/index 这类
        # 逐项拒绝语义在 WaypointStream 上仍由 accept_reference 直接判定；继续用
        # 旧精简 route 载荷会先被 v1 schema 判成 MALFORMED，测不到目标错误码。
        ('identity', 'waypoint_stream',
         json.dumps(_stream(0, 1)), 'E_LOCAL_REFERENCE_IDENTITY'),
        ('expired', 'waypoint_stream',
         json.dumps(_stream(13, 1, validity={'valid_until': time.time() - 5.0})),
         'E_LOCAL_REFERENCE_EXPIRED'),
        ('empty', 'waypoint_stream',
         json.dumps(_stream(14, 1, waypoints=[])), 'E_LOCAL_REFERENCE_EMPTY'),
        ('index', 'waypoint_stream',
         json.dumps(_stream(15, 1, waypoint_index=5)), 'E_LOCAL_REFERENCE_INDEX'),
        ('seq_regress', 'waypoint_stream',
         json.dumps(_stream(16, 7)), None),          # 先发一帧合法流打底
        ('seq_regress', 'waypoint_stream',
         json.dumps(_stream(16, 3)), 'E_LOCAL_REFERENCE_SEQ'),
    ]


def _spawn(argv, env, log_path):
    handle = open(log_path, 'ab')
    return subprocess.Popen(argv, stdout=handle, stderr=subprocess.STDOUT,
                            env=env, start_new_session=True)


def _stop(proc):
    if proc is None or proc.poll() is not None:
        return
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGINT)
        proc.wait(timeout=8)
    except (ProcessLookupError, subprocess.TimeoutExpired):
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--master-port', type=int, default=11399)
    parser.add_argument('--timeout', type=float, default=12.0, help='单例等待上限（秒）')
    parser.add_argument('--out', help='结果 JSON 落盘路径')
    parser.add_argument('--log-dir', default='/home/jack/.cache/r302-negative-probe')
    parser.add_argument('--node-script',
                        default=str(ROOT / 'navigation/algorithms/planning/local/'
                                          'lite3_local_planning/scripts/'
                                          'run_local_ros_node.py'),
                        help='本地执行节点入口（容器内须传容器路径；不用 rosrun，'
                             'profiles 下同名拷贝会让 rosrun 要求交互选择）')
    parser.add_argument('--map-json',
                        default=str(ROOT / 'navigation/platform/nav_platform/contracts/'
                                          'fixtures/map_single_floor.json'),
                        help='节点必需的支撑地图（只读装载，地图内容不参与本探针判据）')
    args = parser.parse_args(argv)

    log_dir = Path(args.log_dir)
    if log_dir.exists():
        shutil.rmtree(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    env = dict(os.environ)
    env['ROS_MASTER_URI'] = 'http://127.0.0.1:%d' % args.master_port
    # 日志目录必须可写：镜像把 ROS_LOG_DIR 指到只读挂载时会直接起不来 rosmaster。
    env.setdefault('ROS_LOG_DIR', str(log_dir / 'ros_log'))
    env.setdefault('ROS_HOME', str(log_dir / 'ros_home'))

    roscore = node = None
    try:
        roscore = _spawn(['roscore', '-p', str(args.master_port)], env, log_dir / 'roscore.log')
        time.sleep(3.0)
        for _ in range(20):                     # 最多再等 4 s；roscore 起得慢不算失败
            if roscore.poll() is None:
                break
            time.sleep(0.2)
        if roscore.poll() is not None:
            tail = (log_dir / 'roscore.log').read_text(errors='replace')[-1500:]
            print('roscore 未能启动，日志尾部见下（完整见 %s）:\n%s'
                  % (log_dir / 'roscore.log', tail))
            return 2

        node = _spawn([sys.executable, '-u', args.node_script,
                       '__name:=r302_negative_local',
                       '_map_json:=%s' % args.map_json,
                       '_route_topic:=%s' % TOPICS['route'],
                       '_waypoint_stream_topic:=%s' % TOPICS['waypoint_stream'],
                       '_trajectory_ref_topic:=%s' % TOPICS['trajectory'],
                       '_status_topic:=%s' % TOPICS['status']],
                      env, log_dir / 'node.log')

        os.environ['ROS_MASTER_URI'] = env['ROS_MASTER_URI']
        import rospy
        from std_msgs.msg import String

        rospy.init_node('r302_reference_negative_probe', disable_signals=True)
        received = []          # [(wall_time, dict)]
        lock_seen = []

        def on_status(msg):
            try:
                payload = json.loads(msg.data)
            except (TypeError, ValueError):
                return
            received.append((time.time(), payload))

        rospy.Subscriber(TOPICS['status'], String, on_status, queue_size=50)
        publishers = {name: rospy.Publisher(topic, String, queue_size=1, latch=False)
                      for name, topic in TOPICS.items() if name != 'status'}

        # 等第一帧 status，确认真实节点已进入控制循环
        deadline = time.time() + args.timeout
        while time.time() < deadline and not received:
            time.sleep(0.1)
        if not received:
            print('未收到任何 status 帧，节点可能未起；见 %s' % (log_dir / 'node.log'))
            return 3

        results = []
        ok_all = True
        for name, channel, raw, expected in cases():
            # 等订阅连接建立（前几例尤其要等）
            time.sleep(0.5)
            injected_at = time.time()
            publishers[channel].publish(String(data=raw if isinstance(raw, str) else json.dumps(raw)))
            if expected is None:
                # 打底帧：等它被接受，reference 记录出现
                end = time.time() + args.timeout
                while time.time() < end:
                    if any(t > injected_at and p.get('reference') for t, p in received):
                        break
                    time.sleep(0.05)
                continue
            hit = None
            end = time.time() + args.timeout
            while time.time() < end:
                fresh = [(t, p) for t, p in received if t > injected_at]
                for _t, payload in fresh:
                    if payload.get('reference_error'):
                        hit = payload.get('reference_error')
                        break
                if hit:
                    break
                time.sleep(0.05)
            passed = hit == expected
            ok_all = ok_all and passed
            results.append({'case': name, 'expected': expected, 'observed': hit,
                            'ok': passed})

        report = {'ok': ok_all, 'master': env['ROS_MASTER_URI'],
                  'status_frames': len(received), 'cases': results}
        text = json.dumps(report, ensure_ascii=False, indent=1)
        print(text)
        if args.out:
            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.out).write_text(text + '\n', encoding='utf-8')
        return 0 if ok_all else 1
    finally:
        try:
            import rospy
            rospy.signal_shutdown('probe done')
        except Exception:
            pass
        _stop(node)
        _stop(roscore)


if __name__ == '__main__':
    sys.exit(main())
