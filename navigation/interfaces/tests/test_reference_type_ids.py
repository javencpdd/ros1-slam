"""参考类型标识的跨包一致性门禁（R3-02 L2）。

为什么不在运行时代码里 import 公共包取常量：未换版的安装空间里公共包还是旧版，
节点 import 新符号会在启动阶段直接失败——用"契约收敛"打停了正在跑的链。
因此运行时代码保留常量，由本测试**扫描源码**核对真值，任何一侧漂移即红。

被扫描的三处是唯一允许出现参考类型字面量的地方：
  - lite3_local_planning/ros_node.py  消费者分型表（type_id → 通道）
  - planner/route_contract.py     生产者标识常量
  - composer/composer.py          装配参考类型清单
"""
import ast
import json
import os
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # navigation/interfaces
ROOT = os.path.dirname(os.path.dirname(HERE))                        # repo 根

TARGETS = {
    'navigation/algorithms/planning/local/lite3_local_planning/ros_node.py': ('REFERENCE_SCHEMAS',),
    'navigation/algorithms/planning/global/lite3_global_planning/route_contract.py': (
        'ROUTE_TYPE_ID', 'WAYPOINT_STREAM_TYPE_ID', 'TRAJECTORY_TYPE_ID'),
    'navigation/platform/nav_platform/src/nav_platform/assembly/composer.py': ('REFERENCE_SCHEMAS',),
}


def registry_ids():
    with open(os.path.join(HERE, 'navigation_interfaces', 'type_registry.json'),
              encoding='utf-8') as stream:
        registry = json.load(stream)
    return {item['type_id'] for item in registry['types']}


def reference_ids_in(path, names):
    """从源码里取指定名字赋值中的字符串常量集合（不执行代码）。"""
    with open(os.path.join(ROOT, path), encoding='utf-8') as stream:
        tree = ast.parse(stream.read())
    found = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        hit = any(isinstance(t, ast.Name) and t.id in names for t in targets)
        if not hit or node.value is None:
            continue
        for child in ast.walk(node.value):
            if isinstance(child, ast.Constant) and isinstance(child.value, str):
                if child.value.startswith('v9.') and '/' in child.value:
                    found.add(child.value)
    return found


class ReferenceTypeIdsTest(unittest.TestCase):
    def test_every_site_matches_registry(self):
        registered = registry_ids()
        expected = {item for item in registered if item in (
            'v9.route/1', 'v9.waypoint_stream/1', 'v9.trajectory/1')}
        self.assertEqual(len(expected), 3, '三个参考类型都必须先登记')
        for path, names in TARGETS.items():
            with self.subTest(path=path):
                self.assertEqual(reference_ids_in(path, names), expected,
                                 '%s 的参考类型标识与公共注册表不一致' % path)

    def test_retired_route_alias_is_gone(self):
        """v9.global_route/1 是同一语义的旧名，不得再出现在生产/装配代码的字符串常量里。

        只扫字符串常量（ast），注释里说明历史不算违规——注释不是 wire。
        """
        for path in TARGETS:
            with self.subTest(path=path):
                with open(os.path.join(ROOT, path), encoding='utf-8') as stream:
                    tree = ast.parse(stream.read())
                literals = {node.value for node in ast.walk(tree)
                            if isinstance(node, ast.Constant) and isinstance(node.value, str)}
                self.assertNotIn('v9.global_route/1', literals, path)


if __name__ == '__main__':
    unittest.main(verbosity=2)
