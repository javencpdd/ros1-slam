#!/usr/bin/env python3
"""Map mcl_3dl_msgs/Status to the common localization quality string."""
import json
import rospy
from std_msgs.msg import String

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcl_status_policy import quality_from_status  # noqa: E402

try:
    from mcl_3dl_msgs.msg import Status
except ImportError:
    Status = None


def main():
    rospy.init_node('mcl_status_bridge')
    if Status is None:
        rospy.logerr('[mcl_3dl_adapter] mcl_3dl_msgs not importable')
        return
    status_topic = rospy.get_param('~status_topic', '/mcl_3dl/status')
    quality_topic = rospy.get_param('~quality_topic', '/mcl_3dl/quality')
    pub = rospy.Publisher(quality_topic, String, queue_size=10, latch=True)

    def on_status(message):
        pub.publish(String(data=quality_from_status(message)))

    rospy.Subscriber(status_topic, Status, on_status, queue_size=20)
    rospy.loginfo('[mcl_3dl_adapter] status bridge %s -> %s', status_topic, quality_topic)
    rospy.spin()


if __name__ == '__main__':
    main()
