"""参考类型契约（R3-02 L2 裁决）：Route / WaypointStream / LocalTrajectory 的正式化与负控。

样本按 docs/contracts/planning_contracts.md 与 task_lifecycle.md 的矩阵构造，
身份信封与 route_contract.reference_identity 同判据（L1 复核阻断项 2 的回归就靠这里）。
当前 topic_node 的精简 wire 不满足该矩阵，缺口由 test_route_legacy_wire_shape_is_rejected 钉住。
"""
import json
import os
import sys
import unittest

import navigation_interfaces as ni

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(REPO, 'navigation/algorithms/planning/global/lite3_global_planning'))


def identity(reference_type):
    """共同身份信封（task_lifecycle.md §2）：13 个字段，一个都不少。"""
    return {
        'request_id': 'req-7',
        'mission_id': 'm-7',
        'task_id': 't-7',
        'session_id': 'sess-1',
        'sender': 'bt_console',
        'robot_id': 'lite3',
        'capability_version': 'v1',
        'map_id': 'v8_m1_hdl',
        'map_version': 3,
        'goal_seq': 4,
        'execution_generation': 2,
        'created_at': 100.0,
        'reference_type': reference_type,
    }


def stream_sample():
    return {
        'type_id': 'v9.waypoint_stream/1',
        'schema_version': 1,
        'identity': identity('waypoint_stream'),
        'stream_id': 'req-7',
        'frame': 'map',
        'source': 'far',
        'seq': 3,
        'base_revision': 1,
        'revision': 2,
        'validity': {'valid_from': 100.0, 'valid_until': 160.0},
        'waypoints': [{'xyz': [1.0, 2.0, 0.0]}, {'xyz': [1.5, 2.0, 0.0], 'surface_id': 's0'}],
        'end_state': 'running',
        'reason': None,
    }


