import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))

from verification import catalog, cli, evaluator, runner  # noqa: E402
from verification import criteria as criteria_mod  # noqa: E402
from verification import spec as spec_mod  # noqa: E402
from verification.models import RunRecord, Suite  # noqa: E402


def record(suite_id, status, rc=0, known_red=False):
    return RunRecord(suite_id=suite_id, command=(), cwd='.', rc=rc,
                     expected_rc=0, status=status, known_red=known_red)


class CatalogTest(unittest.TestCase):
    def test_twelve_plans(self):
        main = catalog.main_plans()
        sub = [p for p in catalog.PLANS if p.subplan]
        self.assertEqual(len(main), 7)
        self.assertEqual(len(sub), 5)
        self.assertEqual(len(catalog.PLANS), 12)

    def test_suite_ids_unique(self):
        ids = [s.suite_id for s in catalog.SUITES]
        self.assertEqual(len(ids), len(set(ids)))
        # 计数是编目快照：R2-02 由 49→57 时未同步（HEAD 即红），R2-03 补 3 项到 60，
        # 2026-12-22 退役 FAR 后移除 global.far，补到 61。
        # 加套件必须同时改这里和 PLANS，否则 test_every_suite_in_exactly_one_plan 也会红。
        self.assertEqual(len(ids), 61)

    def test_known_reds_are_registered(self):
        reds = {s.suite_id for s in catalog.SUITES if s.known_red}
        self.assertEqual(reds, {
            'local.execution_known_red', 'local.pose_mux'})

    def test_repo_root_survives_shallow_install(self):
        self.assertEqual(catalog._find_repo_root(), catalog.REPO_ROOT)
        self.assertEqual(
            catalog._find_repo_root(
                start='/tmp/site/verification/catalog.py', cwd=str(PKG)),
            catalog.REPO_ROOT)
        self.assertEqual(
            catalog._find_repo_root(
                start='/tmp/site/verification/catalog.py', cwd='/tmp'),
            Path('/tmp'))

    def test_container_suites_are_declared(self):
        container = {s.suite_id for s in catalog.SUITES
                     if s.environment == 'container'}
        self.assertIn('localization.node_contract', container)
        self.assertIn('integration.gate_chain', container)

    def test_plan_refs_resolve_and_match_plan(self):
        for plan in catalog.PLANS:
            self.assertTrue(plan.suite_ids, plan.plan_id)
            for sid in plan.suite_ids:
                self.assertIn(sid, catalog.SUITE_BY_ID)
                self.assertEqual(catalog.SUITE_BY_ID[sid].plan, plan.plan_id)

    def test_every_suite_in_exactly_one_plan(self):
        owned = [sid for p in catalog.PLANS for sid in p.suite_ids]
        self.assertEqual(sorted(owned), sorted(catalog.SUITE_BY_ID))

    def test_quick_excludes_known_red_and_non_host(self):
        quick = catalog.select_suites('local_planning', quick=True)
        ids = {s.suite_id for s in quick}
        self.assertNotIn('local.execution_known_red', ids)
        self.assertTrue(all(s.environment == 'host' for s in quick))
        full = catalog.select_suites('local_planning')
        self.assertIn('local.execution_known_red', {s.suite_id for s in full})

    def test_only_cross_plan_rejected(self):
        with self.assertRaises(KeyError):
            catalog.select_suites('mapping', only=('safety.framework',))
        with self.assertRaises(KeyError):
            catalog.select_suites('mapping', only=('no.such.suite',))


class SpecTest(unittest.TestCase):
    def test_scenarios_enumerable(self):
        ids = {s.scenario_id for s in catalog.SCENARIOS}
        self.assertEqual(ids, {'host_quick', 'host_full', 'explicit',
                               'container_quick', 'container_full',
                               'install_quick', 'install_full',
                               'install_explicit'})

    def test_quick_spec_excludes_known_red_and_container(self):
        spec = spec_mod.build_run_spec('local_planning', quick=True)
        self.assertNotIn('local.execution_known_red', spec.suite_ids)
        self.assertNotIn('local.pose_mux', spec.suite_ids)
        self.assertEqual(len(spec.suite_ids), 4)
        self.assertTrue(spec.spec_id.startswith('local_planning:host_quick:'))

    def test_full_spec_keeps_known_red(self):
        spec = spec_mod.build_run_spec('local_planning')
        self.assertIn('local.execution_known_red', spec.suite_ids)
        self.assertIn('local.pose_mux', spec.suite_ids)
        self.assertEqual(len(spec.criteria_ids), len(spec.suite_ids))

    def test_explicit_spec(self):
        spec = spec_mod.build_run_spec(
            'mapping', only=('mapping.map_service',))
        self.assertEqual(spec.scenario_id, 'explicit')
        self.assertEqual(spec.suite_ids, ('mapping.map_service',))

    def test_criteria_domain_and_red(self):
        pose = criteria_mod.criteria_for(
            catalog.SUITE_BY_ID['local.pose_mux'])
        self.assertTrue(pose.known_red)
        self.assertEqual(pose.expected_rc, 1)
        self.assertEqual(pose.evidence_domain, 'E0')
        node = criteria_mod.criteria_for(
            catalog.SUITE_BY_ID['localization.node_contract'])
        self.assertEqual(node.evidence_domain, 'E1')

    def test_evaluate_spec_uses_spec_expected(self):
        spec = spec_mod.build_run_spec(
            'mapping', only=('mapping.map_service',))
        verdict = evaluator.evaluate_spec(
            spec, [record('mapping.map_service', 'PASS')])
        self.assertEqual(verdict['verdict'], 'PASS')
        self.assertEqual(verdict['spec_id'], spec.spec_id)


