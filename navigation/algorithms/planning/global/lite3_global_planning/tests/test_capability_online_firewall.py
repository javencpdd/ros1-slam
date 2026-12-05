#!/usr/bin/env python3
"""CAP-03/04/05 在线接入防火墙（静态）：离线能力/路线模块不得被在线规划/节点导入。"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from repo_paths import find  # noqa: E402

FORBIDDEN = ('offline_capability_cost', 'route_contract',
             'query_capabilities', 'authorize_capabilities')

ONLINE = [
    find('navigation/algorithms/planning/local/lite3_local_planning/local_native.py'),
    find('navigation/algorithms/planning/global/lite3_global_planning/support_planner.py'),
]
NODES = find('navigation/platform/nav_platform/framework/nodes')
OFFLINE = find('navigation/algorithms/planning/global/lite3_global_planning/offline_capability_cost.py')


class OnlineCapabilityFirewallTest(unittest.TestCase):
    def test_online_modules_do_not_import_offline_capability(self):
        files = list(ONLINE) + sorted(NODES.glob('*.py'))
        self.assertTrue(files)
        for path in files:
            text = path.read_text(encoding='utf-8', errors='replace')
            found = [token for token in FORBIDDEN if token in text]
            self.assertEqual(found, [], '%s 出现在线能力接入标记 %s' % (path, found))

    def test_offline_module_really_carries_the_query_token(self):
        text = OFFLINE.read_text()
        self.assertIn('query_capabilities', text)


if __name__ == '__main__':
    unittest.main()
