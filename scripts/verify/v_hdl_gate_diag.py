#!/usr/bin/env python3
"""v_hdl_gate_diag.py — hdl_gate 命名 relay 的起停/切断/恢复诊断（三态，不改判据）。

做什么：
  1. 代际绑定：记录安装代际 build_key 与 install.ready.json／identity.json 的 sha256；
  2. 管件正控：自建 /hdl_odom_raw 源（确定性斜坡），起 `topic_tools relay ... __name:=hdl_gate`，
     记录 /hdl_odom 的计数、频率与内容对照；
  3. 反控：`rosnode kill /hdl_gate` 后 /hdl_odom 断流，而源仍在发；
  4. 恢复：重起 relay 后 /hdl_odom 恢复且内容续接。

用法（容器内）：
  ROS_MASTER_URI 由本脚本钉到 http://127.0.0.1:11399（先用 --check 确认端口空闲）。
  python3 v_hdl_gate_diag.py --out <json> --prefix <gen>/install

rc：0 全过；1 有控制不过；9 前置不成立（端口占用/roscore 起不来）。
本脚本不启动 HDL 算法、不改任何阈值；locloss 判据不在此脚本内（另跑 safety_probe）。
"""
import argparse
import hashlib
import json
import math
import os
import signal
import socket
import subprocess
import sys
import time

MASTER_PORT = 11399
SRC = '/hdl_odom_raw'
DST = '/hdl_odom'
GATE_NAME = 'hdl_gate'
RAMP_HZ = 10.0


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def port_free(port, host='127.0.0.1'):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.settimeout(0.3)
        return s.connect_ex((host, port)) != 0
    finally:
        s.close()


def summarize(times, values=None):
    """返回计数/频率/值域；times 为 wall 秒列表。"""
    out = {'count': len(times)}
    if len(times) >= 2:
        span = times[-1] - times[0]
        out['hz'] = round((len(times) - 1) / span, 2) if span > 0 else 0.0
        out['span_s'] = round(span, 3)
    if values:
        out['vmin'] = round(min(values), 4)
        out['vmax'] = round(max(values), 4)
    return out


