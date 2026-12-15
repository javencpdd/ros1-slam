"""V8-05 composer 首切片测试：结构检测四族＋正例，负例理由码逐例对账。

正例组合取自 12 份真实 manifest（faster_lio＋lite3＋map_server.apt＋scan_planner＋dwa＋safety）；
负例优先用真实组合（dwa+teb 天然重复角色），TF/命令冲突用临时目录注入。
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
         'nav.map_server.apt', 'nav.local_planner.scan_planner',
         'nav.controller.dwa_adapter', 'nav.safety_arbiter']
# 2026-11-25：`nav.representation.costmap_layers` 已按 b38ec273「整包退役」（源码已删），
# 但它原本承担"供图"角色，直接删会让正例栈失去 map supplier、报 E_COMP_MAP_SUPPLY。
# 故按**语义替换**处理：换成同为供图角色的 `nav.map_server.apt`，栈仍为 6 件，
# 角色覆盖不减（不是靠删断言变绿）。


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

    def test_reference_absent_on_2d_stack(self):
        """纯 2D 栈（旧 nav_msgs/Path 链）没有任何 v9 参考声明 ⇒ 本项校验不介入。"""
        result = comp.compose(self.store, STACK)
        checks = {item['check'] for item in result['compatibility']}
        self.assertNotIn('reference_types', checks)

    def test_positive_real_stack(self):
        result = comp.compose(self.store, STACK)
        self.assertTrue(result['ok'])
        self.assertEqual(len(result['components']), 6)
        self.assertIn('nav.local_planner.scan_planner', result['tested'])
        self.assertIn('nav.controller.dwa_adapter', result['declared_only'])
        self.assertEqual(result['command_topics']['/cmd_vel'], 'nav.safety_arbiter')
        self.assertIn('/cmd_vel_advice/dwa', result['command_topics'])

    def test_unknown_id(self):
        code, detail = reason(self.store, ['nav.no.such'])
        self.assertEqual(code, 'E_COMP_UNKNOWN_ID')

    def test_empty_selection(self):
        code, _ = reason(self.store, [])
        self.assertEqual(code, 'E_COMP_EMPTY')

    def test_duplicate_role_real(self):
        code, detail = reason(self.store, STACK + ['nav.controller.teb_adapter'])
        self.assertEqual(code, 'E_COMP_DUP_ROLE')
        self.assertIn('controller', detail)

    def test_missing_role(self):
        code, detail = reason(self.store, ['nav.controller.dwa_adapter'])
        self.assertEqual(code, 'E_COMP_MISSING_ROLE')
        self.assertIn('local_planner', detail)
        # 2026-11-25：costmap_layers 退役后，这条"缺角色"用例原先靠 representation→odometry
        # 触发；改成同样真实存在依赖的 controller→local_planner（实测 detail 为
        # 「controller 依赖 local_planner（任一），选中集未提供」），断言强度不减。
        code, detail = reason(self.store, ['nav.controller.dwa_adapter', 'nav.map_server.apt'])
        self.assertEqual(code, 'E_COMP_MISSING_ROLE')
        self.assertIn('local_planner', detail)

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
            if d['id'] == 'nav.map_server.apt':
                d['ownership']['tf_edges'] = [{'parent': 'map', 'child': 'odom'}]
            if d['id'] == 'nav.local_planner.scan_planner':
                d['ownership']['tf_edges'] = [{'parent': 'world', 'child': 'odom'}]
        code, detail = reason(self._mutated(mutate), STACK)
        self.assertEqual(code, 'E_COMP_TF_DUP')
        self.assertIn('odom', detail)

    def test_tf_cycle(self):
        def mutate(d):
            if d['id'] == 'nav.map_server.apt':
                d['ownership']['tf_edges'] = [{'parent': 'odom', 'child': 'map'}]
            if d['id'] == 'nav.local_planner.scan_planner':
                d['ownership']['tf_edges'] = [{'parent': 'map', 'child': 'odom'}]
        code, detail = reason(self._mutated(mutate), STACK)
        self.assertEqual(code, 'E_COMP_TF_CYCLE')

    def test_command_topic_dup(self):
        def mutate(d):
            if d['id'] == 'nav.controller.teb_adapter':
                d['roles'] = ['trajectory_validator']  # 避开重复角色，专测命令双写者
                d['ownership']['command_topics'] = [d['ownership']['command_topics'][0]
                                                    .replace('/cmd_vel_advice/teb', '/cmd_vel_advice/dwa')]
        code, detail = reason(self._mutated(mutate), STACK + ['nav.controller.teb_adapter'])
        self.assertEqual(code, 'E_COMP_CMD_DUP')
        self.assertIn('/cmd_vel_advice/dwa', detail)

    def test_advice_and_arbiter_distinct(self):
        """dwa 建议话题与 safety 仲裁 /cmd_vel 分层——22 号差异表的组合层落点。"""
        result = comp.compose(self.store, STACK)
        writers = set(result['command_topics'])
        self.assertIn('/cmd_vel', writers)
        self.assertIn('/cmd_vel_advice/dwa', writers)

    # -- 流程3 兼容比对 --

    def test_compat_report_positive(self):
        result = comp.compose(self.store, STACK)
        checks = {item['check'] for item in result['compatibility']}
        self.assertIn('map_supply', checks)
        self.assertIn('kinematics_pair', checks)
        supply = next(i for i in result['compatibility'] if i['check'] == 'map_supply')
        self.assertEqual(supply['component'], 'nav.controller.dwa_adapter')  # occupancy 供需
        self.assertIn('nav.map_server.apt', supply['providers'])
        pair = next(i for i in result['compatibility'] if i['check'] == 'kinematics_pair')
        self.assertEqual(pair['pair'], ['quadruped_kinematic', 'differential'])  # 实栈配对
        self.assertEqual(result['adapters'], [])

    def test_map_supply_negative(self):
        """occupancy×support 供需错配：scan 改要 support_map/v1（dims 3）后无生产者。

        2026-11-18：manifest 统一到 v3 后没有 `io` 字段（v1 的自带 io 已废），
        v3 的 io 是从 ports 派生的 ⇒ 要改「它要什么地图」必须改端口的 schema，
        再把 dimensions 调到 3（support_map 要求三维）。
        """
        def mutate(d):
            if d['id'] == 'nav.local_planner.scan_planner':
                d['dimensions'] = 3
                d['ports']['inputs'][0]['schema'] = 'support_map/v1'
        code, detail = reason(self._mutated(mutate), STACK)
        self.assertEqual(code, 'E_COMP_MAP_SUPPLY')
        self.assertIn('support_map/v1', detail)

    def test_kinematics_not_applicable_motion_role(self):
        def mutate(d):
            if d['id'] == 'nav.controller.dwa_adapter':
                d['capability']['kinematics'] = 'not_applicable'
        code, detail = reason(self._mutated(mutate), STACK)
        self.assertEqual(code, 'E_COMP_KINEMATICS')

    def test_kinematics_pairing_negative(self):
        """holonomic 规划 × differential 控制＝错配（不在允许配对表）。"""
        def mutate(d):
            if d['id'] == 'nav.local_planner.scan_planner':
                d['capability']['kinematics'] = 'holonomic'
        code, detail = reason(self._mutated(mutate), STACK)
        self.assertEqual(code, 'E_COMP_KINEMATICS')
        self.assertIn('错配', detail)

    # -- 流程6 锁文件 --

    def test_lock_deterministic_and_annotated(self):
        import hashlib
        first = comp.lock(self.store, STACK)
        second = comp.lock(self.store, list(reversed(STACK)))  # 选择序不得影响锁
        self.assertEqual(first, second)
        noisy = comp.lock(self.store, STACK + ['nav.controller.dwa_adapter'])  # 重复选择同理
        self.assertEqual(first['digest'], noisy['digest'])
        self.assertEqual(len(first['digest']), 64)
        payload = {k: v for k, v in first.items() if k != 'digest'}
        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
        self.assertEqual(first['digest'], hashlib.sha256(canonical.encode()).hexdigest())
        manifests = first['manifests']
        self.assertTrue(manifests['nav.local_planner.scan_planner']['declared_only'] is False)
        self.assertEqual(manifests['nav.local_planner.scan_planner']['evidence'], 'contract_tested')
        self.assertTrue(manifests['nav.controller.dwa_adapter']['declared_only'] is True)
        self.assertEqual(manifests['nav.controller.dwa_adapter']['sha256'],
                         self.store.get('nav.controller.dwa_adapter')['sha256'])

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
            self.assertIn('nav.controller.dwa_adapter', verdict['declared_only'])
            saved = json.loads(out.read_text())
            self.assertEqual(saved['digest'], verdict['digest'])
            self.assertEqual(saved['lock_version'], 1)

            result = subprocess.run([sys.executable, '-B', str(HERE.parent / 'src/nav_platform/assembly/composer.py'),
                                     str(MDIR), '--select',
                                     'nav.controller.dwa_adapter,nav.controller.teb_adapter',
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

        rc, out = run(str(MDIR), '--select', 'nav.controller.dwa_adapter')
        self.assertEqual(rc, 5)
        self.assertEqual(out['reason'], 'E_COMP_MISSING_ROLE')

        rc, _ = run(str(MDIR))
        self.assertEqual(rc, 9)


if __name__ == '__main__':
    unittest.main(verbosity=2)
