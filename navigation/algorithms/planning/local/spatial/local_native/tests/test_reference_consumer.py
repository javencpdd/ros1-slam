"""原生参考分型消费（R3-02）：Route / WaypointStream / Trajectory 正反控。

只测"消费语义"，不测运动：身份、地图、修订、代次、序号、时效、支撑面、
以及"下一个航点"的取值，全部按契约判定；任何一项不成立都必须给出明确错误码。
"""
import json
import sys
import unittest
from unittest import mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import ros_node  # noqa: E402


def shared_state():
    return {'map': {'map_id': 'v8_m1_hdl', 'map_version': 2, 'frame': 'map',
                    'resolution': .1, 'surfaces': [
                        dict(surface_id=surface, z_reference=z, traversability='supported',
                             footprint={}, cells={'runs': [[0, 10, 1]]})
                        for surface, z in [('s0', 0.0), ('s1', 0.05)]]},
            'map_version': 2,
            'generation': 0, 'goal': None, 'mission_id': 0, 'path_revision': 0,
            'waypoint_index': 0, 'exec_gen': 0, 'revoked_mission': -1,
            'reference': None, 'last_error': 'ok'}


def route_payload(**over):
    payload = {'type_id': 'v9.route/1', 'schema_version': 1, 'route_id': 'request-7',
               'revision': 1, 'backend': 'support', 'frame': 'map',
               'identity': {'request_id': 'request-7', 'mission_id': 'mission-7',
                            'task_id': 'task-7', 'session_id': 'run-2', 'sender': 'test-bt',
                            'goal_seq': 7, 'execution_generation': 2, 'created_at': 20.0,
                            'robot_id': 'robot', 'capability_version': 'test-1',
                            'map_id': 'v8_m1_hdl', 'map_version': 2, 'reference_type': 'path'},
               'map': {'map_id': 'v8_m1_hdl', 'map_version': 2},
               'capability': {'robot_id': 'robot', 'capability_version': 'test-1'},
               'validity': {'valid_from': 21.0, 'valid_until': 100.0},
               'path': [{'xyz': [1.0, 0.0, 0.0], 'surface_id': 's0'},
                        {'xyz': [1.0, 0.0, 0.05], 'surface_id': 's1'}],
               'transitions': [{'from_index': 0, 'to_index': 1, 'kind': 'step',
                                'from_surface': 's0', 'to_surface': 's1'}],
               'cost_decomposition': {'distance_m': .05, 'time_s': None,
                                      'risk_expected_m': None, 'risk_known': False}}
    payload.update(over)
    return payload


def stream_payload(**over):
    payload = {'type_id': 'v9.waypoint_stream/1',
               'identity': {'mission_id': 7, 'path_revision': 1,
                            'execution_generation': 2},
               'map_id': 'v8_m1_hdl', 'map_version': 2, 'valid_until': 100.0,
               'seq': 3, 'waypoint_index': 0,
               'waypoints': [{'pose': [1.0, 0.0, 0.0], 'surface_id': 's0'}]}
    payload.update(over)
    return payload