class EvaluatorTest(unittest.TestCase):
    def test_pass(self):
        verdict = evaluator.evaluate(['a', 'b'],
                                     [record('a', 'PASS'), record('b', 'PASS')])
        self.assertEqual(verdict['verdict'], 'PASS')
        self.assertEqual(verdict['exit_code'], 0)

    def test_empty_is_invalid(self):
        verdict = evaluator.evaluate([], [])
        self.assertEqual(verdict['verdict'], 'INVALID')
        self.assertEqual(verdict['exit_code'], 9)

    def test_missing_is_fail(self):
        verdict = evaluator.evaluate(['a', 'b'], [record('a', 'PASS')])
        self.assertEqual(verdict['verdict'], 'FAIL')
        self.assertEqual(verdict['missing'], ['b'])

    def test_extra_is_fail(self):
        verdict = evaluator.evaluate(['a'],
                                     [record('a', 'PASS'), record('b', 'PASS')])
        self.assertEqual(verdict['verdict'], 'FAIL')
        self.assertEqual(verdict['extra'], ['b'])

    def test_duplicate_is_fail(self):
        verdict = evaluator.evaluate(['a'],
                                     [record('a', 'PASS'), record('a', 'PASS')])
        self.assertEqual(verdict['verdict'], 'FAIL')
        self.assertEqual(verdict['duplicates'], ['a'])

    def test_prior_fail_later_success_is_fail(self):
        verdict = evaluator.evaluate(
            ['a'], [record('a', 'FAIL', rc=1), record('a', 'PASS')])
        self.assertEqual(verdict['verdict'], 'FAIL')

    def test_known_red_is_fail_not_pass(self):
        verdict = evaluator.evaluate(
            ['a'], [record('a', 'FAIL', rc=1, known_red=True)])
        self.assertEqual(verdict['verdict'], 'FAIL')
        self.assertEqual(verdict['known_red'], ['a'])

    def test_not_run_is_invalid(self):
        verdict = evaluator.evaluate(['a'], [record('a', 'NOT_RUN', rc=None)])
        self.assertEqual(verdict['verdict'], 'INVALID')

    def test_fail_beats_invalid(self):
        verdict = evaluator.evaluate(
            ['a', 'b'],
            [record('a', 'FAIL', rc=1), record('b', 'INVALID', rc=None)])
        self.assertEqual(verdict['verdict'], 'FAIL')


class RunnerTest(unittest.TestCase):
    def _suite(self, code, environment='host', not_run_reason=None,
               known_red=False, expected_rc=0):
        return Suite('fake.case', 'mapping', '.',
                     ('python3', '-c', 'import sys; sys.exit(%d)' % code),
                     environment=environment, expected_rc=expected_rc,
                     known_red=known_red, not_run_reason=not_run_reason)

    def test_pass_rc(self):
        rec = runner.run_suite(self._suite(0))
        self.assertEqual(rec.status, 'PASS')
        self.assertEqual(rec.rc, 0)

    def test_fail_rc(self):
        rec = runner.run_suite(self._suite(1))
        self.assertEqual(rec.status, 'FAIL')
        self.assertIn('rc=1 expected 0', rec.reason)

    def test_known_red_expected_rc1_records_fail(self):
        rec = runner.run_suite(self._suite(1, known_red=True, expected_rc=1))
        self.assertEqual(rec.status, 'FAIL')
        self.assertTrue(rec.known_red)

    def test_container_not_run(self):
        rec = runner.run_suite(self._suite(0, environment='container',
                                           not_run_reason='needs ROS'))
        self.assertEqual(rec.status, 'NOT_RUN')
        self.assertIsNone(rec.rc)
        self.assertEqual(rec.reason, 'needs ROS')

    def test_missing_command_not_run(self):
        suite = Suite('fake.empty', 'mapping', '.', (),
                      environment='none', not_run_reason='pending')
        rec = runner.run_suite(suite)
        self.assertEqual(rec.status, 'NOT_RUN')


class CliTest(unittest.TestCase):
    def _run(self, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                rc = cli.main(argv)
            except SystemExit as exc:
                rc = int(exc.code)
        return rc, out.getvalue()

    def test_catalog_json(self):
        rc, out = self._run(['catalog'])
        self.assertEqual(rc, 0)
        doc = json.loads(out)
        self.assertEqual(len(doc['plans']), 12)
        self.assertEqual(sum(1 for p in doc['plans'] if not p['subplan']), 7)

    def test_plan_lists_suites(self):
        rc, out = self._run(['plan', 'localization', '--quick'])
        self.assertEqual(rc, 0)
        doc = json.loads(out)
        self.assertTrue(doc['suites'])
        self.assertTrue(all(s['environment'] == 'host' for s in doc['suites']))

    def test_unknown_plan_is_usage_error(self):
        rc, _ = self._run(['run', 'no_such_plan'])
        self.assertEqual(rc, 2)

    def test_run_unknown_suite_is_two(self):
        rc, out = self._run(['run', 'mapping', '--only', 'no.such'])
        self.assertEqual(rc, 2)
        self.assertEqual(json.loads(out)['exit_code'], 2)


if __name__ == '__main__':
    unittest.main()
