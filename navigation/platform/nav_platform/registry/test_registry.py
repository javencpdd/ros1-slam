"""V8-04 注册表测试：加载/校验/检索/证据分离，负例 fail-closed 且理由码可归因。

负例不只看「被拒」，还要求理由码一致；加载顺序确定性（按文件名字典序）也被锁定，
组合层不得静默跳件。
"""
import hashlib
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
from nav_platform.assembly import registry as reg  # noqa: E402

FIX = HERE / 'fixtures'
POS_IDS = ['nav.controller.teb_adapter', 'nav.map_server.occupancy', 'nav.support_graph.astar']


def reason(fn):
    try:
        fn()
    except reg.RegistryError as error:
        return error.code, error.detail
    return 'OK', ''


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.r = reg.Registry().load_dir(FIX)

    def test_load_positive(self):
        self.assertEqual([e['id'] for e in self.r.all()], POS_IDS)
        for entry in self.r.all():
            self.assertEqual(len(entry['sha256']), 64)
            self.assertTrue(entry['roles'] and entry['version'])

    def test_get_and_missing(self):
        self.assertEqual(self.r.get('nav.map_server.occupancy')['roles'], ['map_server'])
        self.assertIsNone(self.r.get('nav.no.such'))

    def test_by_role(self):
        self.assertEqual([e['id'] for e in self.r.by_role('map_server')], ['nav.map_server.occupancy'])
        self.assertEqual([e['id'] for e in self.r.by_role('global_planner')], ['nav.support_graph.astar'])
        self.assertEqual(self.r.by_role('evaluator'), [])

    def test_by_tag(self):
        self.assertEqual([e['id'] for e in self.r.by_tag('indoor')],
                         ['nav.controller.teb_adapter', 'nav.map_server.occupancy'])
        self.assertEqual([e['id'] for e in self.r.by_tag('multilevel')], ['nav.support_graph.astar'])
        self.assertEqual(self.r.by_tag('gpu_required'), [])

    def test_evidence_separation(self):
        sep = self.r.evidence_separation()
        self.assertEqual(sep['declared'], ['nav.controller.teb_adapter', 'nav.map_server.occupancy'])
        self.assertEqual(sep['tested'], ['nav.support_graph.astar'])
        tested = self.r.get('nav.support_graph.astar')['evidence']
        self.assertEqual(tested['level'], 'contract_tested')
        self.assertEqual(tested['reports'], ['contracts/test_contracts.py'])
        self.assertTrue(self.r.get('nav.map_server.occupancy')['evidence']['claimed_only'])

    def test_invalid_manifest_surfaces_contract_reason(self):
        code, detail = reason(lambda: reg.Registry().load_file(FIX / 'invalid' / 'manifest_stop.json'))
        self.assertEqual(code, 'E_REG_INVALID')
        self.assertIn('E_MANIFEST_STOP', detail)

    def test_duplicate_id(self):
        r = reg.Registry()
        r.load_file(FIX / 'invalid' / 'manifest_dup_a.json')
        code, detail = reason(lambda: r.load_file(FIX / 'invalid' / 'manifest_dup_b.json'))
        self.assertEqual(code, 'E_REG_DUP_ID')
        self.assertIn('manifest_dup_a.json', detail)

    def test_not_json(self):
        code, _ = reason(lambda: reg.Registry().load_file(FIX / 'invalid' / 'not_json.json'))
        self.assertEqual(code, 'E_INPUT_JSON')

    def test_array_json(self):
        code, detail = reason(lambda: reg.Registry().load_file(FIX / 'invalid' / 'array.json'))
        self.assertEqual(code, 'E_REG_INVALID')
        self.assertIn('E_SCHEMA_TYPE', detail)

    def test_fail_closed_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(FIX / 'manifest_map_server_2d.json', tmp)
            shutil.copy(FIX / 'invalid' / 'manifest_stop.json', tmp)
            code, detail = reason(lambda: reg.Registry().load_dir(tmp))
            self.assertEqual(code, 'E_REG_INVALID')
            self.assertIn('manifest_stop.json', detail)

    def test_empty_and_missing_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _ = reason(lambda: reg.Registry().load_dir(tmp))
            self.assertEqual(code, 'E_REG_NO_MANIFESTS')
        code, _ = reason(lambda: reg.Registry().load_dir('/no/such/dir'))
        self.assertEqual(code, 'E_INPUT_MISSING')

    def test_provenance_sidecar(self):
        r = reg.Registry().load_dir(FIX)
        r.load_provenance(FIX / 'provenance.json')
        self.assertEqual(sorted(r.provenance), POS_IDS)
        self.assertEqual(r.unprovenanced(), [])
        entry = r.provenance['nav.support_graph.astar']
        self.assertEqual(sorted(entry), ['build_entry', 'license', 'source'])

    def test_provenance_unknown_id(self):
        r = reg.Registry().load_dir(FIX)
        code, detail = reason(lambda: r.load_provenance(FIX / 'invalid' / 'provenance_unknown.json'))
        self.assertEqual(code, 'E_PROV_UNKNOWN_ID')
        self.assertIn('nav.no.such', detail)

    def test_provenance_blank_field(self):
        r = reg.Registry().load_dir(FIX)
        code, detail = reason(lambda: r.load_provenance(FIX / 'invalid' / 'provenance_blank.json'))
        self.assertEqual(code, 'E_PROV_INVALID_FIELD')
        self.assertIn('source', detail)

    def test_provenance_bad_json_and_missing(self):
        r = reg.Registry().load_dir(FIX)
        code, _ = reason(lambda: r.load_provenance(FIX / 'invalid' / 'provenance_not_json.json'))
        self.assertEqual(code, 'E_INPUT_JSON')
        code, _ = reason(lambda: r.load_provenance(FIX / 'no' / 'such.json'))
        self.assertEqual(code, 'E_INPUT_MISSING')

    def test_core_data_shape(self):
        """真实溯源数据件（R616 核心格）内部一致性：id 唯一、三字段非空白。

        该件待 manifest 化后才能经 load_provenance 挂载（引用未注册 id 会 fail-closed），
        本测试只做数据面校验。
        """
        data = json.loads((HERE / 'data' / 'provenance_core.json').read_text())
        self.assertEqual(len(data), len(set(data)))
        self.assertGreaterEqual(len(data), 12)
        for component_id, record in data.items():
            self.assertTrue(component_id.startswith('nav.'), component_id)
            for field in reg.Registry.PROVENANCE_FIELDS:
                self.assertIsInstance(record[field], str, '%s.%s' % (component_id, field))
                self.assertTrue(record[field].strip(), '%s.%s 空白' % (component_id, field))

    def test_cli_provenance(self):
        def run(*args):
            result = subprocess.run([sys.executable, '-B', str(HERE.parent / 'src/nav_platform/assembly/registry.py'), *args],
                                    capture_output=True, text=True)
            return result.returncode, json.loads(result.stdout) if result.stdout.strip() else None

        rc, out = run(str(FIX), '--provenance', str(FIX / 'provenance.json'))
        self.assertEqual(rc, 0)
        self.assertEqual(out['provenance_count'], 3)
        self.assertEqual(out['unprovenanced'], [])

        rc, out = run(str(FIX), '--provenance', str(FIX / 'invalid' / 'provenance_unknown.json'))
        self.assertEqual(rc, 5)
        self.assertEqual(out['reason'], 'E_PROV_UNKNOWN_ID')

        rc, out = run(str(FIX), '--provenance', str(HERE / 'data' / 'provenance_core.json'))
        self.assertEqual(rc, 5)
        self.assertEqual(out['reason'], 'E_PROV_UNKNOWN_ID')  # 核心 manifest 未落地前 fail-closed

    def test_core_manifests_with_provenance(self):
        """核心格 13 份真实 manifest 全部过契约校验，provenance 全量挂载零缺口。

        2026-11-22：`nav.representation.costmap_layers` 随 lite3_costmap_layers 整包退役
        （移入 archive/2026-11-22_lite3_costmap_layers，真人裁定甲2）⇒ 清单与来源表同步删，
        总数 14→13、tested 2→1；declared 仍是 12（被删的那份原属 tested，不在 declared 里）。
        """
        r = reg.Registry().load_dir(HERE / 'data' / 'manifests')
        r.load_provenance(HERE / 'data' / 'provenance_core.json')
        self.assertEqual(len(r.entries), 13)
        self.assertEqual(len(r.provenance), 13)
        self.assertEqual(r.unprovenanced(), [])
        sep = r.evidence_separation()
        self.assertEqual(sep['tested'], ['nav.local_planner.scan_planner'])
        self.assertEqual(len(sep['declared']), 12)
        self.assertEqual(sorted(e['id'] for e in r.by_role('controller')),
                         ['nav.controller.dwa_adapter', 'nav.controller.teb_adapter'])
        scan = r.get('nav.local_planner.scan_planner')
        self.assertEqual(scan['io']['map_schema'], 'not_applicable')
        self.assertTrue(scan['evidence']['reports'])

    def test_cli(self):
        def run(*args):
            result = subprocess.run([sys.executable, '-B', str(HERE.parent / 'src/nav_platform/assembly/registry.py'), *args],
                                    capture_output=True, text=True)
            return result.returncode, json.loads(result.stdout) if result.stdout.strip() else None

        rc, out = run(str(FIX))
        self.assertEqual(rc, 0)
        self.assertEqual(out['count'], 3)
        self.assertEqual(out['evidence']['tested'], ['nav.support_graph.astar'])

        rc, out = run(str(FIX), '--tag', 'indoor')
        self.assertEqual(rc, 0)
        self.assertEqual(out['matches'], ['nav.controller.teb_adapter', 'nav.map_server.occupancy'])

        rc, out = run(str(FIX), '--id', 'nav.support_graph.astar')
        self.assertEqual(rc, 0)
        self.assertEqual(out['matches'], ['nav.support_graph.astar'])

        # invalid/ 目录内按文件名字典序：manifest_dup_a < manifest_dup_b < manifest_stop，
        # 故先触发重复 id（加载顺序确定性被本断言一并锁定）。
        rc, out = run(str(FIX / 'invalid'))
        self.assertEqual(rc, 5)
        self.assertEqual(out['reason'], 'E_REG_DUP_ID')

        rc, _ = run()
        self.assertEqual(rc, 9)

    def test_twin_fixtures_match_contracts_source(self):
        """三件正例夹具在 registry/fixtures 与 contracts/fixtures 各存一份。

        两处服务于不同层的测试：本目录是 registry 层的工作目录（load_dir 断言恰好
        3 个 id，invalid/ 负例也在其下），contracts/fixtures 是契约校验的样本集
        （另有 50+ 个 neg_* 负例，不能与它合并成同一个 load_dir 目标）。因此物理
        上只能各存一份，但内容必须逐字节一致——否则改一边忘另一边，两份各自测试
        都绿，而"同一组件两份声明"已经分裂。
        本断言把隐性重复变成显式约束：任一边单独改动即红。
        2026-11-17 实测：三对 md5 曾完全相同，说明当前是纯副本。
        """
        other = HERE.parent / 'contracts' / 'fixtures'
        for name in ('manifest_controller_2d.json',
                     'manifest_map_server_2d.json',
                     'manifest_support_planner.json'):
            with self.subTest(name=name):
                mine = hashlib.sha256((FIX / name).read_bytes()).hexdigest()
                theirs = hashlib.sha256((other / name).read_bytes()).hexdigest()
                self.assertEqual(
                    mine, theirs,
                    f'{name} 已在 registry/fixtures 与 contracts/fixtures 之间漂移')


    def test_cross_catalog_only_shares_carrier_and_versions_agree(self):
        """registry/data 与 framework/fixtures 是两套命名空间不同的组件清单。

        registry 侧（v8.* 领域组件，14 件）是 registry 服务与 CLI 的默认目录
        （runtime.py 的 --directory 默认值即此处），同时被 registry 层测试当夹具用；
        framework 侧（nav.fw.* 装配单元，49 件）是 app_runner 等运行路径读的真源。
        两者不是重复，是不同消费方，所以不能靠改名合并。

        2026-11-17 现读 id 交集只有 nav.fw.carrier 一件——它是唯一的跨界组件，
        也正是此前漂移的那件（registry 侧曾为 schema_version 2、framework 侧为 3）。
        本断言锁两件事：①交集不得自行扩大（新增跨界件必须显式确认并同步版本）；
        ②交集内同一 id 的 schema_version 必须两侧相同。
        """
        def catalog(directory):
            out = {}
            for path in sorted(directory.glob('*.json')):
                raw = json.loads(path.read_text(encoding='utf-8'))
                out[raw['id']] = raw.get('schema_version')
            return out

        rside = catalog(HERE / 'data' / 'manifests')
        fside = catalog(HERE.parent / 'framework' / 'fixtures' / 'manifests')
        shared = set(rside) & set(fside)
        self.assertEqual(shared, {'nav.fw.carrier'},
                         f'跨界组件清单变化，需同步两侧版本：{sorted(shared)}')
        for ident in sorted(shared):
            self.assertEqual(
                rside[ident], fside[ident],
                f'{ident} 两侧 schema_version 不一致：'
                f'registry={rside[ident]} framework={fside[ident]}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
