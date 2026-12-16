"""V8-05 composer 首切片测试：结构检测四族＋正例，负例理由码逐例对账。

正例组合取自 3D 在册 manifest（faster_lio＋localization＋map_file＋global3d_topic＋local_native＋safety）；
负例优先用真实组合（重复角色/缺依赖），TF/命令冲突用临时目录注入。
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_PKG_SRC = Path(__file__).resolve().parents[1] / 'src'  # 测试直跑时定位正式包
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly import composer as comp  # noqa: E402

MDIR = HERE.parent / 'registry' / 'data' / 'manifests'
STACK = ['nav.odometry.faster_lio', 'nav.global_localization',
         'nav.fw.map_file', 'nav.fw.global3d_topic',
         'nav.fw.local_native', 'nav.safety_arbiter']


def reason(store, ids):
    try:
        comp.compose(store, ids)
        return 'OK', None
    except comp.ComposerError as error:
        return error.code, error.detail


class ComposerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = comp.load(MDIR)

    def test_goal_layer_required_rejects_planner_without_capability(self):
        """FAR 不声明目标层选择：需要指定目标层的任务必须被 Assembly 拒绝。

        R3-02：栈里补上真实局部执行组件 local_native——3D 组合缺它本身就是非法组合
        （FAR 产出 waypoint_stream 无人消费会被 E_COMP_REFERENCE_UNSERVED 先拦），
        补全后本用例只考察目标层选择能力这一件事。
        """
        fstore = comp.load(HERE.parent / 'framework' / 'fixtures' / 'manifests')
        ids = ['nav.fw.sensors', 'nav.fw.faster_lio', 'nav.fw.map3d',
               'nav.fw.global_far', 'nav.fw.local_native']
        with self.assertRaises(comp.ComposerError) as ctx:
            comp.compose(fstore, ids, require_goal_layer=True)
        self.assertEqual(ctx.exception.code, 'E_COMP_GOAL_LAYER')
        result = comp.compose(fstore, ids)
        self.assertTrue(any(item['check'] == 'goal_layer_selection'
                            and item['component'] == 'nav.fw.global_far'
                            and item['declared'] is False
                            for item in result['compatibility']))

    def test_goal_layer_required_accepts_support_planner(self):
        """Support（global3d）声明 goal_layer_selection=true，可承担指定目标层任务。"""
        fstore = comp.load(HERE.parent / 'framework' / 'fixtures' / 'manifests')
        ids = ['nav.fw.sensors', 'nav.fw.faster_lio', 'nav.fw.map3d',
               'nav.fw.global3d', 'nav.fw.local_native']
        result = comp.compose(fstore, ids, require_goal_layer=True)
        self.assertTrue(any(item['check'] == 'goal_layer_selection'
                            and item['component'] == 'nav.fw.global3d'
                            and item['declared'] is True
                            for item in result['compatibility']))

    # -- 参考分型（R3-02）：Route / WaypointStream / Trajectory 供需 --

    def _fixture_store(self):
        return comp.load(HERE.parent / 'framework' / 'fixtures' / 'manifests')

    def test_reference_route_served_by_local_native(self):
        """Support 真实生产者（global3d_topic）产 v9.route/1，被 local_native 声明消费。"""
        store = self._fixture_store()
        ids = ['nav.fw.sensors', 'nav.fw.faster_lio', 'nav.fw.map3d',
               'nav.fw.global3d_topic', 'nav.fw.local_native']
        result = comp.compose(store, ids, require_goal_layer=True)
        item = next(i for i in result['compatibility'] if i['check'] == 'reference_types')
        self.assertEqual(item['produced'], {'v9.route/1': ['nav.fw.global3d_topic']})
        self.assertIn('v9.route/1', item['consumed'])
        self.assertNotIn('v9.route/1', item['unproduced'])

    def test_reference_stream_unserved_rejected(self):
        """FAR 产滚动航点流，但组合内没有接得住它的执行组件 ⇒ Assembly 拒绝。

        这条是能力边界裁决的装配落点：流不能冒充完整路线，也不能被"取一个位姿顶上"。
        """
        store = self._fixture_store()
        ids = ['nav.fw.sensors', 'nav.fw.faster_lio', 'nav.fw.map3d',
               'nav.fw.global_far', 'nav.fw.local3d']
        with self.assertRaises(comp.ComposerError) as ctx:
            comp.compose(store, ids)
        self.assertEqual(ctx.exception.code, 'E_COMP_REFERENCE_UNSERVED')
        self.assertIn('v9.waypoint_stream/1', ctx.exception.detail)
        self.assertIn('nav.fw.global_far', ctx.exception.detail)

    def test_reference_types_present_on_3d_stack(self):
        """3D 在册栈声明 v9.route/1 产出与消费，装配报告显式列出。"""
        result = comp.compose(self.store, STACK)
        item = next(i for i in result['compatibility'] if i['check'] == 'reference_types')
        self.assertEqual(item['produced'], {'v9.route/1': ['nav.fw.global3d_topic']})
        self.assertIn('v9.route/1', item['consumed'])

    def test_positive_real_stack(self):
        result = comp.compose(self.store, STACK)
        self.assertTrue(result['ok'])
        self.assertEqual(len(result['components']), 6)
        self.assertIn('nav.fw.local_native', result['declared_only'])
        self.assertEqual(result['command_topics']['/cmd_vel'], 'nav.safety_arbiter')
        self.assertIn('/nav/local/cmd_vel_3d', result['command_topics'])

    def test_unknown_id(self):
        code, detail = reason(self.store, ['nav.no.such'])
        self.assertEqual(code, 'E_COMP_UNKNOWN_ID')

    def test_empty_selection(self):
        code, _ = reason(self.store, [])
        self.assertEqual(code, 'E_COMP_EMPTY')

    def test_duplicate_role_real(self):
        code, detail = reason(self.store, STACK + ['nav.global_localization.hdl'])
        self.assertEqual(code, 'E_COMP_DUP_ROLE')
        self.assertIn('global_localization', detail)

    def test_missing_role(self):
        code, detail = reason(self.store, ['nav.safety_arbiter'])
        self.assertEqual(code, 'E_COMP_MISSING_ROLE')
        self.assertIn('controller', detail)
        code, detail = reason(self.store, ['nav.safety_arbiter', 'nav.fw.map_file'])
        self.assertEqual(code, 'E_COMP_MISSING_ROLE')
        self.assertIn('odometry', detail)

    def test_role_cycle_defensive(self):
        original = dict(comp.ROLE_DEPS)
        try:
            comp.ROLE_DEPS['odometry'] = {'controller'}
            comp.ROLE_DEPS['controller'] = {'odometry'}  # 闭环：odometry→controller→odometry
            code, detail = reason(self.store, STACK)
            self.assertEqual(code, 'E_COMP_TF_CYCLE')
            self.assertIn('->', detail)
        finally:
            comp.ROLE_DEPS = original

    def _mutated(self, mutate):
        """复制 12 manifest 到临时目录逐件变异，返回新 store。"""
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        for f in MDIR.glob('manifest_*.json'):
            data = json.loads(f.read_text())
            mutate(data)
            (Path(tmp) / f.name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
        return comp.load(tmp)

    def test_tf_dup_child(self):
        def mutate(d):
            if d['id'] == 'nav.fw.map_file':
                d['ownership']['tf_edges'] = [{'parent': 'map', 'child': 'odom'}]
            if d['id'] == 'nav.fw.local_native':
                d['ownership']['tf_edges'] = [{'parent': 'world', 'child': 'odom'}]
        code, detail = reason(self._mutated(mutate), STACK)
        self.assertEqual(code, 'E_COMP_TF_DUP')
        self.assertIn('odom', detail)

    def test_tf_cycle(self):
        def mutate(d):
            if d['id'] == 'nav.fw.map_file':
                d['ownership']['tf_edges'] = [{'parent': 'odom', 'child': 'map'}]
            if d['id'] == 'nav.fw.local_native':
                d['ownership']['tf_edges'] = [{'parent': 'map', 'child': 'odom'}]
        code, detail = reason(self._mutated(mutate), STACK)
        self.assertEqual(code, 'E_COMP_TF_CYCLE')

    def test_command_topic_dup(self):
        def mutate(d):
            if d['id'] == 'nav.fw.map_file':
                d['ownership']['command_topics'] = ['/nav/local/cmd_vel_3d']
        code, detail = reason(self._mutated(mutate), STACK)
        self.assertEqual(code, 'E_COMP_CMD_DUP')
        self.assertIn('/nav/local/cmd_vel_3d', detail)

    def test_advice_and_arbiter_distinct(self):
        """局部命令与 safety 仲裁 /cmd_vel 分层——组合层的单写者边界。"""
        result = comp.compose(self.store, STACK)
        writers = set(result['command_topics'])
        self.assertIn('/cmd_vel', writers)
        self.assertIn('/nav/local/cmd_vel_3d', writers)

    # -- 流程3 兼容比对 --

    def test_compat_report_positive(self):
        result = comp.compose(self.store, STACK)
        checks = {item['check'] for item in result['compatibility']}
        self.assertIn('map_supply', checks)
        self.assertIn('kinematics_pair', checks)
        supply = next(i for i in result['compatibility'] if i['check'] == 'map_supply')
        self.assertEqual(supply['component'], 'nav.fw.global3d_topic')
        self.assertIn('nav.fw.map_file', supply['providers'])
        pair = next(i for i in result['compatibility'] if i['check'] == 'kinematics_pair')
        self.assertEqual(pair['pair'], ['quadruped_kinematic', 'quadruped_kinematic'])
        self.assertEqual(result['adapters'], [])

    def test_map_supply_negative(self):
        """3D 组合要求 support_map/v1；若把 local_native 端口改问 occupancy_grid 且无生产者则拒绝。"""
        def mutate(d):
            if d['id'] == 'nav.fw.local_native':
                d['dimensions'] = 2
                for port in d['ports']['inputs'] + d['ports']['outputs']:
                    if port.get('schema') == 'support_map/v1':
                        port['schema'] = 'occupancy_grid/v1'
        code, detail = reason(self._mutated(mutate), STACK)
        self.assertEqual(code, 'E_COMP_MAP_SUPPLY')
        self.assertIn('occupancy_grid/v1', detail)

    def test_kinematics_not_applicable_motion_role(self):
        def mutate(d):
            if d['id'] == 'nav.fw.local_native':
                d['capability']['kinematics'] = 'not_applicable'
        code, detail = reason(self._mutated(mutate), STACK)
        self.assertEqual(code, 'E_COMP_KINEMATICS')

    def test_kinematics_pairing_negative(self):
        """differential 规划 × holonomic 控制＝错配（同件双子角色不再构造；用临时额外控制器）。"""
        import tempfile
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        for f in MDIR.glob('manifest_*.json'):
            data = json.loads(f.read_text())
            if data['id'] == 'nav.fw.local_native':
                data['roles'] = ['local_planner']
                data['capability']['kinematics'] = 'differential'
            (Path(tmp) / f.name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
        controller = json.loads((MDIR / 'manifest_carrier.json').read_text())
        controller.update({'id': 'nav.test.controller', 'roles': ['controller'],
                           'dimensions': 3, 'evidence': {'level': 'declared', 'reports': []},
                           'capability': dict(controller['capability'], kinematics='holonomic'),
                           'ports': {'inputs': [], 'outputs': []}, 'ownership': {
                               'tf_edges': [], 'command_topics': ['/test/cmd'], 'namespace': '/',
                               'stop': 'process_group_signal'}})
        (Path(tmp) / 'manifest_test_controller.json').write_text(
            json.dumps(controller, ensure_ascii=False, indent=2) + '\n')
        store = comp.load(tmp)
        code, detail = reason(store, STACK + ['nav.test.controller'])
        self.assertEqual(code, 'E_COMP_KINEMATICS')
        self.assertIn('错配', detail)

    # -- 流程6 锁文件 --

    def test_lock_deterministic_and_annotated(self):
        import hashlib
        first = comp.lock(self.store, STACK)
        second = comp.lock(self.store, list(reversed(STACK)))  # 选择序不得影响锁
        self.assertEqual(first, second)
        noisy = comp.lock(self.store, STACK + ['nav.fw.local_native'])  # 重复选择同理
        self.assertEqual(first['digest'], noisy['digest'])
        self.assertEqual(len(first['digest']), 64)
        payload = {k: v for k, v in first.items() if k != 'digest'}
        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
        self.assertEqual(first['digest'], hashlib.sha256(canonical.encode()).hexdigest())
        manifests = first['manifests']
        self.assertTrue(manifests['nav.fw.local_native']['declared_only'] is True)
        self.assertEqual(manifests['nav.fw.local_native']['sha256'],
                         self.store.get('nav.fw.local_native')['sha256'])

    def test_cli_lock_and_reject(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'lock.json'
            result = subprocess.run([sys.executable, '-B', str(HERE.parent / 'src/nav_platform/assembly/composer.py'),
                                     str(MDIR), '--select', ','.join(STACK), '--lock', str(out)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0)
            verdict = json.loads(result.stdout)
            self.assertEqual(verdict['ok'], True)
            self.assertIn('nav.fw.local_native', verdict['declared_only'])
            saved = json.loads(out.read_text())
            self.assertEqual(saved['digest'], verdict['digest'])
            self.assertEqual(saved['lock_version'], 1)

            result = subprocess.run([sys.executable, '-B', str(HERE.parent / 'src/nav_platform/assembly/composer.py'),
                                     str(MDIR), '--select',
                                     'nav.global_localization,nav.global_localization.hdl',
                                     '--lock', str(Path(tmp) / 'no.json')],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 5)  # 拒绝报告（重复角色）
            self.assertFalse((Path(tmp) / 'no.json').exists())

    def test_cli(self):
        def run(*args):
            result = subprocess.run([sys.executable, '-B', str(HERE.parent / 'src/nav_platform/assembly/composer.py'), *args],
                                    capture_output=True, text=True)
            return result.returncode, json.loads(result.stdout) if result.stdout.strip() else None

        rc, out = run(str(MDIR), '--select', ','.join(STACK))
        self.assertEqual(rc, 0)
        self.assertEqual(out['ok'], True)
        self.assertEqual(out['command_topics']['/cmd_vel'], 'nav.safety_arbiter')

        rc, out = run(str(MDIR), '--select', 'nav.safety_arbiter')
        self.assertEqual(rc, 5)
        self.assertEqual(out['reason'], 'E_COMP_MISSING_ROLE')

        rc, _ = run(str(MDIR))
        self.assertEqual(rc, 9)


if __name__ == '__main__':
    unittest.main(verbosity=2)
