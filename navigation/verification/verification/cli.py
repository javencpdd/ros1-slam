"""CLI: catalog | plan | run/verify. Exit 0 PASS, 1 FAIL, 9 INVALID, 2 usage."""
import argparse
import json
import sys
from typing import Any, Dict, List

from .catalog import (PLANS, PLAN_BY_ID, SCENARIOS, SUITE_BY_ID, get_plan,
                      select_suites)
from .evaluator import evaluate_spec
from .runner import run_spec
from .spec import build_run_spec, scenario_doc


def _suite_doc(suite_id: str) -> Dict[str, Any]:
    s = SUITE_BY_ID[suite_id]
    return {
        'id': s.suite_id, 'cwd': s.cwd, 'command': list(s.command),
        'environment': s.environment, 'expected_rc': s.expected_rc,
        'known_red': s.known_red, 'not_run_reason': s.not_run_reason,
    }


def _plan_doc(plan_id: str, quick: bool = False) -> Dict[str, Any]:
    plan = get_plan(plan_id)
    suites = select_suites(plan_id, quick=quick)
    return {
        'plan_id': plan.plan_id, 'title': plan.title,
        'subplan': plan.subplan, 'quick': quick,
        'suites': [_suite_doc(s.suite_id) for s in suites],
    }


def _record_doc(record: Any, verbose: bool) -> Dict[str, Any]:
    doc = {
        'suite_id': record.suite_id, 'status': record.status, 'rc': record.rc,
        'expected_rc': record.expected_rc,
        'duration_s': round(record.duration_s, 3),
        'known_red': record.known_red, 'reason': record.reason,
    }
    if verbose:
        doc['command'] = list(record.command)
        doc['cwd'] = record.cwd
        doc['stdout_tail'] = record.stdout_tail
        doc['stderr_tail'] = record.stderr_tail
    return doc


def _print(doc: Dict[str, Any]) -> None:
    json.dump(doc, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write('\n')


def cmd_catalog(_args: argparse.Namespace) -> int:
    _print({
        'plans': [
            {'plan_id': p.plan_id, 'title': p.title, 'subplan': p.subplan,
             'suite_ids': list(p.suite_ids)} for p in PLANS],
        'scenarios': [
            {'scenario_id': s.scenario_id, 'title': s.title,
             'environment': s.environment, 'selection': s.selection}
            for s in SCENARIOS],
    })
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    _print(_plan_doc(args.plan_id, quick=args.quick))
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    only: List[str] = []
    for chunk in args.only or []:
        only.extend(x.strip() for x in chunk.split(',') if x.strip())
    try:
        plan = get_plan(args.plan_id)
        spec = build_run_spec(args.plan_id, quick=args.quick,
                              only=tuple(only), timeout_s=args.timeout,
                              install_prefix=args.install_prefix)
    except KeyError as exc:
        _print({'verdict': 'INVALID', 'error': str(exc),
                'exit_code': 2})
        return 2
    if spec.install_prefix and args.install_evidence:
        from pathlib import Path
        Path(args.install_evidence).mkdir(parents=True, exist_ok=True)
    records = run_spec(spec, import_dir=args.install_evidence or '')
    verdict = evaluate_spec(spec, records)
    _print({
        'plan_id': plan.plan_id, 'title': plan.title, 'quick': args.quick,
        'run_spec': scenario_doc(spec),
        'install_evidence': args.install_evidence or None,
        'verdict': verdict['verdict'], 'counts': verdict['counts'],
        'reasons': verdict['reasons'], 'missing': verdict['missing'],
        'extra': verdict['extra'], 'duplicates': verdict['duplicates'],
        'failures': verdict['failures'], 'known_red': verdict['known_red'],
        'not_run': verdict['not_run'], 'invalid': verdict['invalid'],
        'records': [_record_doc(r, args.verbose) for r in records],
    })
    return int(verdict['exit_code'])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog='verification')
    sub = parser.add_subparsers(dest='cmd', required=True)

    p_cat = sub.add_parser('catalog')
    p_cat.set_defaults(func=cmd_catalog)

    p_plan = sub.add_parser('plan')
    p_plan.add_argument('plan_id')
    p_plan.add_argument('--quick', action='store_true')
    p_plan.set_defaults(func=cmd_plan)

    for name in ('run', 'verify'):
        p_run = sub.add_parser(name)
        p_run.add_argument('plan_id', choices=sorted(PLAN_BY_ID))
        p_run.add_argument('--quick', action='store_true')
        p_run.add_argument('--only', action='append', default=[],
                           help='suite id(s), comma separated; repeatable')
        p_run.add_argument('--timeout', type=float, default=600.0)
        p_run.add_argument('--verbose', action='store_true')
        p_run.add_argument('--install-prefix', default='',
                           help='run suites against this installed x86_sim tree')
        p_run.add_argument('--install-evidence', default='',
                           help='directory for per-suite install import logs')
        p_run.set_defaults(func=cmd_run)
    return parser


def main(argv: List[str] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except KeyError as exc:
        _print({'verdict': 'INVALID', 'error': str(exc), 'exit_code': 2})
        return 2


if __name__ == '__main__':
    sys.exit(main())