class RouteConsumerTests(unittest.TestCase):
    def setUp(self):
        self.config = ros_node.native.Config()
        self.shared = shared_state()
        self.shared.update(route_execution=True, route_capability=route_payload()['capability'],
                           pose=(1.0, 0.0, 0.0), pose_at=50.0, obstacles_at=50.0,
                           localization_at=50.0, localization_ok=True)

    def receive(self, route):
        return ros_node.accept_reference(self.shared, route, 'path', 50.0, self.config)

    def advance(self):
        ros_node.route_execution.advance_route(
            self.shared, self.config, 50.0, 50.0, 1.0, ros_node.accept_goal_meta)

    def test_route_is_consumed_as_path_with_identity(self):
        shared = self.shared
        self.assertTrue(self.receive(route_payload()))
        self.assertEqual(shared['reference_type'], 'path')
        self.assertEqual(shared['goal'], (1.0, 0.0, 0.0))
        self.assertEqual(shared['reference']['waypoints'], 2)
        self.assertEqual(shared['reference']['identity']['mission_id'], 'mission-7')
        self.assertEqual(shared['reference']['transitions'], 1)
        self.assertEqual(shared['reference']['path_revision'], 1)
        self.assertEqual(shared['reference']['execution_generation'], 2)

    def test_same_xy_transition_waits_for_upper_support(self):
        self.assertTrue(self.receive(route_payload()))
        self.advance()
        self.assertEqual(self.shared['goal'], (1.0, 0.0, 0.05))
        self.advance()
        self.assertEqual(self.shared['reference']['state'], 'running')
        self.shared['pose'] = (1.0, 0.0, 0.05)
        self.advance()
        self.assertEqual(self.shared['reference']['state'], 'completed')
        self.assertIsNone(self.shared['goal'])
        self.assertTrue(self.shared['stop_latched'])

    def test_route_map_mismatch_is_rejected(self):
        self.shared['map']['map_id'] = 'other_map'
        self.assertFalse(self.receive(route_payload()))
        self.assertEqual(self.shared['last_error'], 'E_LOCAL_REFERENCE_MAP')

    def test_route_map_version_mismatch_is_rejected(self):
        self.shared['map']['map_version'] = 3
        self.assertFalse(self.receive(route_payload()))
        self.assertEqual(self.shared['last_error'], 'E_LOCAL_REFERENCE_MAP_VERSION')

    def test_route_expired_is_rejected(self):
        self.assertFalse(self.receive(route_payload(validity={'valid_from': 21., 'valid_until': 40.})))
        self.assertEqual(self.shared['last_error'], 'E_LOCAL_REFERENCE_EXPIRED')

    def test_active_route_stops_when_its_reference_expires(self):
        self.assertTrue(self.receive(route_payload()))
        self.assertEqual(ros_node.route_execution.check_active_route(self.shared, 100.0),
                         'E_LOCAL_REFERENCE_EXPIRED')
        self.assertIsNone(self.shared['goal'])
        self.assertTrue(self.shared['stop_latched'])
        self.assertEqual(self.shared['reference']['state'], 'invalidated')

    def test_empty_path_is_rejected(self):
        self.assertFalse(self.receive(route_payload(path=[])))
        self.assertEqual(self.shared['last_error'], 'E_LOCAL_REFERENCE_MALFORMED')

    def test_duplicate_route_does_not_reset_progress(self):
        self.assertTrue(self.receive(route_payload()))
        self.advance()
        self.assertTrue(self.receive(route_payload()))
        self.assertEqual(self.shared['reference']['waypoint_index'], 1)
        self.assertFalse(self.receive(route_payload(revision=0)))
        self.assertEqual(self.shared['reference']['waypoint_index'], 1)

    def test_native_route_requires_assembly_capability(self):
        self.shared['route_capability'] = dict(robot_id='robot', capability_version='different')
        self.assertFalse(self.receive(route_payload()))
        self.assertEqual(self.shared['reference_error'], 'E_LOCAL_REFERENCE_CAPABILITY')

    def test_malformed_pose_is_rejected(self):
        route = route_payload()
        route['path'][0]['xyz'] = ['x', 'y', 'z']
        self.assertFalse(self.receive(route))
        self.assertEqual(self.shared['last_error'], 'E_LOCAL_REFERENCE_MALFORMED')


