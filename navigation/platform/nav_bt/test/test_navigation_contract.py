#!/usr/bin/env python3
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[4]
BT = ROOT / 'navigation/platform/nav_bt'


class NavigationContractTest(unittest.TestCase):
    def test_planner_tree_requests_path_before_follow(self):
        tree = ET.parse(BT / 'trees/navigate_with_planner.xml')
        tags = [item.tag for item in list(tree.find('.//Sequence[@name="mission"]'))]
        self.assertLess(tags.index('RequestPath'), tags.index('FollowPath'))

    def test_retired_2d_action_tree_is_absent(self):
        self.assertFalse((BT / 'trees/navigate_with_action.xml').exists())
        self.assertFalse((BT / 'launch/bt_navigation.launch').exists())


if __name__ == '__main__':
    unittest.main()
