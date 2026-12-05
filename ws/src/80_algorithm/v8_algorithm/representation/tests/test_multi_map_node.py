"""Multi-map node core: map_id routing and restart persistence without ROS."""
import json
import sys
import threading
import tempfile
import unittest
from pathlib import Path

# 2026-11-18（M7）：测试已移入 tests/ 子目录，HERE 指回包目录以保持
# 原有全部派生表达式（str(HERE)/HERE.parent/HERE/"x.py"）语义不变。
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
# R3-03C：map_service 与其测试迁至 navigation/maps；源码树回退（安装态由 dist-packages 提供）
sys.path.insert(0, str(Path(__file__).resolve().parents[6] / 'navigation/algorithms/common/geometry'))
sys.path.insert(0, str(Path(__file__).resolve().parents[6] / 'navigation/maps/navigation_maps_service'))
sys.path.insert(0, str(Path(__file__).resolve().parents[6] / 'navigation/maps/navigation_maps_service/tests'))
sys.path.insert(0, str((Path(__file__).resolve().parent / '../../../..' / '../../navigation/platform/nav_platform/src').resolve()))
import multi_map_node as node  # noqa: E402
import test_map_delta as td  # noqa: E402
import test_map_service as tm  # noqa: E402


def value(map_id):
    item = tm.two_floors()
    item['map_id'] = map_id
    return item


class MultiMapNodeCoreTests(unittest.TestCase):
    def test_two_maps_route_and_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            first = node.MultiMapCore(directory, [value('map_a'), value('map_b')])
            result = first.apply_text(json.dumps(td.delta(
                1, [{'op': 'upsert_surface', 'surface': td.changed_surface()}],
                delta_id='a1', map_id='map_a')))
            self.assertTrue(result['ok'])
            self.assertEqual(first.snapshot('map_a')['map_version'], 2)
            self.assertEqual(first.snapshot('map_b')['map_version'], 1)
            second = node.MultiMapCore(directory, [value('map_a'), value('map_b')])
            self.assertEqual(second.snapshot('map_a')['map_version'], 2)
            self.assertEqual(second.snapshot('map_b')['map_version'], 1)
            self.assertEqual(second.status()['maps']['map_a']['applied_deltas'], 1)

    def test_snapshot_and_delta_are_serialized(self):
        with tempfile.TemporaryDirectory() as directory:
            core = node.MultiMapCore(directory, [value('map_a')])
            seen = []

            def reader():
                for _ in range(300):
                    seen.append(core.snapshot('map_a')['map_version'])
                    core.status()

            thread = threading.Thread(target=reader)
            thread.start()
            result = core.apply_text(json.dumps(td.delta(
                1, [{'op': 'upsert_surface', 'surface': td.changed_surface()}],
                delta_id='a1', map_id='map_a')))
            thread.join(timeout=5)
            self.assertFalse(thread.is_alive())
            self.assertTrue(result['ok'])
            self.assertEqual(core.snapshot('map_a')['map_version'], 2)
            self.assertTrue(all(version in (1, 2) for version in seen))

    def test_bad_delta_does_not_change_maps(self):
        with tempfile.TemporaryDirectory() as directory:
            core = node.MultiMapCore(directory, [value('map_a')])
            for text in ('{not json',
                         json.dumps(td.delta(
                             1, [{'op': 'upsert_surface', 'surface': td.changed_surface()}],
                             delta_id='x', map_id='missing'))):
                result = core.apply_text(text)
                self.assertFalse(result['ok'])
                self.assertEqual(core.snapshot('map_a')['map_version'], 1)
            self.assertTrue(core.status()['errors'])


if __name__ == '__main__':
    unittest.main()