class TypedChannelTests(unittest.TestCase):
    def test_unknown_type_id_is_rejected(self):
        shared = shared_state()
        self.assertFalse(ros_node.accept_reference(
            shared, route_payload(type_id='v9.route/9'), 'path', 50.0))
        self.assertEqual(shared['last_error'], 'E_LOCAL_REFERENCE_TYPE')

    def test_route_on_stream_channel_is_rejected(self):
        shared = shared_state()
        self.assertFalse(ros_node.accept_reference(
            shared, route_payload(), 'waypoint_stream', 50.0))
        self.assertEqual(shared['last_error'], 'E_LOCAL_REFERENCE_CHANNEL')

    def test_trajectory_type_maps_to_trajectory_reference(self):
        shared = shared_state()
        payload = {'type_id': 'v9.trajectory/1',
                   'identity': {'mission_id': 7, 'path_revision': 1,
                                'execution_generation': 2},
                   'map_id': 'v8_m1_hdl', 'map_version': 2, 'valid_until': 100.0,
                   'waypoints': [[0.5, 0.0, 0.0]]}
        self.assertTrue(ros_node.accept_reference(shared, payload, 'trajectory', 50.0))
        self.assertEqual(shared['reference_type'], 'trajectory')


class StreamConsumerTests(unittest.TestCase):
    def test_stream_is_consumed_as_waypoint_stream(self):
        shared = shared_state()
        self.assertTrue(ros_node.accept_reference(
            shared, stream_payload(), 'waypoint_stream', 50.0))
        self.assertEqual(shared['reference_type'], 'waypoint_stream')
        self.assertEqual(shared['goal'], (1.0, 0.0, 0.0))
        self.assertEqual(shared['reference']['seq'], 3)

    def test_out_of_order_seq_is_rejected(self):
        shared = shared_state()
        self.assertTrue(ros_node.accept_reference(
            shared, stream_payload(seq=5), 'waypoint_stream', 50.0))
        before = shared['goal']
        self.assertFalse(ros_node.accept_reference(
            shared, stream_payload(seq=4), 'waypoint_stream', 50.0))
        self.assertEqual(shared['last_error'], 'E_LOCAL_REFERENCE_SEQ')
        self.assertEqual(shared['goal'], before)

    def test_duplicate_seq_is_rejected(self):
        shared = shared_state()
        self.assertTrue(ros_node.accept_reference(
            shared, stream_payload(seq=5), 'waypoint_stream', 50.0))
        self.assertFalse(ros_node.accept_reference(
            shared, stream_payload(seq=5), 'waypoint_stream', 50.0))
        self.assertEqual(shared['last_error'], 'E_LOCAL_REFERENCE_SEQ')

    def test_stale_mission_is_rejected_by_identity_rules(self):
        shared = shared_state()
        self.assertTrue(ros_node.accept_reference(
            shared, stream_payload(), 'waypoint_stream', 50.0))
        stale = stream_payload(seq=6)
        stale['identity']['mission_id'] = 3
        self.assertFalse(ros_node.accept_reference(
            shared, stale, 'waypoint_stream', 50.0))
        self.assertEqual(shared['last_error'], 'E_LOCAL_STALE_MISSION')


class ProducerShapeTests(unittest.TestCase):
    """按真实生产者的字段形状验证消费（不是自造形状）。"""

    def test_previous_compact_route_shape_is_rejected(self):
        shared = shared_state()
        route = {'type_id': 'v9.route/1', 'schema_version': 1,
                 'identity': {'mission_id': 11, 'path_revision': 2,
                              'execution_generation': 3, 'waypoint_index': 0},
                 'route_id': 'r-11', 'frame': 'map', 'source': 'support',
                 'map_id': 'v8_m1_hdl', 'map_version': 2, 'valid_until': 200.0,
                 'waypoints': [[-4.05, -0.35, 0.107361, 'b05'],
                               [0.85, -1.75, 0.728820, 'b19']]}
        self.assertFalse(ros_node.accept_reference(shared, route, 'path', 100.0))
        self.assertEqual(shared['reference_error'], 'E_LOCAL_REFERENCE_MALFORMED')
        self.assertIsNone(shared['goal'])

    def test_far_stream_shape_is_consumed(self):
        """FAR 原生流：validity 窗口 + seq/revision + waypoints[[x,y,z]]。"""
        shared = shared_state()
        stream = {'type_id': 'v9.waypoint_stream/1', 'schema_version': 1,
                  'identity': {'mission_id': 11, 'path_revision': 1,
                               'execution_generation': 3},
                  'stream_id': 'm11-r1', 'frame': 'map', 'source': 'far',
                  'seq': 1, 'base_revision': 0, 'revision': 1,
                  'validity': {'valid_from': 90.0, 'valid_until': 120.0},
                  'waypoints': [[5.2, 3.6, 0.116308], [5.0, 3.2, 0.1163]],
                  'end_state': 'running', 'reason': 'ok'}
        self.assertTrue(ros_node.accept_reference(shared, stream, 'waypoint_stream', 100.0))
        self.assertEqual(shared['reference_type'], 'waypoint_stream')
        self.assertEqual(shared['goal'], (5.2, 3.6, 0.116308))

    def test_far_stream_expired_by_validity_window(self):
        shared = shared_state()
        stream = {'type_id': 'v9.waypoint_stream/1', 'seq': 1,
                  'identity': {'mission_id': 11, 'path_revision': 1,
                               'execution_generation': 3},
                  'map_id': 'v8_m1_hdl', 'map_version': 2,
                  'validity': {'valid_from': 10.0, 'valid_until': 20.0},
                  'waypoints': [[5.2, 3.6, 0.1163]]}
        self.assertFalse(ros_node.accept_reference(shared, stream, 'waypoint_stream', 100.0))
        self.assertEqual(shared['last_error'], 'E_LOCAL_REFERENCE_EXPIRED')


