"""参考类型契约（R3-02 L2 裁决）：WaypointStream / LocalTrajectory 的正式化与负控。

样本取自真实生产者的字段形状（`planner/far_node._reference_sample`、`route_contract`），
不用为了"看起来像"而改结构。Route 的 schema 未在本轮落册，差异与选项见
note/进度/00_专题/00_v9.1_R3-02_证据_2026-12-03/参考契约差异_2026-12-03.md。
"""
import json
import os
import unittest

import navigation_interfaces as ni


def stream_sample():
    return {
        'type_id': 'v9.waypoint_stream/1',
        'schema_version': 1,
        'identity': {'mission_id': 7, 'path_revision': 1, 'execution_generation': 2,
                     'waypoint_index': 0},
        'stream_id': 'req-7',
        'frame': 'map',
        'source': 'far',
        'seq': 3,
        'base_revision': 1,
        'revision': 2,
        'validity': {'valid_from': 100.0, 'valid_until': 160.0},
        'waypoints': [[1.0, 2.0, 0.0, 's0'], {'xyz': [1.5, 2.0, 0.0], 'surface_id': 's0'}],
        'end_state': 'running',
        'reason': 'ok',
    }


def trajectory_sample():
    return {
        'type_id': 'v9.trajectory/1',
        'schema_version': 1,
        'identity': {'mission_id': 7, 'path_revision': 1, 'execution_generation': 2},
        'trajectory_id': 'traj-7-1',
        'route_id': 'route-7',
        'route_revision': 1,
        'frame': 'map',
        'command_frame': 'base_link',
        'source': 'local_native',
        'samples': [
            {'t': 0.0, 'xyz': [0.0, 0.0, 0.0], 'yaw': 0.0, 'surface_id': 's0'},
            {'t': 0.2, 'xyz': [0.1, 0.0, 0.0], 'yaw': 0.0, 'surface_id': 's0'},
        ],
        'validity': {'valid_from': 100.0, 'valid_until': 106.0},
    }


def route_sample():
    """按已签发矩阵构造的 GlobalRoute（不是当前 topic_node 的精简载荷）。"""
    return {
        'type_id': 'v9.route/1',
        'schema_version': 1,
        'identity': {'mission_id': 7, 'path_revision': 1, 'execution_generation': 2},
        'route_id': 'route-7',
        'revision': 1,
        'backend': 'support',
        'frame': 'map',
        'map': {'map_id': 'v8_m1_hdl', 'map_version': 3},
        'capability': {'robot_id': 'lite3', 'capability_version': 'v1'},
        'path': [{'xyz': [0.0, 0.0, 0.0], 'surface_id': 's0'},
                 {'xyz': [1.0, 0.0, 0.0], 'surface_id': 's0'},
                 {'xyz': [2.0, 0.0, 1.0], 'surface_id': 's1'}],
        'transitions': [{'from_index': 1, 'to_index': 2, 'kind': 'step',
                         'from_surface': 's0', 'to_surface': 's1'}],
        'cost_decomposition': {'distance_m': 2.236, 'time_s': None,
                               'risk_expected_m': None, 'risk_known': False},
    }


def legacy_route_wire():
    """当前 topic_node 实际发布的精简形状（waypoints 扁数组、无 transitions/代价）。"""
    return {
        'type_id': 'v9.route/1',
        'schema_version': 1,
        'identity': {'mission_id': 7, 'path_revision': 1, 'execution_generation': 2,
                     'waypoint_index': 0},
        'route_id': 'route-7',
        'frame': 'map',
        'source': 'support',
        'map_id': 'v8_m1_hdl',
        'map_version': 3,
        'valid_until': 160.0,
        'waypoints': [[0.0, 0.0, 0.0, 's0'], [1.0, 0.0, 0.0, 's0']],
    }