def ramp_ok(values, lo, hi):
    """收到的值必须落在 [lo,hi] 且严格递增（斜坡源）。"""
    if len(values) < 2:
        return False
    if min(values) < lo or max(values) > hi:
        return False
    return all(b > a for a, b in zip(values, values[1:]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True, help='证据 JSON 路径')
    ap.add_argument('--prefix', required=True, help='安装代际 install 前缀')
    ap.add_argument('--real', action='store_true', help='保留：真实 HDL 链（本版不实现，记 INVALID）')
    ap.add_argument('--attach', action='store_true',
                    help='附着既有 master（不启 roscore、不造合成源），用真实 /hdl_odom_raw')
    ap.add_argument('--master', default='http://127.0.0.1:%d' % MASTER_PORT)
    ap.add_argument('--wait-src-s', type=float, default=0.0, help='attach 模式等待源话题出数的秒数')
    ap.add_argument('--src', default=SRC)
    ap.add_argument('--dst', default=DST)
    ap.add_argument('--gate-name', default=GATE_NAME)
    a = ap.parse_args()

    ev = {'ros_master': a.master,
          'generated_at': time.strftime('%Y-%m-%d %H:%M:%S %Z'),
          'prefix': os.path.abspath(a.prefix)}
    gen_root = os.path.dirname(os.path.abspath(a.prefix))
    for name in ('install.ready.json', 'identity.json'):
        p = os.path.join(gen_root, name)
        ev.setdefault('identity', {})[name] = (
            {'path': p, 'sha256': sha256_file(p)} if os.path.isfile(p) else {'path': p, 'missing': True})
    ev['identity']['build_key'] = os.path.basename(gen_root)

    if not a.attach and not port_free(MASTER_PORT):
        ev['verdict'] = 'INVALID'
        ev['reason'] = 'port %d 已被占用（须空）' % MASTER_PORT
        with open(a.out, 'w') as fh:
            json.dump(ev, fh, ensure_ascii=False, indent=2)
        print('INVALID: port busy')
        return 9

    env = dict(os.environ)
    env['ROS_MASTER_URI'] = a.master
    if a.attach:
        env['ROS_MASTER_URI'] = a.master
    env['ROS_IP'] = '127.0.0.1'
    env.pop('ROS_HOSTNAME', None)
    os.environ.update({'ROS_MASTER_URI': a.master, 'ROS_IP': '127.0.0.1'})
    os.environ.pop('ROS_HOSTNAME', None)
    setup = os.path.join(os.path.abspath(a.prefix), 'setup.bash')
    env['PYTHONPATH'] = os.path.join(os.path.abspath(a.prefix), 'lib', 'python3', 'dist-packages') + \
        (':' + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')

    import rosgraph
    import rospy
    from geometry_msgs.msg import Twist
    from nav_msgs.msg import Odometry

    roscore_log = open(a.out + '.roscore.log', 'w')
    roscore = None
    if not a.attach:
        roscore = subprocess.Popen(['roscore', '-p', str(MASTER_PORT)], env=env,
                                   stdout=roscore_log, stderr=subprocess.STDOUT,
                                   start_new_session=True)
    relay = None

    def stop_relay():
        nonlocal relay
        if relay is not None and relay.poll() is None:
            relay.terminate()
            try:
                relay.wait(timeout=5)
            except subprocess.TimeoutExpired:
                relay.kill()
        relay = None

    def start_relay():
        nonlocal relay
        relay = subprocess.Popen(['rosrun', 'topic_tools', 'relay', a.src, a.dst,
                                  '__name:=%s' % a.gate_name],
                                 env=env, stdout=open(a.out + '.relay.log', 'a'),
                                 stderr=subprocess.STDOUT, start_new_session=True)

    try:
        deadline = time.time() + 20
        while time.time() < deadline:
            try:
                rosgraph.Master('/v_hdl_gate_diag').getPid()
                break
            except Exception:
                time.sleep(0.3)
        else:
            ev['verdict'] = 'INVALID'
            ev['reason'] = 'roscore 20 s 内未就绪'
            return 9

        rospy.init_node('v_hdl_gate_diag', disable_signals=True)
        state = {'t0': time.time(), 'sent': [], 'recv': []}
        msg_type = Odometry if a.attach else Twist
        pub = None if a.attach else rospy.Publisher(a.src, Twist, queue_size=50)

        def value_of(m):
            return float(m.pose.pose.position.x) if a.attach else float(m.linear.x)

        def src_cb(m):
            state['sent'].append((time.time(), value_of(m)))

        def dst_cb(m):
            state['recv'].append((time.time(), value_of(m)))

        rospy.Subscriber(a.src, msg_type, src_cb, queue_size=100)
        rospy.Subscriber(a.dst, msg_type, dst_cb, queue_size=100)

        def tick(_evt):
            t = time.time() - state['t0']
            m = Twist()
            m.linear.x = round(0.1 + 0.001 * t, 4)
            pub.publish(m)

        timer = rospy.Timer(rospy.Duration(1.0 / RAMP_HZ), tick) if not a.attach else None

        def window(seconds):
            n0 = len(state['recv'])
            time.sleep(seconds)
            return state['recv'][n0:]

        time.sleep(1.0)          # 等订阅建立
        if a.attach and a.wait_src_s > 0:
            deadline = time.time() + a.wait_src_s
            while time.time() < deadline and not state['sent']:
                time.sleep(0.5)
        if a.attach:
            ev['source'] = {'topic': a.src, 'pre_gate': summarize([t for t, _ in state['sent']])}
            if not state['sent']:
                ev['real'] = {'status': 'INVALID', 'reason': '%s 无数据（真实 HDL 链未出流）' % a.src}
                ev['verdict'] = 'INVALID'
                raise SystemExit(9)
        start_relay()
        time.sleep(5.0)
        got = window(3.0)
        sent_window = state['sent'][-20:]
        ev['plumbing'] = {'start': {
            'recv': summarize([t for t, _ in got]),
            'values': [v for _, v in got][:5],
            'ramp_ok': ramp_ok([v for _, v in got], -1.0, 10.0),
            'src_total': len(state['sent']),
        }}

        # 反控：kill 命名 relay
        subprocess.call(['rosnode', 'kill', '/%s' % a.gate_name], env=env,
                        stdout=open(a.out + '.kill.log', 'a'), stderr=subprocess.STDOUT)
        time.sleep(1.0)
        n_before = len(state['sent'])
        cut = window(5.0)
        ev['plumbing']['cut'] = {
            'recv': summarize([t for t, _ in cut]),
            'src_advance': len(state['sent']) - n_before,
        }
        nodes = subprocess.run(['rosnode', 'list'], env=env, capture_output=True,
                               text=True, timeout=10).stdout.split()
        ev['plumbing']['cut']['gate_listed'] = ('/%s' % a.gate_name) in nodes

        # 恢复：重起 relay
        start_relay()
        time.sleep(2.0)
        rec = window(3.0)
        ev['plumbing']['recover'] = {
            'recv': summarize([t for t, _ in rec]),
            'values': [v for _, v in rec][:5],
            'ramp_ok': ramp_ok([v for _, v in rec], 0.0, 60.0),
        }

        if a.attach:
            ok = (ev['plumbing']['start']['recv'].get('count', 0) >= 5
                  and ev['plumbing']['cut']['recv']['count'] == 0
                  and ev['plumbing']['cut']['src_advance'] >= 10
                  and not ev['plumbing']['cut']['gate_listed']
                  and ev['plumbing']['recover']['recv'].get('count', 0) >= 5)
        else:
            ok = (ev['plumbing']['start']['recv'].get('count', 0) >= 10
                  and ev['plumbing']['start']['ramp_ok']
                  and ev['plumbing']['cut']['recv']['count'] == 0
                  and ev['plumbing']['cut']['src_advance'] >= 20
                  and not ev['plumbing']['cut']['gate_listed']
                  and ev['plumbing']['recover']['recv'].get('count', 0) >= 10
                  and ev['plumbing']['recover']['ramp_ok'])
        ev['verdict'] = 'PASS' if ok else 'FAIL'
        if a.real:
            ev['real'] = {'status': 'INVALID',
                          'reason': '本版未实现真实 HDL 链起停（另卡/后续按需求补），不作 HDL 四工况结论'}
        if timer is not None:
            timer.shutdown()
    finally:
        stop_relay()
        try:
            rospy.signal_shutdown('done')
        except Exception:
            pass
        if roscore is not None:
            try:
                os.killpg(os.getpgid(roscore.pid), signal.SIGINT)
                roscore.wait(timeout=10)
            except Exception:
                try:
                    roscore.kill()
                except Exception:
                    pass
        roscore_log.close()
        ev['teardown'] = {'port_free': port_free(MASTER_PORT) if not a.attach else None}
        with open(a.out, 'w') as fh:
            json.dump(ev, fh, ensure_ascii=False, indent=2)
    print(ev.get('verdict'), a.out)
    return 0 if ev.get('verdict') == 'PASS' else (9 if ev.get('verdict') == 'INVALID' else 1)


if __name__ == '__main__':
    sys.exit(main())