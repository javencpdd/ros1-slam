"""R1-02 独立安装自检：纯 schema、无 ROS、合法/非法输入。"""
import json
import os
import sys
import unittest

import navigation_interfaces as ni


VALID_DELTA = {
    'schema_version': 1,
    'map_id': 'm1',
    'base_version': 1,
    'delta_id': 'd1',
    'source': {'uri': 'design://m1', 'sha256': 'a' * 64},
    'ops': [{'op': 'remove_surface', 'surface_id': 's1'}],
}


class StandaloneTest(unittest.TestCase):
    def test_import_does_not_pull_ros(self):
        self.assertNotIn('rospy', sys.modules)
        self.assertNotIn('tf2_ros', sys.modules)
        self.assertIn('manifest', ni.SCHEMAS)
        self.assertIn('task', ni.SCHEMAS)

    def test_loads_all_registered_schemas(self):
        for kind in ni.SCHEMAS:
            schema = ni.load(kind)
            self.assertIsInstance(schema, dict)
            self.assertIn('title', schema)

    def test_valid_delta(self):
        self.assertTrue(ni.validate('map_delta', VALID_DELTA))

    def test_missing_required_field(self):
        bad = dict(VALID_DELTA)
        del bad['delta_id']
        with self.assertRaises(ni.ContractError) as ctx:
            ni.validate('map_delta', bad)
        self.assertEqual(ctx.exception.code, 'E_SCHEMA_REQUIRED')

    def test_unknown_field_rejected(self):
        bad = dict(VALID_DELTA, extra=1)
        with self.assertRaises(ni.ContractError) as ctx:
            ni.validate('map_delta', bad)
        self.assertEqual(ctx.exception.code, 'E_SCHEMA_UNKNOWN_FIELD')

    def test_bad_source_sha_rejected(self):
        bad = json.loads(json.dumps(VALID_DELTA))
        bad['source']['sha256'] = 'x'
        with self.assertRaises(ni.ContractError) as ctx:
            ni.validate('map_delta', bad)
        self.assertEqual(ctx.exception.code, 'E_SCHEMA_PATTERN')

    def test_registry_hashes_match_schemas(self):
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(here, 'navigation_interfaces', 'type_registry.json'), encoding='utf-8') as stream:
            registry = json.load(stream)
        self.assertTrue(registry['types'])
        import hashlib
        for item in registry['types']:
            path = os.path.join(here, 'navigation_interfaces', item['schema_path'])
            with open(path, 'rb') as stream:
                digest = hashlib.sha256(stream.read()).hexdigest()
            self.assertEqual(digest, item['schema_sha256'], item['type_id'])


if __name__ == '__main__':
    unittest.main()
