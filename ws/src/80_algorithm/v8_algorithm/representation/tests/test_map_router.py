"""Multi-map router: map_id dispatch, independent versions and persistence."""
import copy
import json
import multiprocessing
import sys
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
import map_router  # noqa: E402
import map_service as svc  # noqa: E402
import test_map_delta as td  # noqa: E402
import test_map_service as tm  # noqa: E402

# 2026-11-18（M7）：改用 HERE 表达（HERE 已指 representation 目录，HERE.parent = nav_platform），
# 避免再写一条不跟 HERE 同步的内联 __file__ 层级。
FLAT = Path(__file__).resolve().parent / '../../../..' / '../../navigation/platform/nav_platform/contracts/fixtures/map_2d_flat.json'


def map_value(map_id):
    value = tm.two_floors()
    value['map_id'] = map_id
    return value


def hold_router(root, ready, release):
    router = map_router.MapRouter(root, [map_value('map_a')], exclusive=True)
    ready.set()
    release.wait(10)
    router.close()


class MapRouterTests(unittest.TestCase):
    def test_delta_routes_by_map_id_and_versions_stay_independent(self):
        with tempfile.TemporaryDirectory() as directory:
            router = map_router.MapRouter(directory, [map_value('map_a'), map_value('map_b')])
            version = router.apply_text(json.dumps(td.delta(
                1, [{'op': 'upsert_surface', 'surface': td.changed_surface()}],
                delta_id='a1', map_id='map_a')))
            self.assertEqual(version, 2)
            self.assertEqual(router.snapshot('map_a')['map_version'], 2)
            self.assertEqual(router.snapshot('map_b')['map_version'], 1)
            self.assertEqual(router.status()['map_a']['applied_deltas'], 1)
            self.assertEqual(router.status()['map_b']['applied_deltas'], 0)
            self.assertEqual(router.apply_text(json.dumps(td.delta(
                1, [{'op': 'upsert_surface', 'surface': td.changed_surface()}],
                delta_id='a1', map_id='map_a'))), 2)
            with self.assertRaises(svc.MapServiceError) as caught:
                router.apply_text(json.dumps(td.delta(
                    1, [{'op': 'upsert_surface', 'surface': td.changed_surface()}],
                    delta_id='x', map_id='missing')))
            self.assertEqual(caught.exception.code, 'E_MAPSERVICE_MAP_ID')

    def test_reload_restores_each_map_and_rejects_duplicate(self):
        with tempfile.TemporaryDirectory() as directory:
            first = map_router.MapRouter(directory, [map_value('map_a'), map_value('map_b')])
            first.apply_text(json.dumps(td.delta(
                1, [{'op': 'upsert_surface', 'surface': td.changed_surface()}],
                delta_id='a1', map_id='map_a')))
            second = map_router.MapRouter(directory, [map_value('map_a'), map_value('map_b')])
            self.assertEqual(second.snapshot('map_a')['map_version'], 2)
            self.assertEqual(second.snapshot('map_b')['map_version'], 1)
            self.assertEqual(second.status()['map_a']['applied_deltas'], 1)
            self.assertEqual(second.ids(), ['map_a', 'map_b'])
            with self.assertRaises(svc.MapServiceError) as caught:
                second.add(map_value('map_a'))
            self.assertEqual(caught.exception.code, 'E_MAPSERVICE_DUPLICATE')

    def test_single_writer_lock_blocks_second_process(self):
        with tempfile.TemporaryDirectory() as directory:
            context = multiprocessing.get_context('fork')
            ready, release = context.Event(), context.Event()
            child = context.Process(target=hold_router, args=(directory, ready, release))
            child.start()
            try:
                self.assertTrue(ready.wait(5))
                with self.assertRaises(svc.MapServiceError) as caught:
                    map_router.MapRouter(directory, [map_value('map_a')], exclusive=True)
                self.assertEqual(caught.exception.code, 'E_MAPSERVICE_LOCKED')
            finally:
                release.set()
                child.join(timeout=5)
                if child.is_alive():
                    child.terminate()
                    child.join(timeout=2)
            # The lock is released when the first provider closes.
            router = map_router.MapRouter(directory, [map_value('map_a')], exclusive=True)
            router.close()

    def test_occupancy_grid_is_read_only_selectable_and_reloadable(self):
        flat = json.loads(FLAT.read_text())
        with tempfile.TemporaryDirectory() as directory:
            router = map_router.MapRouter(directory, [map_value('map_a'), flat])
            self.assertEqual(router.select('occupancy_grid'), [flat['map_id']])
            self.assertEqual(router.select('support_map'), ['map_a'])
            self.assertEqual(router.snapshot(flat['map_id'])['kind'], 'occupancy_grid')
            self.assertEqual(router.snapshot(flat['map_id'])['evidence']['state'], 'not_applicable')
            with self.assertRaises(svc.MapServiceError) as caught:
                router.apply(td.delta(1, [{'op': 'upsert_surface',
                                            'surface': td.changed_surface()}],
                                      delta_id='flat1', map_id=flat['map_id']))
            self.assertEqual(caught.exception.code, 'E_MAPSERVICE_UPDATE_SCHEMA')
            self.assertEqual(router.apply_text(json.dumps(td.delta(
                1, [{'op': 'upsert_surface', 'surface': td.changed_surface()}],
                delta_id='a1', map_id='map_a'))), 2)
            reloaded = map_router.MapRouter(directory, [map_value('map_a'), flat])
            self.assertEqual(reloaded.select('occupancy_grid'), [flat['map_id']])
            self.assertEqual(reloaded.snapshot(flat['map_id'])['kind'], 'occupancy_grid')
            self.assertEqual(reloaded.snapshot('map_a')['map_version'], 2)

    def test_bad_json_and_foreign_map_id_are_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            router = map_router.MapRouter(directory, [map_value('map_a')])
            with self.assertRaises(svc.MapServiceError) as caught:
                router.apply_text('{not json')
            self.assertEqual(caught.exception.code, 'E_DELTA_JSON')
            wrong = td.delta(1, [{'op': 'upsert_surface', 'surface': td.changed_surface()}],
                             delta_id='x', map_id='map_b')
            with self.assertRaises(svc.MapServiceError) as caught:
                router.apply(wrong)
            self.assertEqual(caught.exception.code, 'E_MAPSERVICE_MAP_ID')
            self.assertEqual(router.snapshot('map_a')['map_version'], 1)


if __name__ == '__main__':
    unittest.main()
