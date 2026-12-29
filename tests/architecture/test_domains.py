"""Both domains may choose the same name, map ID and revision."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests/acceptance'),
                str(ROOT / 'subprojects/console/console')]
from test_lite3_maps import plane, point, write_cloud
from test_selfbuilt_maps import make_selfbuilt_fixture
from targets.gazebo import migrate
from targets.gazebo.maps import collections as library, world
from targets.gazebo.operations import patrol as simulation
from targets.lite3.migrate import migrate as copy_field
from targets.lite3.maps import build, bundle, site
from targets.lite3.operations import patrol as field


def fixture(root):
    write_cloud(root / 'raw.pcd', plane())
    capture = dict(schema=bundle.CAPTURE, capture_id='test_survey', units='m',
                   source_frame='survey', floor_hint_m=-.08, bounds_ij=[-12, -12, 12, 12],
                   calibration_sha256=None, raw_sha256=bundle.digest((root / 'raw.pcd').read_bytes()))
    (root / 'manifest.json').write_bytes(bundle.canonical(capture))
    build.build_pair(root, root / 'data/lite3', 'two_floor_nav', 1, 'two_floor_nav')
    return field.open_pair(root / 'data/lite3', 'two_floor_nav', 1)


class DomainTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_same_id_and_revision(self):
        survey = fixture(self.root)
        ref, support, _, _ = world.resolve(ROOT, {})
        self.assertEqual((ref['map_id'], ref['map_version']),
                         (survey.mapping['map_id'], survey.mapping['map_version']))
        world.validate(ROOT, ref)
        site.planner_map(survey.site)
        for value in (ref, support, dict(survey.site, world=ref)):
            with self.assertRaises(ValueError):
                site.planner_map(value)
        for value in (survey.site, survey.mapping):
            with self.assertRaises(ValueError):
                world.resolve(ROOT, value)
        for value in (survey.site, survey.mapping, dict(ref, world='m1_world.world'),
                      dict(ref, world_sha256='0'*64), dict(ref, map_version=True)):
            with self.assertRaises(ValueError):
                world.validate(ROOT, value)

    def test_tasks_are_private_and_immutable(self):
        root = self.root
        survey = fixture(root)
        shutil.copytree(ROOT / world.SCENE, root / world.SCENE)
        request = dict(initial_pose=[-5.1, 1.1, 1.1, 0], patrol=dict(laps=1, waypoints=[
            dict(pose=[-7.1, 1.1, 1.1, 0], dwell_s=2), dict(pose=[-5.1, 1.1, 1.1, 0], dwell_s=1)]))
        name = 'two_floor_nav'
        run = root / 'data/gazebo/runs' / name
        run.mkdir(parents=True)
        simulation.prepare_inputs(root, run, name, request)
        path = root / library.TASKS_REL / (name + '.patrol.json')
        sim = json.loads(path.read_bytes())
        simulation.validate_document(root, sim)
        task = dict(schema=field.PATROL, name=name, site_sha256=survey.digest,
                    start=point(-4), stops=[point(1), point(6)], laps=1)
        drafts = root / 'data/lite3/patrols'
        field.save_draft(survey, drafts, task)
        shutil.copyfile(path, drafts / path.name)
        self.assertEqual(field.list_drafts(survey, drafts), [task])
        for bad in (task, dict(task, schema=simulation.PATROL), dict(sim, world=survey.site)):
            with self.assertRaises(ValueError):
                simulation.validate_document(root, bad)
        for bad in (sim, dict(sim, schema=field.PATROL), dict(task, site_sha256='1'*64)):
            with self.assertRaises(ValueError):
                survey.validate_draft(bad)
        with self.assertRaises(FileExistsError):
            simulation.prepare_inputs(root, run, name, request)
        with self.assertRaises(ValueError):
            world.resolve(root, dict(app=str(path), task=str(path), map_json=str(survey.path)))
        (root / world.SCENE / 'worlds/open.world').write_text('changed')
        with self.assertRaises(ValueError):
            simulation.validate_document(root, sim)

    def test_historical_drafts_keep_the_original_digest(self):
        survey = fixture(self.root)
        old = self.root / 'old'
        site_path = old / 'sites/test.site.json'
        field.write_new(site_path, {k: v for k, v in survey.site.items()
                                   if k not in ('pair_id', 'prior_sha256', 'quality_sha256', 'transform_sha256')})
        draft = dict(schema=field.PATROL, name='two_floor_nav', site_sha256=bundle.digest(site_path.read_bytes()),
                     start=point(-4), stops=[point(1), point(6)], laps=1)
        field.write_new(old / 'patrols/a.patrol.json', draft)
        field.write_new(old / 'patrols/b.patrol.json', dict(draft, site_sha256=survey.digest))
        field.write_new(old / 'sites/foreign.site.json', world.resolve(ROOT, {})[0])
        new = self.root / 'history'
        report = copy_field(old, new)
        self.assertEqual(report['patrols'], ['a.patrol.json'])
        self.assertEqual(len(report['excluded']), 2)
        self.assertEqual(site_path.read_bytes(), (new / 'sites/test.site.json').read_bytes())
        self.assertEqual(field.list_drafts(survey, new / 'patrols'), [])
        with self.assertRaises(ValueError):
            copy_field(old, new)

    def test_explicit_foreign_stores(self):
        for name in ('gazebo', 'mujoco'):
            with self.assertRaises(ValueError):
                bundle.pair_path(self.root / 'data' / name, 'lab', 1)
        with self.assertRaises(ValueError):
            field.checked_library(self.root / 'data/gazebo/tasks')
        (self.root / 'foreign').symlink_to(self.root / 'data/gazebo')
        with self.assertRaises(ValueError):
            bundle.pair_path(self.root / 'foreign', 'lab', 1)

    def test_no_redirects(self):
        root = self.root
        (root / 'data/lite3').mkdir(parents=True)
        (root / 'data/gazebo').symlink_to('lite3')
        with self.assertRaises(ValueError):
            library.local(root, library.TASKS_REL)
        with self.assertRaises(ValueError):
            migrate.migrate(root)
        with self.assertRaises(ValueError):
            field.checked_library(root / 'data/gazebo')
        pcd = root / 'data/lite3/map.pcd'
        pcd.write_bytes(b'field')
        with self.assertRaises(ValueError):
            library.save_mapping_capture(root, 'data/lite3/map.pcd', {})
        self.assertEqual(pcd.read_bytes(), b'field')

    def test_migration_and_changed_capture(self):
        root = self.root
        make_selfbuilt_fixture(root)
        g = root / 'data/gazebo'
        world_path = root / library.world_spec('m1_world.world')['path']
        world_path.parent.mkdir(parents=True, exist_ok=True)
        world_path.write_text('world')
        archive = root / 'data/maps'
        g.rename(archive)
        (archive / 'registry.json').write_text(json.dumps(dict(schema='map_registry/v1',
            maps=[dict(map_id='lab', version=1), dict(map_id='lab', version=1, selfbuilt=True)])))
        self.assertEqual(library.selfbuilt_scenes(root), [])
        self.assertEqual(library.list_pcds(root), [])
        pcd = next(archive.rglob('map.pcd'))
        original = pcd.read_bytes()
        pcd.write_bytes(b'x' * len(original))
        with self.assertRaises(ValueError):
            migrate.migrate(root)
        self.assertFalse(g.exists())
        pcd.write_bytes(original)
        report = migrate.migrate(root)
        self.assertEqual((len(report['captures']), len(report['excluded'])), (1, 2))
        self.assertEqual(pcd.read_bytes(), original)
        with self.assertRaises(FileExistsError):
            migrate.migrate(root)

    def test_selfbuilt_tampering(self):
        for key in ('map_rel', 'task_rel', 'app_rel', 'collection_pcd'):
            with self.subTest(key=key):
                root = self.root / key
                files = make_selfbuilt_fixture(root)
                request, = library.selfbuilt_scenes(root)
                library.selected_files(root, request)
                from navigation.maps.geometry.pointcloud import read_cloud
                source = (root / files['collection_pcd']).read_bytes()
                prior = library.localization_prior(root, 'm1_world.world')
                self.assertRegex(prior, r'^priors/[0-9a-f]{64}$')
                points, digest, _ = read_cloud(root/'data/gazebo'/(prior+'.pcd'))
                self.assertEqual('priors/'+digest, prior)
                self.assertAlmostEqual(float(points[0, 2]), .45)
                self.assertEqual((root / files['collection_pcd']).read_bytes(), source)
                with self.assertRaises(ValueError):
                    library.localization_prior(root, 'open.world')
                (root / files[key]).write_text('{}')
                self.assertEqual(library.selfbuilt_scenes(root), [])
                with self.assertRaises(ValueError):
                    library.selected_files(root, request)


if __name__ == '__main__':
    unittest.main(verbosity=2)
