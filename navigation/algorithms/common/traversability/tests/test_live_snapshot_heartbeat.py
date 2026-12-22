#!/usr/bin/env python3
"""Snapshot/heartbeat protocol, reuse and negative-control tests."""
import copy
import json
import sys
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[5]
for path in (
        HERE,
        ROOT / 'navigation/algorithms/common/geometry',
        ROOT / 'navigation/algorithms/planning/global/3d/support',
        ROOT / 'navigation/robots/capability',
        ROOT / 'navigation/platform/nav_platform/src'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from navigation_traversability import map_v1, live
import support_map as rep

PROFILE = ROOT / 'navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json'
POLICY = ROOT / 'navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json'


def cell(sid, ix, iy, z=0.0):
    return {'surface_id': sid, 'ix': ix, 'iy': iy, 'covered': True,
            'unknown': False, 'z_mean': z, 'z_min': z, 'z_max': z,
            'step_height_m': 0.0, 'slope_deg': 0.0, 'roughness_m': 0.0,
            'overhead_clearance_m': 1.0, 'support_width_m': 1.0}


class LiveSnapshotHeartbeatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cells = {(ix, iy) for ix in range(100) for iy in range(60)}
        cls.mapping = rep.build_support_map(
            'big_map', .1, [0., 0., 0.],
            [{'surface_id': 'floor', 'z_reference': 0.0,
              'data_uri': 'floor://big',
              'footprint': {'min_x': 0., 'max_x': 10., 'min_y': 0., 'max_y': 6.},
              'cells': cells, 'edges': []}],
            None, {'uri': 'fixture://big', 'sha256': 'a' * 64})
        obs = {'observation_id': 'obs-big', 'source': 'fixture', 'frame': 'map',
               'map_id': 'big_map', 'map_version': 1, 'stamp': 999.0,
               'unknown_policy': 'keep_unknown',
               'validity': {'max_age_s': 100000.0},
               'cells': [cell('floor', ix, iy) for ix, iy in sorted(cells)]}
        cls.view = map_v1.compile_view(
            cls.mapping, obs, PROFILE, POLICY, scenario='x86_sim_fixture', now=1000.0)
        cls.capability = cls.view['capability']['capability_version']
        cls.cells = [cell('floor', ix, iy) for ix, iy in sorted(cells)]

    def _geometry(self, cells=None, **overrides):
        value = {'observation_id': 'live-big', 'source': 'fixture',
                 'frame': 'map', 'map_id': 'big_map', 'map_version': 1,
                 'unknown_policy': 'keep_unknown',
                 'tf': {'source_frame': 'map', 'target_frame': 'map'},
                 'cells': cells if cells is not None else copy.deepcopy(self.cells)}
        value.update(overrides)
        return value

    def _snapshot(self, generation='gen-1', version=1, capability=None,
                  geometry=None):
        return live.build_live_snapshot(
            geometry or self._geometry(), generation,
            capability_version=self.capability if capability is None else capability,
            snapshot_version=version)

    def _heartbeat(self, snapshot, stamp, seq, validity=None, fault=None):
        return live.build_live_heartbeat(
            snapshot, stamp, seq, validity=validity or {'max_age_s': 100.0},
            fault=fault)

    def _ready_feed(self):
        feed = live.LiveObservationFeed(self.view)
        snapshot = self._snapshot()
        feed.on_snapshot(snapshot)
        result = feed.on_heartbeat(self._heartbeat(snapshot, 1000.5, 1), 1000.5)
        self.assertEqual(result['evaluation']['status'], 'ready')
        return feed, snapshot

    def test_6000_cell_snapshot_and_100_heartbeats_reuse_evaluation(self):
        snapshot = self._snapshot()
        self.assertEqual(len(snapshot['cells']), 6000)
        self.assertEqual(snapshot['schema'], live.SNAPSHOT_SCHEMA)
        self.assertEqual(snapshot['snapshot_digest'],
                         live.geometry_digest(snapshot))
        heartbeat = self._heartbeat(snapshot, 1000.5, 1)
        self.assertNotIn('cells', heartbeat)
        self.assertEqual(heartbeat['schema'], live.HEARTBEAT_SCHEMA)
        for key in ('source', 'snapshot_digest', 'snapshot_version', 'stamp',
                    'validity', 'stale', 'packet_lost', 'clock_regressed',
                    'fault_reason'):
            self.assertIn(key, heartbeat)
        self.assertLess(len(json.dumps(heartbeat, separators=(',', ':'))),
                        len(json.dumps(snapshot, separators=(',', ':'))) // 100)
        feed = live.LiveObservationFeed(self.view)
        feed.on_snapshot(snapshot)
        started = time.perf_counter()
        first = feed.on_heartbeat(heartbeat, 1000.5)
        first_elapsed = time.perf_counter() - started
        self.assertEqual(first['evaluation']['status'], 'ready')
        self.assertFalse(first['reused'])
        self.assertEqual(feed.evaluate_calls, 1)
        heartbeat_started = time.perf_counter()
        for index in range(100):
            stamp = 1000.6 + index * 0.01
            result = feed.on_heartbeat(
                self._heartbeat(snapshot, stamp, index + 2), stamp)
            self.assertEqual(result['evaluation']['status'], 'ready')
            self.assertTrue(result['reused'])
            self.assertEqual(result['evaluate_calls'], 1)
        heartbeat_elapsed = time.perf_counter() - heartbeat_started
        self.assertEqual(feed.evaluate_calls, 1)
        print('live_snapshot_timing cells=6000 heartbeats=100 '
              'evaluate_calls=%d first_eval_s=%.6f heartbeats_s=%.6f'
              % (feed.evaluate_calls, first_elapsed, heartbeat_elapsed))

    def test_single_cell_change_reevaluates_and_rejects_old_heartbeat(self):
        feed, snapshot = self._ready_feed()
        changed_cells = copy.deepcopy(self.cells)
        changed_cells[0]['unknown'] = True
        changed = self._snapshot(version=2, geometry=self._geometry(cells=changed_cells))
        info = feed.on_snapshot(changed)
        self.assertTrue(info['changed'])
        self.assertIsNone(feed.evaluation)
        result = feed.on_heartbeat(
            self._heartbeat(changed, 1001.0, 2), 1001.0)
        self.assertEqual(result['evaluation']['status'], 'ready')
        self.assertFalse(result['reused'])
        self.assertEqual(feed.evaluate_calls, 2)
        key = ('floor', 0, 0)
        self.assertFalse(result['evaluation']['cells'][key]['passable'])
        self.assertEqual(result['evaluation']['cells'][key]['transition'],
                         'live_unknown')
        with self.assertRaises(map_v1.MapError) as raised:
            feed.on_heartbeat(self._heartbeat(snapshot, 1001.1, 3), 1001.1)
        self.assertEqual(raised.exception.code, 'E_TRAV_LIVE_ORDER')
        self.assertTrue(getattr(raised.exception, 'stale_replay', False))
        self.assertEqual(feed.evaluation['snapshot_version'], 2)
        self.assertEqual(feed.evaluate_calls, 2)

    def test_mismatched_version_digest_capability_map_and_generation(self):
        feed, snapshot = self._ready_feed()
        bad_version = self._heartbeat(snapshot, 1000.6, 2)
        bad_version['snapshot_version'] = 99
        with self.assertRaises(map_v1.MapError) as raised:
            feed.on_heartbeat(bad_version, 1000.6)
        self.assertEqual(raised.exception.code, 'E_TRAV_LIVE_VERSION')
        bad_digest = self._heartbeat(snapshot, 1000.6, 2)
        bad_digest['snapshot_digest'] = '0' * 64
        with self.assertRaises(map_v1.MapError) as raised:
            feed.on_heartbeat(bad_digest, 1000.6)
        self.assertEqual(raised.exception.code, 'E_TRAV_LIVE_DIGEST')
        bad_cap = self._heartbeat(snapshot, 1000.6, 2)
        bad_cap['capability_version'] = 'other-capability'
        with self.assertRaises(map_v1.MapError) as raised:
            feed.on_heartbeat(bad_cap, 1000.6)
        self.assertEqual(raised.exception.code, 'E_TRAV_LIVE_CAPABILITY')
        bad_generation = self._heartbeat(snapshot, 1000.6, 2)
        bad_generation['publisher_generation'] = 'foreign-generation'
        with self.assertRaises(map_v1.MapError) as raised:
            feed.on_heartbeat(bad_generation, 1000.6)
        self.assertEqual(raised.exception.code, 'E_TRAV_LIVE_GENERATION')
        self.assertEqual(feed.last_seq, 1)
        self.assertEqual(feed.evaluation['status'], 'ready')
        with self.assertRaises(map_v1.MapError) as raised:
            feed.on_snapshot(self._snapshot(
                version=2, capability='other-capability'))
        self.assertEqual(raised.exception.code, 'E_TRAV_LIVE_CAPABILITY')
        tampered = copy.deepcopy(self._snapshot(version=2))
        tampered['snapshot_digest'] = 'f' * 64
        with self.assertRaises(map_v1.MapError) as raised:
            feed.on_snapshot(tampered)
        self.assertEqual(raised.exception.code, 'E_TRAV_LIVE_DIGEST')
        bad_map = self._snapshot(version=2, geometry=self._geometry(map_id='other'))
        with self.assertRaises(map_v1.MapError) as raised:
            feed.on_snapshot(bad_map)
        self.assertEqual(raised.exception.code, 'E_TRAV_MAP_MISMATCH')
        result = feed.on_heartbeat(
            self._heartbeat(snapshot, 1000.7, 2), 1000.7)
        self.assertTrue(result['reused'])
        self.assertEqual(feed.evaluate_calls, 1)

    def test_out_of_order_duplicate_and_clock_regression_do_not_refresh(self):
        feed, snapshot = self._ready_feed()
        self.assertTrue(feed.on_heartbeat(
            self._heartbeat(snapshot, 1000.6, 2), 1000.6)['reused'])
        for heartbeat, now in (
                (self._heartbeat(snapshot, 1000.7, 2), 1000.7),
                (self._heartbeat(snapshot, 1000.5, 3), 1000.7)):
            with self.assertRaises(map_v1.MapError) as raised:
                feed.on_heartbeat(heartbeat, now)
            self.assertEqual(raised.exception.code, 'E_TRAV_LIVE_ORDER')
            self.assertTrue(getattr(raised.exception, 'stale_replay', False))
        self.assertEqual(feed.last_seq, 2)
        self.assertAlmostEqual(feed.last_stamp, 1000.6)
        self.assertAlmostEqual(feed.evaluation['observation_stamp'], 1000.6)
        self.assertEqual(feed.evaluate_calls, 1)

    def test_expiry_and_fault_info_hold_without_reevaluation_then_recover(self):
        feed, snapshot = self._ready_feed()
        expired = feed.on_heartbeat(
            self._heartbeat(snapshot, 1000.5, 2, validity={'max_age_s': 4.0}),
            1010.0)
        self.assertFalse(expired['fresh'])
        self.assertEqual(expired['evaluation']['status'], 'hold')
        self.assertEqual(expired['evaluation']['reason'], 'observation_expired')
        self.assertEqual(feed.evaluate_calls, 1)
        recovered = feed.on_heartbeat(
            self._heartbeat(snapshot, 1010.1, 3), 1010.1)
        self.assertTrue(recovered['reused'])
        self.assertEqual(recovered['evaluation']['status'], 'ready')
        self.assertEqual(feed.evaluate_calls, 1)
        fault_cases = (
            ({'stale': True, 'fault_reason': 'source_stale'}, 'source_stale'),
            ({'packet_lost': True, 'fault_reason': 'packet_gap'}, 'packet_gap'),
            ({'clock_regressed': True, 'fault_reason': 'clock_rollback'},
             'clock_rollback'),
        )
        seq = 4
        stamp = 1010.2
        for fault, reason in fault_cases:
            heartbeat = self._heartbeat(snapshot, stamp, seq, fault=fault)
            result = feed.on_heartbeat(heartbeat, stamp)
            self.assertFalse(result['fresh'])
            self.assertEqual(result['evaluation']['status'], 'hold')
            self.assertIn(reason, result['evaluation']['reason'])
            self.assertEqual(feed.evaluate_calls, 1)
            seq += 1
            stamp += 0.1
        final = feed.on_heartbeat(
            self._heartbeat(snapshot, stamp, seq), stamp)
        self.assertEqual(final['evaluation']['status'], 'ready')
        self.assertTrue(final['reused'])
        self.assertEqual(feed.evaluate_calls, 1)

    def test_minimal_heartbeat_and_tf_less_snapshot_bind_through_digest(self):
        feed, snapshot = self._ready_feed()
        minimal = {
            'schema': live.HEARTBEAT_SCHEMA,
            'source': snapshot['source'],
            'snapshot_version': snapshot['snapshot_version'],
            'snapshot_digest': snapshot['snapshot_digest'],
            'stamp': 1000.6,
            'validity': {'max_age_s': 10.0},
            'seq': 2,
        }
        result = feed.on_heartbeat(minimal, 1000.6)
        self.assertEqual(result['evaluation']['status'], 'ready')
        self.assertTrue(result['reused'])
        self.assertEqual(feed.evaluate_calls, 1)
        geometry = self._geometry()
        geometry.pop('tf')
        snapshot2 = self._snapshot(version=1, generation='gen-tf-less',
                                   geometry=geometry)
        feed2 = live.LiveObservationFeed(self.view)
        feed2.on_snapshot(snapshot2)
        self.assertEqual(snapshot2.get('tf'), None)
        result2 = feed2.on_heartbeat(self._heartbeat(snapshot2, 1000.6, 1), 1000.6)
        self.assertEqual(result2['evaluation']['status'], 'ready')

    def test_latest_only_worker_drops_queued_requests(self):
        seen = []
        gate = __import__('threading').Event()

        def handler(token, payload):
            if payload == 'slow':
                gate.wait(2.0)
            seen.append((token, payload))

        worker = live.LatestOnlyWorker(handler)
        worker.start()
        try:
            worker.submit('slow')
            time.sleep(0.02)
            for index in range(5):
                worker.submit(('latest', index))
            self.assertTrue(worker.wait_idle(2.0))
            gate.set()
            self.assertEqual(seen[0], (1, 'slow'))
            self.assertEqual(seen[-1][1], ('latest', 4))
            self.assertLessEqual(len(seen), 2)
            self.assertGreaterEqual(worker.dropped, 3)
        finally:
            gate.set()
            worker.close()

    def test_runtime_checker_separates_clocks_and_rejects_bad_values(self):
        snapshot = self._snapshot()
        feed = live.LiveObservationFeed(self.view)
        feed.on_snapshot(snapshot)
        first = feed.on_heartbeat(
            self._heartbeat(snapshot, 1000.5, 1, validity={'max_age_s': 4.0}),
            1000.5)
        base = time.monotonic()
        runtime = live.make_live_runtime(
            first['evaluation'], first['heartbeat'], base,
            snapshot=first['snapshot'])
        self.assertIsNone(live.live_runtime_error(
            self.view, first['evaluation'], runtime, 1000.6, base,
            wall_lease=4.0))
        second = feed.on_heartbeat(
            self._heartbeat(snapshot, 1000.7, 2, validity={'max_age_s': 4.0}),
            1000.7)
        runtime2 = live.make_live_runtime(
            second['evaluation'], second['heartbeat'], base + 1.0,
            snapshot=second['snapshot'])
        self.assertEqual(second['evaluation']['evaluated_at'],
                         first['evaluation']['evaluated_at'])
        self.assertEqual(second['evaluation']['evaluated_wall_at'],
                         first['evaluation']['evaluated_wall_at'])
        self.assertEqual(runtime2['source_stamp'], 1000.7)
        self.assertEqual(runtime2['received_wall'], base + 1.0)
        self.assertEqual(live.live_runtime_error(
            self.view, second['evaluation'], runtime2, 1005.0, base + 1.0,
            wall_lease=4.0), 'E_TRAV_LIVE_HOLD')
        self.assertEqual(live.live_runtime_error(
            self.view, second['evaluation'], runtime2, 1000.8, base + 6.0,
            wall_lease=4.0), 'E_TRAV_LIVE_HOLD')
        bad_clock = copy.deepcopy(runtime2)
        bad_clock['source_stamp'] = float('nan')
        self.assertEqual(live.live_runtime_error(
            self.view, second['evaluation'], bad_clock, 1000.8, base + 1.0,
            wall_lease=4.0), 'E_TRAV_LIVE_HOLD')
        bad_validity = copy.deepcopy(runtime2)
        bad_validity['validity'] = {'max_age_s': float('nan')}
        self.assertEqual(live.live_runtime_error(
            self.view, second['evaluation'], bad_validity, 1000.8, base + 1.0,
            wall_lease=4.0), 'E_TRAV_LIVE_HOLD')
        for key in ('stale', 'packet_lost', 'clock_regressed'):
            faulted = copy.deepcopy(runtime2)
            faulted[key] = True
            self.assertEqual(live.live_runtime_error(
                self.view, second['evaluation'], faulted, 1000.8, base + 1.0,
                wall_lease=4.0), 'E_TRAV_LIVE_HOLD')
        for key, mutate, code in (
                ('publisher_generation', 'other', 'E_TRAV_LIVE_GENERATION'),
                ('snapshot_digest', '0' * 64, 'E_TRAV_DIGEST'),
                ('snapshot_version', 99, 'E_TRAV_LIVE_VERSION'),
                ('heartbeat_seq', 99, 'E_TRAV_LIVE_ORDER')):
            bad = copy.deepcopy(runtime2)
            bad[key] = mutate
            self.assertEqual(live.live_runtime_error(
                self.view, second['evaluation'], bad, 1000.8, base + 1.0,
                wall_lease=4.0), code)
        bad_map = copy.deepcopy(runtime2)
        bad_map['map_id'] = 'other_map'
        self.assertEqual(live.live_runtime_error(
            self.view, second['evaluation'], bad_map, 1000.8, base + 1.0,
            wall_lease=4.0), 'E_TRAV_MAP_MISMATCH')
        bad_tf = copy.deepcopy(runtime2)
        bad_tf['tf'] = {'source_frame': 'other', 'target_frame': 'map'}
        self.assertEqual(live.live_runtime_error(
            self.view, second['evaluation'], bad_tf, 1000.8, base + 1.0,
            wall_lease=4.0), 'E_TRAV_MAP_MISMATCH')
        bad_cap = copy.deepcopy(runtime2)
        bad_cap['capability_version'] = 'other'
        self.assertEqual(live.live_runtime_error(
            self.view, second['evaluation'], bad_cap, 1000.8, base + 1.0,
            wall_lease=4.0), 'E_TRAV_LIVE_CAPABILITY')
        bad_stamp = copy.deepcopy(runtime2)
        bad_stamp['source_stamp'] = 1000.0
        self.assertEqual(live.live_runtime_error(
            self.view, second['evaluation'], bad_stamp, 1000.8, base + 1.0,
            wall_lease=4.0), 'E_TRAV_LIVE_HOLD')
        nan_cells = copy.deepcopy(self.cells)
        nan_cells[0]['z_mean'] = float('nan')
        with self.assertRaises(map_v1.MapError) as raised:
            live.build_live_snapshot(
                self._geometry(cells=nan_cells), 'gen-bad',
                capability_version=self.capability)
        self.assertEqual(raised.exception.code, 'E_TRAV_OBSERVATION_INVALID')
        legacy_obs = self._geometry(cells=nan_cells, stamp=1000.5,
                                    validity={'max_age_s': 4.0})
        with self.assertRaises(map_v1.MapError) as raised:
            live.evaluate_live(self.view, legacy_obs, now=1000.5, validated=True)
        self.assertEqual(raised.exception.code, 'E_TRAV_OBSERVATION_INVALID')

    def test_heartbeat_carrying_cells_is_rejected_without_refresh(self):
        feed, snapshot = self._ready_feed()
        bad = self._heartbeat(snapshot, 1000.6, 2)
        bad['cells'] = []
        with self.assertRaises(map_v1.MapError) as raised:
            feed.on_heartbeat(bad, 1000.6)
        self.assertEqual(raised.exception.code, 'E_TRAV_LIVE_SCHEMA')
        self.assertEqual(feed.last_seq, 1)
        self.assertEqual(feed.evaluate_calls, 1)
        self.assertEqual(feed.evaluation['status'], 'ready')

    def test_late_subscriber_pending_heartbeat_waits_for_snapshot(self):
        feed = live.LiveObservationFeed(self.view)
        snapshot = self._snapshot()
        heartbeat = self._heartbeat(snapshot, 1000.5, 1)
        with self.assertRaises(map_v1.MapError) as raised:
            feed.on_heartbeat(heartbeat, 1000.5)
        self.assertEqual(raised.exception.code, 'E_TRAV_LIVE_SNAPSHOT_MISSING')
        self.assertIsNone(feed.evaluation)
        self.assertEqual(feed.pending_heartbeat['seq'], 1)
        feed.on_snapshot(snapshot)
        pending = feed.pending_heartbeat
        result = feed.on_heartbeat(pending, 1000.5)
        self.assertEqual(result['evaluation']['status'], 'ready')
        self.assertEqual(feed.evaluate_calls, 1)

    def test_restart_new_generation_binds_and_old_generation_is_rejected(self):
        feed, snapshot = self._ready_feed()
        restarted = self._snapshot(generation='gen-2', version=1)
        info = feed.on_snapshot(restarted)
        self.assertTrue(info['changed'])
        self.assertIsNone(feed.evaluation)
        old = self._heartbeat(snapshot, 1001.0, 2)
        with self.assertRaises(map_v1.MapError) as raised:
            feed.on_heartbeat(old, 1001.0)
        self.assertEqual(raised.exception.code, 'E_TRAV_LIVE_ORDER')
        self.assertTrue(getattr(raised.exception, 'stale_replay', False))
        self.assertIsNone(feed.evaluation)
        result = feed.on_heartbeat(
            self._heartbeat(restarted, 1001.1, 1), 1001.1)
        self.assertEqual(result['evaluation']['status'], 'ready')
        self.assertEqual(result['evaluation']['publisher_generation'], 'gen-2')
        self.assertEqual(feed.evaluate_calls, 2)
        with self.assertRaises(map_v1.MapError) as raised:
            feed.on_snapshot(snapshot)
        self.assertEqual(raised.exception.code, 'E_TRAV_LIVE_ORDER')
        self.assertTrue(getattr(raised.exception, 'stale_replay', False))
        self.assertEqual(feed.snapshot['publisher_generation'], 'gen-2')


if __name__ == '__main__':
    unittest.main()
