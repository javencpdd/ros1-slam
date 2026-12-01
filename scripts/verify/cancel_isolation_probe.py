#!/usr/bin/env python3
"""取消隔离探针：停止请求只撤运动权，不停 SLAM/定位（v9.1 R2-04 F 项）。

改造后 BT 取消不再写速度，只发 `v9.stop_request/1` 给 Safety。要证的是两件事：
  1) 停止请求到达后 Safety 立即撤权（进入 HOLD）；
  2) 定位链**继续出数据**（样本数持续增长、状态仍 healthy）——取消不该把 SLAM 一起停掉。

不启 Gazebo：loc 节点用合成 odom 驱动，Safety 用 launch 起公共核心。
输出 JSON；rc 0 PASS / 1 FAIL / 9 INVALID。
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time

import rospy
from nav_msgs.msg import Odometry
from std_msgs.msg import String

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
LOC = os.path.join(REPO, 'ws', 'src', '90_platform', 'v8_platform', 'framework', 'nodes',
                   'localization_node.py')
EXTRINSICS = os.path.join(REPO, 'ws', 'src', '90_platform', 'v8_platform', 'configs', 'lite3',
                          'robot_extrinsics.json')
ODOM = '/probe/odom'
LOC_STATUS = '/v8/local/localization_status'
STOP = '/v8/safety/stop'
HEALTH = '/v8/safety/health'
SAFETY_STATUS = '/v8/safety/status'


class Recorder:
    def __init__(self):
        self.lock = threading.Lock()
        self.statuses = []
        self.health = []
        self.safety_status = []
        self._stop = threading.Event()
        rospy.Subscriber(LOC_STATUS, String, self.on_status, queue_size=100)
        rospy.Subscriber(HEALTH, String, self.on_health, queue_size=100)
        rospy.Subscriber(SAFETY_STATUS, String, self.on_safety_status, queue_size=100)
        self.odom_pub = rospy.Publisher(ODOM, Odometry, queue_size=20)

    def on_status(self, msg):
        try:
            payload = json.loads(msg.data)
        except ValueError:
            return
        with self.lock:
            self.statuses.append((time.monotonic(), payload))

    def on_health(self, msg):
        try:
            payload = json.loads(msg.data)
        except ValueError:
            return
        if payload.get('source_id') == 'safety':
            with self.lock:
                self.health.append((time.monotonic(), payload))

    def on_safety_status(self, msg):
        with self.lock:
            self.safety_status.append((time.monotonic(), msg.data))

    def latest(self):
        with self.lock:
            return self.statuses[-1][1] if self.statuses else {}

    def spin(self):
        rate = rospy.Rate(20)
        x = 0.0
        while not self._stop.is_set() and not rospy.is_shutdown():
            x += 0.01
            message = Odometry()
            message.header.stamp = rospy.Time.now()
            message.header.frame_id = 'camera_init'
            message.child_frame_id = 'body'
            message.pose.pose.position.x = x
            message.pose.pose.position.z = 0.45
            message.pose.pose.orientation.w = 1.0
            self.odom_pub.publish(message)
            rate.sleep()

    def stop(self):
        self._stop.set()


def wait_for(predicate, timeout, step=0.1):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(step)
    return False


def spawn(argv):
    return subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            universal_newlines=True, preexec_fn=os.setsid)


def terminate(proc):
    if proc is None or proc.poll() is not None:
        return
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except OSError:
        pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except OSError:
            pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default='')
    args = parser.parse_args()

    rospy.init_node('cancel_isolation_probe', anonymous=True, disable_signals=True)
    rec = Recorder()
    result = {}
    loc = safety = None
    try:
        loc = spawn([sys.executable, LOC,
                     '_source:=faster_lio', '_lio_topic:=' + ODOM,
                     '_t2_source:=extrinsics', '_extrinsics_file:=' + EXTRINSICS,
                     '_frame:=map', '_lio_to_map:=false', '_quality:=converged',
                     '_localization_topic:=/v8/local/localization_ok'])
        safety = spawn(['roslaunch', '--screen', 'navigation_safety', 'safety_core_sim.launch'])
        threading.Thread(target=rec.spin, name='odom', daemon=True).start()

        if not wait_for(lambda: (rec.latest() or {}).get('state') == 'healthy', 25):
            result.update({'verdict': 'INVALID', 'reason': 'localization never healthy'})
            return report(result, args.out, 9)
        time.sleep(1.5)
        before = int((rec.latest() or {}).get('samples') or 0)
        if before < 5:
            result.update({'verdict': 'INVALID', 'reason': 'localization not sampling'})
            return report(result, args.out, 9)

        stop_pub = rospy.Publisher(STOP, String, queue_size=5)
        time.sleep(0.5)
        stop_pub.publish(String(data=json.dumps({
            'type_id': 'v9.stop_request/1', 'schema_version': 1, 'stop_seq': 1,
            'scope': 'task', 'reason': 'bt_cancel', 'origin': 'bt',
            'execution_generation': 0})))
        # Safety 自己的状态面是 "STATE|gen=N|detail"，不是 health 的 JSON。
        revoked = wait_for(lambda: any(text.startswith('HOLD') for _, text in rec.safety_status), 6)
        time.sleep(2.5)
        after = int((rec.latest() or {}).get('samples') or 0)
        state_after = (rec.latest() or {}).get('state')
        result.update({
            'samples_before': before,
            'samples_after': after,
            'samples_grew': after > before,
            'loc_state_after_stop': state_after,
            'safety_revoked': revoked,
            'safety_status_tail': [text for _, text in rec.safety_status][-3:],
        })
        good = revoked and after > before and state_after == 'healthy'
        result['verdict'] = 'PASS' if good else 'FAIL'
        result['reason'] = ('stop request revoked motion, localisation kept running' if good
                            else 'either safety did not revoke or localisation stalled')
        return report(result, args.out, 0 if good else 1)
    finally:
        rec.stop()
        terminate(safety)
        terminate(loc)


def report(result, out, rc):
    text = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False, default=str)
    print(text)
    if out:
        with open(out, 'w', encoding='utf-8') as stream:
            stream.write(text + '\n')
    raise SystemExit(rc)


if __name__ == '__main__':
    main()
