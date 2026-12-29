"""Exercise installed PCT on the replay and two_floor grids. Warm up CUDA outside timed trials."""
import json
import os
from pathlib import Path
import sys
import time

prefix = Path(os.environ['NAV_INSTALL_PREFIX'])
sys.path[:0] = [str(prefix / 'lib' / pkg) for pkg in ('global_pct', 'global_planning')]
import pct_planner

root = Path(__file__).resolve().parents[2]
one = json.loads((prefix / 'share/nav_platform/contracts/fixtures/map_single_floor.json').read_text())
two = json.loads((root / 'subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/maps/open.json')
                 .read_text())


def check(label, mapping, a, b, transitions, **kwargs):
    start = time.monotonic()
    result = pct_planner.plan(mapping, a, b, engine='native', **kwargs)
    metrics = result['tomogram']
    if (metrics['engine'] != 'native' or not metrics['device'] or not metrics['cuda_ms']
            or len(result['transitions']) != transitions or tuple(result['path'][-1][:3]) != b
            or tuple(result['path'][0][:3]) != a):
        raise RuntimeError('wrong PCT route or backend: ' + label)
    print(json.dumps(dict(case=label, elapsed_s=round(time.monotonic() - start, 3),
                          transitions=transitions, length_m=result['length'], **metrics)), flush=True)


if __name__ == '__main__':
    check('single', one, (0., 0., 0.), (1.5, 0., 0.), 0)
    upper, other, lower = (-5.1, 1.1, 1.1), (-7.1, 1.1, 1.1), (5., 1., 0.)
    limits = dict(robot_radius_m=.35, robot_height_m=.5, min_clearance_m=.55)
    check('flat', two, upper, other, 0, **limits)
    check('up', two, lower, upper, 11, **limits)
    check('down', two, upper, lower, 11, **limits)
    check('stationary', two, upper, upper, 0, **limits)
    try:
        pct_planner.plan(two, lower, upper, engine='native', budget=1, **limits)
    except pct_planner.PlannerError as error:
        if error.code != 'E_PLAN_BUDGET_EXCEEDED':
            raise
        print(error.code)
    else:
        raise RuntimeError('native PCT ignored expansion limit')
    os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
    try:
        pct_planner.plan(two, upper, other, engine='native', **limits)
    except pct_planner.PlannerError as error:
        if error.code != 'E_PLAN_NATIVE':
            raise
        print('CUDA disabled', error.code)
    else:
        raise RuntimeError('requested native PCT without a CUDA device')