class ReferenceContractTest(unittest.TestCase):
    def _reject(self, kind, value, code):
        with self.assertRaises(ni.ContractError) as ctx:
            ni.validate(kind, value)
        self.assertEqual(ctx.exception.code, code, ctx.exception.detail)

    # -- 正控：真实生产者形状 --

    def test_waypoint_stream_accepts_producer_shape(self):
        self.assertTrue(ni.validate('waypoint_stream', stream_sample()))

    def test_trajectory_accepts_designed_shape(self):
        self.assertTrue(ni.validate('trajectory', trajectory_sample()))

    # -- 负控：身份、时效、序号、形状 --

    def test_stream_window_inverted(self):
        bad = stream_sample()
        bad['validity'] = {'valid_from': 160.0, 'valid_until': 100.0}
        self._reject('waypoint_stream', bad, 'E_REFERENCE_WINDOW')

    def test_stream_seq_below_one(self):
        bad = stream_sample()
        bad['seq'] = 0
        self._reject('waypoint_stream', bad, 'E_SCHEMA_MINIMUM')

    def test_stream_revision_before_base(self):
        bad = stream_sample()
        bad['revision'] = 0
        bad['base_revision'] = 5
        self._reject('waypoint_stream', bad, 'E_REFERENCE_REVISION')

    def test_stream_point_too_short(self):
        bad = stream_sample()
        bad['waypoints'] = [[1.0, 2.0]]
        self._reject('waypoint_stream', bad, 'E_REFERENCE_POINT')

    def test_stream_point_non_numeric(self):
        bad = stream_sample()
        bad['waypoints'] = [['1.0', 2.0, 0.0]]
        self._reject('waypoint_stream', bad, 'E_REFERENCE_POINT')

    def test_stream_unknown_field(self):
        bad = stream_sample()
        bad['extra'] = 1
        self._reject('waypoint_stream', bad, 'E_SCHEMA_UNKNOWN_FIELD')

    def test_stream_missing_identity(self):
        bad = stream_sample()
        del bad['identity']
        self._reject('waypoint_stream', bad, 'E_SCHEMA_REQUIRED')

    def test_stream_wrong_type_id(self):
        bad = stream_sample()
        bad['type_id'] = 'v9.route/1'
        self._reject('waypoint_stream', bad, 'E_VERSION')

    def test_stream_bad_end_state(self):
        bad = stream_sample()
        bad['end_state'] = 'finished'
        self._reject('waypoint_stream', bad, 'E_SCHEMA_ENUM')

    # -- 负控：轨迹专属 --

    def test_trajectory_without_binding(self):
        bad = trajectory_sample()
        del bad['route_id']
        self._reject('trajectory', bad, 'E_REFERENCE_BINDING')

    def test_trajectory_time_backwards(self):
        bad = trajectory_sample()
        bad['samples'][0]['t'] = 0.5      # 保持非负，专门考察时间单调这条语义
        bad['samples'][1]['t'] = 0.1
        self._reject('trajectory', bad, 'E_REFERENCE_TIME')

    def test_trajectory_needs_two_samples(self):
        bad = trajectory_sample()
        bad['samples'] = bad['samples'][:1]
        self._reject('trajectory', bad, 'E_SCHEMA_MINITEMS')

    def test_trajectory_window_inverted(self):
        bad = trajectory_sample()
        bad['validity'] = {'valid_from': 200.0, 'valid_until': 100.0}
        self._reject('trajectory', bad, 'E_REFERENCE_WINDOW')

    def test_trajectory_sample_without_time(self):
        bad = trajectory_sample()
        del bad['samples'][0]['t']
        self._reject('trajectory', bad, 'E_SCHEMA_REQUIRED')

    # -- Route：按已签发矩阵落册 --

    def test_route_accepts_designed_shape(self):
        self.assertTrue(ni.validate('route', route_sample()))

    def test_route_support_point_without_surface(self):
        bad = route_sample()
        del bad['path'][0]['surface_id']
        self._reject('route', bad, 'E_ROUTE_SURFACE')

    def test_route_transition_out_of_order(self):
        bad = route_sample()
        bad['transitions'] = [{'from_index': 2, 'to_index': 1, 'kind': 'step'}]
        self._reject('route', bad, 'E_ROUTE_TRANSITION')

    def test_route_flat_cannot_change_surface(self):
        bad = route_sample()
        bad['transitions'] = [{'from_index': 1, 'to_index': 2, 'kind': 'flat',
                               'from_surface': 's0', 'to_surface': 's1'}]
        self._reject('route', bad, 'E_ROUTE_TRANSITION')

    def test_route_unknown_risk_must_be_null(self):
        bad = route_sample()
        bad['cost_decomposition']['risk_expected_m'] = 0.3
        self._reject('route', bad, 'E_ROUTE_COST')

    def test_route_legacy_wire_shape_is_rejected(self):
        """钉住现状：当前 topic_node 的精简载荷不满足已签发矩阵。

        这条不是"测试坏了"，是缺口本身可观测的地方。生产端补齐 path/transitions/
        cost_decomposition 与身份信封后，本用例应改为正控（届时删掉它并加正控）。
        """
        self._reject('route', legacy_route_wire(), 'E_SCHEMA_REQUIRED')

    # -- 单一权威：类型标识只在一个地方定义 --

    def test_reference_types_all_registered(self):
        """三个参考标识都必须在公共注册表里，且都有可加载 schema。"""
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(here, 'navigation_interfaces', 'type_registry.json'),
                  encoding='utf-8') as stream:
            registry = json.load(stream)
        registered = {item['type_id'] for item in registry['types']}
        for type_id, spec in ni.REFERENCE_TYPES.items():
            self.assertIn(type_id, registered, type_id)
            self.assertIn(spec['kind'], ni.SCHEMAS, type_id)
            self.assertTrue(ni.load(spec['kind'])['title'], type_id)
        # 通道视图由同一张表派生，不得另行定义
        self.assertEqual(set(ni.REFERENCE_CHANNELS), set(ni.REFERENCE_TYPES))


if __name__ == '__main__':
    unittest.main(verbosity=2)