class WireTests(unittest.TestCase):
    def test_route_payload_is_json_serialisable(self):
        """参考必须是可序列化的单一 JSON 对象（String 传输，不夹带私有对象）。"""
        text = json.dumps(route_payload(), ensure_ascii=False)
        self.assertEqual(json.loads(text)['type_id'], 'v9.route/1')


class RouteTargetSelectionTests(unittest.TestCase):
    def test_skips_obstacle_inflated_and_view_blocked_waypoints(self):
        route = {'path': [
            {'xyz': [0.0, 0.0, 0.0], 'surface_id': 's0'},
            {'xyz': [0.3, 0.0, 0.0], 'surface_id': 's0'},
            {'xyz': [1.5, 1.5, 0.0], 'surface_id': 's0'},
            {'xyz': [3.0, 0.0, 0.0], 'surface_id': 's0'},
        ]}
        shared = {
            'map': {'resolution': 0.2, 'surfaces': [], 'obstacles': [
                {'min': [1.0, 1.0, 0.0], 'max': [2.0, 2.0, 2.0]}]},
            'traversability_view': None,
            'route_min_goal_m': 0.4,
        }
        config = ros_node.native.Config()
        with mock.patch.object(ros_node.route_execution, '_point_supported', return_value=True), \
                mock.patch.object(ros_node.route_execution, '_point_view_open', return_value=True):
            first = ros_node.route_execution._select_target(
                shared, route, 1, route['path'][0]['xyz'], config)
            self.assertEqual(first, 1)
            second = ros_node.route_execution._select_target(
                shared, route, 2, route['path'][1]['xyz'], config)
            self.assertEqual(second, 3)

    def test_view_blocked_target_falls_back_to_earlier_valid_waypoint(self):
        route = {'path': [
            {'xyz': [0.0, 0.0, 0.0], 'surface_id': 's0'},
            {'xyz': [0.3, 0.0, 0.0], 'surface_id': 's0'},
            {'xyz': [1.0, 0.0, 0.0], 'surface_id': 's0'},
        ]}
        shared = {'map': {'resolution': 0.2, 'surfaces': [], 'obstacles': []},
                  'traversability_view': None, 'route_min_goal_m': 0.4}
        config = ros_node.native.Config()
        with mock.patch.object(ros_node.route_execution, '_point_supported', return_value=True), \
                mock.patch.object(ros_node.route_execution, '_point_view_open',
                                  side_effect=lambda _s, p, _c: p['xyz'][0] == 0.3):
            index = ros_node.route_execution._select_target(
                shared, route, 1, route['path'][0]['xyz'], config)
            self.assertEqual(index, 1)


if __name__ == '__main__':
    unittest.main()
