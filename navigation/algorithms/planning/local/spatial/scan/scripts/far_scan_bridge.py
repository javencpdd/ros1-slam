#!/usr/bin/env python3
"""Bridge FAR global paths to SCAN (scan_planner) reference-path mode.

FAR owns the rolling global waypoint (`/nav/3d/global/path`: [pose, waypoint]).
SCAN in navi_mode=3 consumes `/initial_path` and locally re-plans/tracks the
reference path; this node translates one into the other without changing FAR or
upstream SCAN-Planner.  `/scan_planner/goal` is also updated at each new FAR
waypoint so scan_arrival_monitor observes the current waypoint.
"""
import math
import time


def extract_points(message, path_z=None):
    """Return [(x, y, z), ...] from a nav_msgs/Path-like object."""
    points = []
    for pose in getattr(message, 'poses', []) or []:
        p = pose.pose.position
        z = float(p.z) if path_z is None else float(path_z)
        points.append((float(p.x), float(p.y), z))
    return points


def distance_xy(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def should_publish(last_end, last_start, last_time, end, start, now,
                   min_endpoint_m=0.10, min_start_m=0.25, refresh_period_s=1.0):
    """Publish on a new FAR waypoint (endpoint moved) or periodic start refresh."""
    if last_end is None or last_start is None or last_time is None:
        return True
    if distance_xy(last_end, end) >= min_endpoint_m:
        return True
    if distance_xy(last_start, start) >= min_start_m:
        return now - last_time >= refresh_period_s
    return False


def endpoint_changed(last_end, end, min_endpoint_m=0.10):
    return last_end is None or distance_xy(last_end, end) >= min_endpoint_m


def resolve_frame(configured, incoming, default='map'):
    """Resolve output frame: explicit param wins, else inherit FAR header, else map."""
    for value in (configured, incoming):
        if value is not None and str(value).strip():
            return str(value).strip()
    return default


def copy_header(Header, source, frame_id):
    """Build a fresh header so the incoming FAR message is never mutated."""
    header = Header()
    if source is not None:
        header.seq = int(getattr(source, 'seq', 0) or 0)
        stamp = getattr(source, 'stamp', None)
        if stamp is not None:
            header.stamp = stamp
    header.frame_id = frame_id
    return header


def make_reference_path(Path, PoseStamped, header, points):
    path = Path()
    path.header = header
    for x, y, z in points:
        pose = PoseStamped()
        pose.header = header
        pose.pose.position.x, pose.pose.position.y, pose.pose.position.z = x, y, z
        pose.pose.orientation.w = 1.0
        path.poses.append(pose)
    return path


def make_goal(PoseStamped, header, point):
    goal = PoseStamped()
    goal.header = header
    goal.pose.position.x, goal.pose.position.y, goal.pose.position.z = point
    goal.pose.orientation.w = 1.0
    return goal


def _parse_z(value):
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        if value.lower() in ('', 'none', 'nan'):
            return None
    return float(value)


def main():
    import rospy
    from geometry_msgs.msg import PoseStamped
    from nav_msgs.msg import Path
    from std_msgs.msg import Header

    rospy.init_node('far_scan_bridge')
    far_path_topic = rospy.get_param('~far_path_topic', '/nav/3d/global/path')
    initial_path_topic = rospy.get_param('~initial_path_topic', '/initial_path')
    scan_goal_topic = rospy.get_param('~scan_goal_topic', '/scan_planner/goal')
    frame = str(rospy.get_param('~frame', '') or '').strip()
    path_z = _parse_z(rospy.get_param('~path_z', 'none'))
    publish_goal = bool(rospy.get_param('~publish_goal', True))
    min_endpoint_m = float(rospy.get_param('~min_endpoint_m', 0.10))
    min_start_m = float(rospy.get_param('~min_start_m', 0.25))
    refresh_period_s = float(rospy.get_param('~refresh_period_s', 1.0))

    path_pub = rospy.Publisher(initial_path_topic, Path, queue_size=1, latch=False)
    goal_pub = (rospy.Publisher(scan_goal_topic, PoseStamped, queue_size=1, latch=False)
                if publish_goal else None)
    state = {'end': None, 'start': None, 'sent_at': None, 'goal_end': None,
             'updates': 0, 'goals': 0, 'resolved_frame': None}

    def on_far_path(message):
        points = extract_points(message, path_z)
        if len(points) < 2:
            return
        start, end = points[0], points[-1]
        now = time.monotonic()
        if not should_publish(state['end'], state['start'], state['sent_at'], end, start,
                              now, min_endpoint_m, min_start_m, refresh_period_s):
            return
        source_header = getattr(message, 'header', None)
        resolved_frame = resolve_frame(frame, getattr(source_header, 'frame_id', ''))
        if state['resolved_frame'] != resolved_frame:
            state['resolved_frame'] = resolved_frame
            rospy.loginfo('FAR->SCAN frame resolved: %s (configured=%r incoming=%r)',
                          resolved_frame, frame,
                          getattr(source_header, 'frame_id', ''))
        header = copy_header(Header, source_header, resolved_frame)
        path_pub.publish(make_reference_path(Path, PoseStamped, header, points))
        state['updates'] += 1
        if goal_pub is not None and endpoint_changed(state['goal_end'], end, min_endpoint_m):
            goal_pub.publish(make_goal(PoseStamped, header, end))
            state['goal_end'] = end
            state['goals'] += 1
            rospy.loginfo('FAR->SCAN waypoint (%.3f, %.3f, %.3f) [%.2f m from start]',
                          end[0], end[1], end[2], distance_xy(start, end))
        state['end'], state['start'], state['sent_at'] = end, start, now

    rospy.Subscriber(far_path_topic, Path, on_far_path, queue_size=5)
    rospy.loginfo('far_scan_bridge up: %s -> %s (goal=%s, frame=%s, path_z=%r)',
                  far_path_topic, initial_path_topic, scan_goal_topic,
                  frame or 'auto(inherit)', path_z)
    rospy.spin()


if __name__ == '__main__':
    main()
