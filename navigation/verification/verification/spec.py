"""Build a RunSpec from a plan and a scenario selection."""
import hashlib

from .catalog import SCENARIO_BY_ID, get_plan, select_suites
from .criteria import criteria_for
from .models import RunSpec


def build_run_spec(plan_id: str, quick: bool = False,
                  only=(), timeout_s: float = 600.0,
                  install_prefix: str = '') -> RunSpec:
    get_plan(plan_id)
    only = tuple(only)
    install_prefix = str(install_prefix or '')
    selection = 'explicit' if only else ('quick' if quick else 'full')
    if install_prefix:
        scenario_id = 'install_%s' % selection
    elif only:
        scenario_id = 'explicit'
    else:
        env = 'container' if __import__('os').environ.get('V8_VERIFY_CONTAINER') == '1' else 'host'
        scenario_id = '%s_%s' % (env, 'quick' if quick else 'full')
    suites = select_suites(plan_id, quick=quick, only=only)
    suite_ids = tuple(s.suite_id for s in suites)
    criteria = tuple(criteria_for(s) for s in suites)
    digest = hashlib.sha1(','.join(suite_ids).encode('utf-8')).hexdigest()[:12]
    return RunSpec(
        spec_id='%s:%s:%s' % (plan_id, scenario_id, digest),
        plan_id=plan_id, scenario_id=scenario_id, suite_ids=suite_ids,
        criteria_ids=tuple(c.criteria_id for c in criteria),
        timeout_s=timeout_s, install_prefix=install_prefix)


def scenario_doc(spec: RunSpec) -> dict:
    scenario = SCENARIO_BY_ID[spec.scenario_id]
    return {
        'spec_id': spec.spec_id, 'plan_id': spec.plan_id,
        'scenario_id': spec.scenario_id, 'scenario_title': scenario.title,
        'environment': scenario.environment, 'selection': scenario.selection,
        'suite_ids': list(spec.suite_ids),
        'criteria_ids': list(spec.criteria_ids),
        'timeout_s': spec.timeout_s,
        'install_prefix': spec.install_prefix or None,
    }
