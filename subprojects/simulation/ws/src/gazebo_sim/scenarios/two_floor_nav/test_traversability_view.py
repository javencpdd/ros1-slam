"""Rebuild and verify the two_floor open-scene static traversability view."""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[7]
sys.path.insert(0, str(REPO / 'navigation/algorithms/common/traversability'))
from navigation_traversability import builder, map_v1  # noqa: E402

PROFILE = REPO / 'navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json'
POLICY = REPO / 'navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json'
MAP = HERE / 'maps/open.json'
OBS = HERE / 'maps/traversability/open.geometry_observation.json'
VIEW = HERE / 'maps/traversability/open.x86_sim.v1.json'


class TwoFloorViewTests(unittest.TestCase):
    def test_artifact_rebuilds_byte_identical_and_matches_map(self):
        mapping = json.loads(MAP.read_text(encoding='utf-8'))
        observation = json.loads(OBS.read_text(encoding='utf-8'))
        view, rebuilt_obs = builder.build_view(
            profile_path=PROFILE, policy_path=POLICY, scenario='two_floor_nav',
            support_map=mapping, observation=observation)
        self.assertEqual(rebuilt_obs, observation)
        self.assertEqual(map_v1.canonical_bytes(view), VIEW.read_bytes())
        loaded = map_v1.load_view(VIEW, profile_path=PROFILE, policy_path=POLICY,
                                  scenario='two_floor_nav')
        map_v1.verify_view_for_map(loaded, mapping)
        self.assertEqual(loaded['summary']['cells']['unknown'], 0)
        self.assertEqual(loaded['summary']['edges']['unknown'], 0)
        self.assertGreater(loaded['summary']['edges']['passable'], 0)
        self.assertFalse(loaded['grants_motion'])
        self.assertEqual(loaded['real_robot'], 'prohibited')

    def test_geometry_observation_requires_explicit_clearance(self):
        mapping = json.loads(MAP.read_text(encoding='utf-8'))
        with self.assertRaises(map_v1.MapError) as raised:
            builder.observation_from_support_geometry(
                mapping, overhead_clearance_m=None, observation_id='bad')
        self.assertEqual(raised.exception.code, 'E_TRAV_OBSERVATION_INVALID')


if __name__ == '__main__':
    unittest.main()
