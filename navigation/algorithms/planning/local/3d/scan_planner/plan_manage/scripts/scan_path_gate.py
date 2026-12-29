#!/usr/bin/env python3
"""P4 nav adapter. Match atomic path and waypoint before feeding the SCAN bridge."""
import json
import math
import threading
import time


def map_key(raw):
    value = raw.get('map', raw)
    if not value['map_id'] or value['map_version'] is None:
        raise ValueError('missing map identity')
    return value['map_id'], value['map_version']


def identity(data):
    ids = tuple(data.get(k) for k in ('mission_id','path_revision','execution_generation'))
    if any(type(n) is not int or n<0 for n in ids) or ids[0] < 1:
        raise ValueError('invalid P4 path identity')
    return ids


class Match:
    def __init__(self, require_bt=True, require_map=False):
        self.require_map = require_map
        self.mapping = None
        self.require_bt = require_bt
        self.path = self.task = self.sent = None
        self.revoked = 0
        self.sent_at = None
        self.active = None
        self.last_bt = self.last_loc = None

    def revoke(self):
        self.revoked = max([self.revoked,self.active or 0] +
                           [identity(d)[0] for d in (self.path,self.task) if d])
        self.active = self.sent = self.task = self.path = None

    def receive(self, name, data, now):
        if name == 'map':
            key = map_key(data)
            if self.mapping is not None and key != self.mapping:
                self.revoke()
            self.mapping = key
        elif name == 'cancel':
            self.revoke()
        elif name == 'loc':
            self.last_loc = now if data else None
            if not data:
                self.revoke()
        elif name == 'bt':
            self.last_bt = now
            seq = data.get('current_seq')
            if seq is not None and (type(seq) is not int or seq < 0):
                raise ValueError('invalid BT sequence')
            if not seq:
                self.active = None
            elif data.get('outcome') or data.get('cancel_requested'):
                self.revoked = max(self.revoked,seq)
                self.revoke()
            elif data.get('leg_active') is True and seq > self.revoked:
                self.active = seq
            else:
                self.active = None
        elif name in ('path','task'):
            key = identity(data)
            if key[0] <= self.revoked:
                return
            if data.get('invalidated'):
                self.revoked = max(self.revoked,key[0])
                self.revoke()
                return
            previous = getattr(self,name)
            if previous and key < identity(previous):
                return
            if name == 'task':
                index = data.get('waypoint_index')
                if (type(index) is not int or index < 0 or data.get('reference_type') != 'path'
                        or data.get('frame','map') != 'map'):
                    raise ValueError('invalid waypoint')
                if previous and key == identity(previous) and index <= previous['waypoint_index']:
                    return
            setattr(self,name,data)

    def allows_command(self, match, reference_stamp, stamp):
        return bool(match and match[0] == self.sent and self.sent_at is not None
                    and reference_stamp == self.sent_at and stamp > self.sent_at)

    def current(self, now):
        if self.require_map and self.mapping is None:
            return None
        if self.last_loc is None or now-self.last_loc > 1. or not self.path or not self.task:
            return None
        key = identity(self.path)
        if self.require_bt and (self.last_bt is None or now-self.last_bt > 1.5 or self.active != key[0]):
            return None
        if key != identity(self.task) or key[0] <= self.revoked:
            return None
        index = self.task['waypoint_index']
        pts = self.path['poses']
        if (not isinstance(pts, list) or len(pts) < 2 or index >= len(pts)
                or self.path.get('frame', 'map') != 'map'
                or not all(isinstance(p, (list, tuple)) and len(p) == 3 and
                           all(type(v) in (float, int) and math.isfinite(v) for v in p) for p in pts)):
            return None
        xyz = tuple(self.task[k] for k in 'xyz')
        if any(not math.isfinite(v) or not math.isfinite(p) or abs(v-p)>1e-5 for v,p in zip(xyz,pts[index])):
            return None
        return key+(index,), xyz


def main():
    import rospy
    from std_msgs.msg import Bool, String
    from scan_planner.msg import BoundCommand
    from geometry_msgs.msg import PoseStamped, TwistStamped
    rospy.init_node('p4_scan_goal')
    if (rospy.get_param('~execution_domain', '') != 'simulation'
            or not rospy.get_param('/use_sim_time', False)):
        raise RuntimeError('P4 path gate requires a simulated clock and simulation domain')
    state = Match(require_map=True)
    lock = threading.RLock()
    goals = rospy.Publisher('/p4/scan_goal',PoseStamped,queue_size=4)
    commands = rospy.Publisher('/nav/local/cmd_vel_3d',TwistStamped,queue_size=4)

    def update(msg, name):
        with lock:
            now = time.monotonic()
            try:
                if name != 'cmd':
                    state.receive(name, msg.data if name in ('loc','cancel') else json.loads(msg.data), now)
                match = state.current(now)
            except (ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
                state.revoke()
                if name == 'map':
                    state.mapping = None
                rospy.logerr('P4 SCAN message rejected: %s',exc)
                match = None
            if match and match[0] != state.sent and goals.get_num_connections():
                key, xyz = match
                g = PoseStamped()
                g.header.stamp = rospy.Time.now()
                if state.sent_at is not None and g.header.stamp <= state.sent_at:
                    commands.publish(TwistStamped())
                    return
                g.header.frame_id = 'map'
                g.pose.position.x,g.pose.position.y,g.pose.position.z = xyz
                g.pose.orientation.w = 1.
                hold = TwistStamped()
                hold.header = g.header
                commands.publish(hold)
                goals.publish(g)
                state.sent = key
                state.sent_at = g.header.stamp
                rospy.loginfo('P4 SCAN target %s at %s',key,xyz)
                return
            if name == 'cmd':
                out = TwistStamped()
                out.header.stamp = rospy.Time.now()
                out.header.frame_id = 'map'
                if (state.allows_command(match, msg.reference_stamp, msg.stamp)
                        and 0 <= (out.header.stamp - msg.stamp).to_sec() <= .25
                        and all(math.isfinite(v) for axis in (msg.twist.linear, msg.twist.angular)
                                for v in (axis.x, axis.y, axis.z))):
                    out.header.stamp = msg.stamp
                    out.twist = msg.twist
                commands.publish(out)

    for topic, typ, name in [
        (rospy.get_param('~map_topic', '/nav_support_map'), String, 'map'),
        ('/nav/3d/global/path_task',String,'path'), (rospy.get_param('~goal_task_topic'),String,'task'),
        (rospy.get_param('~localization_topic'),Bool,'loc'), ('/nav/bt/status',String,'bt'),
        (rospy.get_param('~cancel_topic'),String,'cancel'), ('/p4/bound_command',BoundCommand,'cmd')]:
        rospy.Subscriber(topic,typ,update,callback_args=name,queue_size=10)
    rospy.spin()


if __name__=='__main__':
    main()
