"""Isolated interface to the optional PCT_planner/CUDA worker."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from pct_planner import PlannerError

ROOT = Path('/opt/pct-native')
REVISION = '35cd73fd82bcd51bc538429294af7646b2a09815'


def run_worker(request, cancel):
    worker = ROOT / 'worker.py'
    if not worker.is_file():
        raise PlannerError('E_PLAN_NATIVE_UNAVAILABLE', 'missing /opt/pct-native/worker.py')
    # CUDA and the native extension use their own ABI, away from ROS Python.
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', OPENBLAS_NUM_THREADS='1',
               CUDA_PATH=str(ROOT / 'python/nvidia/cuda_runtime'))
    libs = sorted((ROOT / 'python/nvidia').glob('*/lib'))
    libs.append(ROOT / 'planner/lib/3rdparty/gtsam-4.1.1/install/lib')
    env['LD_LIBRARY_PATH'] = os.pathsep.join(map(str, libs)) + os.pathsep + env.get('LD_LIBRARY_PATH', '')
    with tempfile.TemporaryDirectory(prefix='pct-') as folder:
        src, dst = Path(folder) / 'input.json', Path(folder) / 'output.json'
        src.write_text(json.dumps(request, allow_nan=False))
        if cancel and cancel():
            raise PlannerError('E_PLAN_CANCELLED', 'cancelled before PCT launch')
        deadline = time.monotonic() + 60.
        with (Path(folder) / 'worker.log').open('w+b') as log:
            process = subprocess.Popen([sys.executable, '-I', '-B', str(worker), str(src), str(dst)],
                                       cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT)
            try:
                while process.poll() is None:
                    if cancel and cancel():
                        raise PlannerError('E_PLAN_CANCELLED', 'PCT worker cancelled')
                    if time.monotonic() > deadline:
                        raise PlannerError('E_PLAN_BUDGET_EXCEEDED', 'PCT worker timeout')
                    time.sleep(.02)
            finally:
                if process.poll() is None:
                    process.kill()
                process.wait()
            if process.returncode or not dst.is_file():
                log.seek(max(0, log.tell() - 800))
                raise PlannerError('E_PLAN_NATIVE', 'PCT worker rc=%d: %s' % (
                    process.returncode, log.read().decode(errors='replace')))
        result = json.loads(dst.read_text())
        if result.get('error'):
            raise PlannerError(result['error'], result['detail'])
        return result


def search(layers, cells, bridges, start, goal, resolution, clearance, budget,
           transition_cost, cancel, neighbors):
    ids = sorted(cells, key=lambda sid: (layers[sid]['z'], sid))
    index = {sid: i for i, sid in enumerate(ids)}

    def encode(node):
        return (index[node[0]], *node[1:])

    request = dict(resolution=resolution, clearance=clearance or 0., budget=budget,
                   start=encode(start), goal=encode(goal), transition_cost=transition_cost,
                   floors=[dict(z=layers[sid]['z'], raw=sorted(layers[sid]['cells']),
                                allowed=sorted(cells[sid])) for sid in ids],
                   bridges=[(encode(a), encode(b)) for a in bridges for b in sorted(bridges[a])])
    try:
        result = run_worker(request, cancel)
        stats = result['diagnostics']
        count = result['expansions']
        if (stats['engine'] != 'native' or stats['upstream'] != REVISION or not stats['device']
                or not all(math.isfinite(stats['cuda_ms'][k]) and stats['cuda_ms'][k] >= 0.
                           for k in ('t_map', 't_trav', 't_simp'))
                or type(count) is not int or not 0 <= count <= budget):
            raise ValueError('wrong PCT worker version, device or search budget')
        chain = []
        for layer, x, y in result['nodes']:
            if (any(type(i) is not int for i in (layer, x, y)) or not 0 <= layer < len(ids)
                    or (x, y) not in cells[ids[layer]]):
                raise ValueError('invalid PCT node')
            node = (ids[layer], x, y)
            if chain and not any(n == node for n, _ in neighbors(chain[-1])):
                raise ValueError('PCT path crosses a forbidden edge')
            chain.append(node)
        if not chain or chain[0] != start or chain[-1] != goal:
            raise ValueError('PCT endpoint mismatch')
        return chain, count, stats, result['proposal']
    except TimeoutError:
        raise
    except (OSError, IndexError, ValueError, KeyError, TypeError, OverflowError) as exc:
        raise PlannerError('E_PLAN_NATIVE', str(exc)) from exc


def optimized_path(proposal, chain, path, resolution):
    """Use GPMP only if every segment stays in the approved A* cells, in order."""
    if not proposal or len({n[0] for n in chain}) != 1:
        return None
    sid = chain[0][0]
    z = path[0][2]
    samples = [path[0]] + [(x, y, z, sid) for x, y in proposal[1:-1]] + [path[-1]]
    if any(not math.isfinite(v) for p in samples for v in p[:2]):
        return None
    # A segment crosses a grid boundary only at x=k*r or y=k*r. Test
    # every resulting interval, including short intersections at corners.
    visited = []
    for a, b in zip(samples, samples[1:]):
        cuts = {0., 1.}
        for axis in (0, 1):
            u, v = a[axis] / resolution, b[axis] / resolution
            if u == v:
                continue
            if abs(u - v) > len(chain) + 1:
                return None
            for i in range(math.floor(min(u, v)) + 1, math.ceil(max(u, v))):
                cuts.add((i - u) / (v - u))
        cuts = sorted(cuts)
        for lo, hi in zip(cuts, cuts[1:]):
            t = (lo + hi) / 2.
            cell = (sid, *(math.floor((a[i] + t * (b[i] - a[i])) / resolution) for i in (0, 1)))
            if not visited or visited[-1] != cell:
                visited.append(cell)
    return samples if visited == chain else None
