#!/usr/bin/env python3
"""scan_cancel_trace.py — 取消停止链的只读旁路记录器（不改任何判据）。

由 `scan_cancel_probe.py` 在环境变量 `SCAN_CANCEL_TRACE` 给出路径时启用；
默认不启用，探针的判定路径与阈值不受影响。

每行一条 JSON：`{"wall": <相对秒>, "topic": ..., "t": <ros 时>, "stamp": <消息头时>,
"vx": ..., "x": ..., "y": ..., "data": ...}`，供逐帧对齐 /cmd_vel 与位姿。
"""
import json
import time


class TraceRecorder(object):
    def __init__(self, path):
        self.path = path
        self._fh = open(path, 'w', encoding='utf-8')
        self._t0 = time.time()
        self.rows = 0

    def record(self, topic, t_ros=None, stamp=None, vx=None, wz=None, x=None, y=None, data=None):
        if self._fh is None:
            return
        row = {'wall': round(time.time() - self._t0, 6), 'topic': topic}
        if t_ros is not None:
            row['t'] = round(float(t_ros), 6)
        if stamp is not None:
            row['stamp'] = round(float(stamp), 6)
        if vx is not None:
            row['vx'] = float(vx)
        if wz is not None:
            row['wz'] = float(wz)
        if x is not None:
            row['x'] = float(x)
        if y is not None:
            row['y'] = float(y)
        if data is not None:
            row['data'] = data
        self._fh.write(json.dumps(row, ensure_ascii=True) + '\n')
        self.rows += 1

    def close(self):
        if self._fh is not None:
            self._fh.flush()
            self._fh.close()
            self._fh = None


def from_env(environ):
    """环境变量未设置时返回 None；设置时返回记录器（路径写不进去照常抛错）。"""
    path = (environ or {}).get('SCAN_CANCEL_TRACE')
    if not path:
        return None
    return TraceRecorder(path)


def attach(recorder):
    """旁路订阅 mux 输入、限速、hold 与 /rosout 中的 FSM/M6/cancel 行。"""
    import rospy
    from std_msgs.msg import Bool, Float32
    from geometry_msgs.msg import Twist
    from rosgraph_msgs.msg import Log

    def cmd_in_cb(m):
        recorder.record('/scan_planner/cmd_vel', rospy.Time.now().to_sec(),
                        vx=float(m.linear.x), wz=float(m.angular.z))

    def cap_cb(m):
        recorder.record('/nav/safety/speed_cap', rospy.Time.now().to_sec(), data=float(m.data))

    def hold_cb(m):
        recorder.record('/robot/supervisor/hold', rospy.Time.now().to_sec(), data=bool(m.data))

    def rosout_cb(m):
        text = m.msg or ''
        if any(k in text for k in ('FSM', 'M6', 'cancel', '取消', '超时', 'hold=')):
            recorder.record('/rosout', rospy.Time.now().to_sec(),
                            stamp=m.header.stamp.to_sec(),
                            data='%s:%s' % (m.name, text))

    rospy.Subscriber('/scan_planner/cmd_vel', Twist, cmd_in_cb, queue_size=200)
    rospy.Subscriber('/nav/safety/speed_cap', Float32, cap_cb, queue_size=50)
    rospy.Subscriber('/robot/supervisor/hold', Bool, hold_cb, queue_size=50)
    rospy.Subscriber('/rosout', Log, rosout_cb, queue_size=500)