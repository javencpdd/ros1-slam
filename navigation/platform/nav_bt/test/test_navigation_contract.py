#!/usr/bin/env python3
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[4]
BT = ROOT / 'navigation/platform/nav_bt'


class NavigationContractTest(unittest.TestCase):
    def test_action_tree_terminates_before_dwell_and_recovery(self):
        tree = ET.parse(BT / 'trees/navigate_with_action.xml')
        for name, after in (('mission', 'Dwell'), ('recover_after_termination', 'Recovery')):
            children = list(tree.find('.//Sequence[@name="' + name + '"]'))
            tags = [item.tag for item in children]
            self.assertLess(tags.index('StopExecutor'), tags.index(after))
        self.assertIsNone(tree.find('.//RequestPath'))


if __name__ == '__main__':
    unittest.main()
