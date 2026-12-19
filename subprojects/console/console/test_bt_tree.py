#!/usr/bin/env python3
"""Read-only BT tree discovery/parsing tests (offline)."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bt_tree  # noqa: E402


class BtTreeTests(unittest.TestCase):
    def test_lists_repository_trees(self):
        payload = bt_tree.list_trees()
        self.assertTrue(payload['ok'])
        names = {item['name'] for item in payload['trees']}
        self.assertEqual(names, {'navigate_with_planner.xml'})
        self.assertEqual(payload['default'], 'navigate_with_planner.xml')

    def test_load_default_tree_structure_and_status_names(self):
        tree = bt_tree.load_tree()
        self.assertEqual(tree['main_tree_to_execute'], 'NavigateWithPlanner')
        self.assertEqual(tree['root']['tag'], 'BehaviorTree')

        def walk(node):
            yield node
            for child in node['children']:
                yield from walk(child)

        nodes = list(walk(tree['root']))
        tags = {node['tag'] for node in nodes}
        names = {node['name'] for node in nodes}
        self.assertIn('Fallback', tags)
        self.assertIn('Sequence', tags)
        self.assertIn('Recovery', tags)
        self.assertIn('wait_goal', names)
        self.assertIn('follow_path', names)
        self.assertIn('recovery_on_failure', names)
        self.assertTrue(tree['node_count'] > 5)

    def test_name_with_or_without_extension(self):
        with_ext = bt_tree.load_tree('navigate_with_planner.xml')
        without = bt_tree.load_tree('navigate_with_planner')
        self.assertEqual(with_ext['sha256'], without['sha256'])
        with self.assertRaises(bt_tree.TreeError):
            bt_tree.load_tree('navigate_single_goal.xml')

    def test_rejects_traversal_and_unknown_names(self):
        for name in ('../stacks.json', '/etc/passwd', 'foo/bar.xml', '..', '.hidden'):
            with self.subTest(name=name):
                with self.assertRaises(bt_tree.TreeError):
                    bt_tree.load_tree(name)
        with self.assertRaises(bt_tree.TreeError):
            bt_tree.load_tree('does_not_exist.xml')

    def test_parses_fixture_and_rejects_malformed(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / 'ok.xml').write_text(
                '<root main_tree_to_execute="T"><BehaviorTree ID="T">'
                '<Sequence name="seq"><WaitForGoal name="wait_goal"/></Sequence>'
                '</BehaviorTree></root>', encoding='utf-8')
            (base / 'bad.xml').write_text('<root><BehaviorTree>', encoding='utf-8')
            with mock.patch.object(bt_tree, 'TREES_DIR', base):
                listed = {item['name']: item for item in bt_tree.list_trees()['trees']}
                self.assertTrue(listed['ok.xml']['ok'])
                self.assertFalse(listed['bad.xml']['ok'])
                parsed = bt_tree.load_tree('ok')
                self.assertEqual(parsed['root']['children'][0]['name'], 'seq')
                with self.assertRaises(bt_tree.TreeError):
                    bt_tree.load_tree('bad.xml')


if __name__ == '__main__':
    unittest.main()
