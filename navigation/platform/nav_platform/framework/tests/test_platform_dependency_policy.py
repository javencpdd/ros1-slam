"""平台不得对具体算法实现包建立依赖（v9.1 架构门）。

算法组件由 Manifest 显式选择；平台一旦在 package.xml 里写死 v8_algorithm/v8_grid，
就等于把某个实现变成平台的硬依赖，换组件时会静默带回旧实现。
"""
import re
import unittest
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_XML = PKG_ROOT / 'package.xml'
FORBIDDEN = ('v8_algorithm', 'v8_grid', 'v8_simulation')


class DependencyPolicyTests(unittest.TestCase):
    def test_package_xml_has_no_algorithm_implementation_depend(self):
        text = PACKAGE_XML.read_text(encoding='utf-8')
        declared = set(re.findall(r'<exec_depend>\s*([^<\s]+)\s*</exec_depend>', text))
        offenders = sorted(declared & set(FORBIDDEN))
        self.assertEqual(offenders, [], '平台不应直接依赖具体算法实现: %s' % offenders)

    def test_algorithm_entries_are_declared_by_manifests_only(self):
        """入口属于算法包：平台 scripts/ 下不应再出现算法私有入口。"""
        scripts = PKG_ROOT / 'scripts'
        stale = [name for name in ('run_global_planner.py', 'run_local_planner.py',
                                   'run_path_goal.py', 'run_global_far.py')
                 if (scripts / name).exists()]
        self.assertEqual(stale, [], '平台仍持有算法入口: %s' % stale)


if __name__ == '__main__':
    unittest.main()