def trajectory_sample():
    return {
        'type_id': 'v9.trajectory/1',
        'schema_version': 1,
        'identity': identity('trajectory'),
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
        'identity': identity('path'),
        'route_id': 'req-7',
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
    """当前 topic_node 实际发布的精简形状（waypoints 扁数组、无 transitions/代价/全信封）。"""
    return {
        'type_id': 'v9.route/1',
        'schema_version': 1,
        'identity': {'mission_id': 7, 'path_revision': 1,
                     'execution_generation': 2, 'waypoint_index': 0},
        'route_id': 7,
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

    # -- 正控 --

    def test_route_accepts_designed_shape(self):
        self.assertTrue(ni.validate('route', route_sample()))

    def test_waypoint_stream_accepts_producer_shape(self):
        self.assertTrue(ni.validate('waypoint_stream', stream_sample()))

    def test_trajectory_accepts_designed_shape(self):
        self.assertTrue(ni.validate('trajectory', trajectory_sample()))

    def test_matches_planner_route_contract(self):
        """与算法侧同判据：走真实生产者入口 support_reference，产物必须双侧通过。

        L1 复核发现过这条不一致（实现产物被公共 schema 拒），也曾指出首版正控是自己
        手工补字段而不是调生产者——这里直接调 support_reference。
        """
        import route_contract
        mapping = {
            'map_id': 'v8_m1_hdl', 'map_version': 3, 'frame': 'map',
            'surfaces': [
                {'surface_id': 's0', 'edges': [{'to': 's1', 'kind': 'step',
                                                'bidirectional': False}]},
                {'surface_id': 's1', 'edges': []},
            ],
        }
        result = {'path': [[0.0, 0.0, 0.0, 's0'], [1.0, 0.0, 0.0, 's0'],
                           [2.0, 0.0, 1.0, 's1']],
                  'transitions': [{'from': 's0', 'to': 's1'}],
                  'length': 2.236}
        produced = route_contract.support_reference(result, mapping, identity('path'), revision=1)
        self.assertTrue(route_contract.validate_route(produced))
        self.assertTrue(ni.validate('route', produced))

    # -- 身份信封（与 task_lifecycle §2 一致）--

    def test_identity_requires_full_envelope(self):
        bad = route_sample()
        del bad['identity']['request_id']
        self._reject('route', bad, 'E_REFERENCE_IDENTITY')

    def test_identity_mission_id_must_be_string(self):
        """设计里 mission_id 是 string（topic_node 用整数，属待补缺口）。"""
        bad = route_sample()
        bad['identity']['mission_id'] = 7
        self._reject('route', bad, 'E_REFERENCE_IDENTITY')

    def test_identity_reference_type_must_match(self):
        bad = stream_sample()
        bad['identity']['reference_type'] = 'path'
        self._reject('waypoint_stream', bad, 'E_REFERENCE_IDENTITY')

    # -- Route 专属 --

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

        生产端补齐 path/transitions/cost_decomposition/身份信封后，本用例应改为正控。
        """
        self._reject('route', legacy_route_wire(), 'E_SCHEMA_REQUIRED')

    def test_route_map_and_capability_must_match_identity(self):
        for section, key, value, reason in (
                ('map', 'map_version', 99, 'E_REFERENCE_MAP'),
                ('capability', 'capability_version', 'other', 'E_REFERENCE_CAPABILITY')):
            with self.subTest(section=section):
                route = route_sample()
                route[section][key] = value
                self._reject('route', route, reason)

    # -- WaypointStream 专属 --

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

    def test_stream_running_without_waypoints(self):
        bad = stream_sample()
        bad['waypoints'] = []
        self._reject('waypoint_stream', bad, 'E_REFERENCE_STATE')

    def test_stream_running_with_terminal_reason(self):
        bad = stream_sample()
        bad['reason'] = 'ok'
        self._reject('waypoint_stream', bad, 'E_REFERENCE_STATE')

    def test_stream_terminal_with_waypoints(self):
        bad = stream_sample()
        bad['end_state'] = 'completed'
        bad['reason'] = 'ARRIVED'
        self._reject('waypoint_stream', bad, 'E_REFERENCE_STATE')

    def test_stream_terminal_may_have_no_waypoints(self):
        good = stream_sample()
        good['waypoints'] = []
        good['end_state'] = 'completed'
        good['reason'] = 'ARRIVED'
        self.assertTrue(ni.validate('waypoint_stream', good))

    def test_stream_terminal_needs_reason(self):
        bad = stream_sample()
        bad['waypoints'] = []
        bad['end_state'] = 'aborted'
        bad['reason'] = None
        self._reject('waypoint_stream', bad, 'E_REFERENCE_STATE')

    def test_stream_id_must_be_string(self):
        bad = stream_sample()
        bad['stream_id'] = 7
        self._reject('waypoint_stream', bad, 'E_SCHEMA_TYPE')

    def test_stream_point_too_short(self):
        bad = stream_sample()
        bad['waypoints'] = [{'xyz': [1.0, 2.0]}]
        self._reject('waypoint_stream', bad, 'E_SCHEMA_MINITEMS')

    def test_stream_point_non_numeric(self):
        bad = stream_sample()
        bad['waypoints'] = [{'xyz': ['1.0', 2.0, 0.0]}]
        self._reject('waypoint_stream', bad, 'E_SCHEMA_TYPE')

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

    # -- Trajectory 专属 --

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

    # -- 单一权威 --

    def test_reference_types_all_registered(self):
        """三个参考标识都必须在公共注册表里，且都有可加载 schema。"""
        root = os.path.dirname(HERE)
        with open(os.path.join(root, 'navigation_interfaces', 'type_registry.json'),
                  encoding='utf-8') as stream:
            registry = json.load(stream)
        registered = {item['type_id'] for item in registry['types']}
        for type_id, spec in ni.REFERENCE_TYPES.items():
            self.assertIn(type_id, registered, type_id)
            self.assertIn(spec['kind'], ni.SCHEMAS, type_id)
            self.assertTrue(ni.load(spec['kind'])['title'], type_id)
        self.assertEqual(set(ni.REFERENCE_CHANNELS), set(ni.REFERENCE_TYPES))


if __name__ == '__main__':
    unittest.main(verbosity=2)
