"""Build a RunSpec from a plan and a scenario selection."""
import hashlib

from .catalog import SCENARIO_BY_ID, get_plan, select_suites
from .criteria import criteria_for
from .models import RunSpec


def build_run_spec(plan_id: str, quick: bool = False,
                  only=(), timeout_s: float = 600.0) -> RunSpec:
    get_plan(plan_id)
    only = tuple(only)
    scenario_id = 'explicit' if only else ('host_quick' if quick else 'host_full')
    suites = select_suites(plan_id, quick=quick, only=only)
    suite_ids = tuple(s.suite_id for s in suites)
    criteria = tuple(criteria_for(s) for s in suites)
    digest = hashlib.sha1(','.join(suite_ids).encode('utf-8')).hexdigest()[:12]
    return RunSpec(
        spec_id='%s:%s:%s' % (plan_id, scenario_id, digest),
        plan_id=plan_id, scenario_id=scenario_id, suite_ids=suite_ids,
        criteria_ids=tuple(c.criteria_id for c in criteria),
        timeout_s=timeout_s)


def scenario_doc(spec: RunSpec) -> dict:
    scenario = SCENARIO_BY_ID[spec.scenario_id]
    return {
        'spec_id': spec.spec_id, 'plan_id': spec.plan_id,
        'scenario_id': spec.scenario_id, 'scenario_title': scenario.title,
        'environment': scenario.environment, 'selection': scenario.selection,
        'suite_ids': list(spec.suite_ids),
        'criteria_ids': list(spec.criteria_ids),
        'timeout_s': spec.timeout_s,
    }
