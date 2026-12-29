"""Private x86 worker for byangw/PCT_planner. No ROS or robot access."""
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / 'python'), str(ROOT / 'tomography/scripts'), str(ROOT / 'planner/lib')]
import cupy as cp
import numpy as np
from tomogram import Tomogram
import a_star  # Register the pybind11 types before loading the planner.
import traj_opt
import ele_planner
from types import SimpleNamespace

REVISION = '35cd73fd82bcd51bc538429294af7646b2a09815'


def reconstruct(request):
    # Use measured/declared cell centres, never fill holes in a support surface.
    # Obstacles are already inflated and excluded in the per-surface masks.
    res = request['resolution']
    floors = request['floors']
    points = np.concatenate([np.column_stack((np.asarray(f['raw'], dtype=np.float64),
                                              np.full(len(f['raw']), f['z'])))
                             for f in floors if f['raw']])
    lo = points[:, :2].min(0).astype(np.int64) - 4
    shape = points[:, :2].max(0).astype(np.int64) - lo + 5
    origin = lo + shape // 2
    # Shift to a local grid before uploading float32 data, including negative XY.
    points[:, :2] = (points[:, :2] - origin) * res
    z_min, z_max = float(points[:, 2].min()), float(points[:, 2].max())
    dh = .1
    slices = math.ceil((z_max - z_min) / dh) + 2
    nx, ny = map(int, shape)
    if (not np.isfinite(points).all() or min(nx, ny) < 9 or nx * ny *
            max(len(floors), slices) > 2000000 or max(nx, ny) > 30000):
        raise ValueError('tomogram outside bounded GPU workspace')
    cfg = SimpleNamespace(
        map=SimpleNamespace(resolution=res, slice_dh=dh),
        trav=SimpleNamespace(kernel_size=7, interval_min=max(.5, request['clearance']),
                             interval_free=max(.65, request['clearance']), step_max=.17,
                             slope_max=.40, standable_ratio=.2, cost_barrier=50.,
                             safe_margin=.4, inflation=.2))
    tomo = Tomogram(cfg)
    tomo.initMappingEnv([0., 0.], nx, ny, slices, z_min + .05)
    *_, timings = tomo.point2map(points.astype(np.float32))
    # Recover each declared surface from the full GPU stack. Upstream's
    # simplified display layers may drop coincident XY or thin stair treads.
    cost = np.full((len(floors), nx, ny), 50., dtype=np.float64)
    ground = np.full_like(cost, -100.)
    ceiling = np.full_like(cost, 1.e6)
    for layer, floor in enumerate(floors):
        if not floor['allowed']:
            continue
        ix, iy = (np.asarray(floor['allowed'], dtype=int) - lo).T
        hits = cp.abs(tomo.layers_g[:, ix, iy] - floor['z']) < 1.e-4
        costs = cp.where(hits, tomo.inflated_cost[:, ix, iy], 50.)
        best = cp.argmin(costs, axis=0)
        cost[layer, ix, iy] = cp.min(costs, axis=0).get()
        ground[layer, ix, iy] = tomo.layers_g[best, ix, iy].get()
        ceiling[layer, ix, iy] = tomo.layers_c[best, ix, iy].get()
    device = cp.cuda.runtime.getDeviceProperties(cp.cuda.Device().id)['name']
    metrics = dict(engine='native', upstream=REVISION, device=device.decode(),
                   points=len(points), slices=slices, cuda_ms=timings,
                   input='support_map_cell_centres')
    return lo, cost, ground, ceiling, metrics


def solve(request):
    lo, cost, ground, ceiling, metrics = reconstruct(request)
    def cell(node):
        layer, x, y = node
        return layer, x - int(lo[0]), y - int(lo[1])

    start, end = cell(request['start']), cell(request['goal'])
    if cost[start] > 20. or cost[end] > 20.:
        return dict(error='E_PLAN_NO_ROUTE', detail='native PCT endpoint blocked by tomogram')
    planner = ele_planner.OfflineElePlanner(10., True)
    def flat(grid):
        return np.ascontiguousarray(grid.reshape(-1, grid.shape[-1]))

    # PCT indexes Eigen vectors as (layer, col, row) but its path matrix as
    # (layer, row, col). Preserve directed portals instead of inferring elevators.
    dy, dx = np.zeros_like(cost), np.zeros_like(cost)
    dy[:, :, 1:-1] = cost[:, :, 2:] - cost[:, :, :-2]
    dx[:, 1:-1, :] = cost[:, 2:, :] - cost[:, :-2, :]
    planner.init_map(20, 15, request['resolution'], len(cost), .2, flat(cost), flat(ground),
                     flat(ceiling), flat(np.zeros_like(cost, dtype=np.int32)), flat(dy), flat(-dx))
    edges = np.asarray([(*cell(a), *cell(b)) for a, b in request['bridges']], dtype=np.int32)
    planner.set_support(edges.reshape(-1, 6), request['budget'],
                        request['transition_cost'] / request['resolution'])
    # Keep explicit stair portals as discrete points for downstream SCAN.
    optimize = start[0] == end[0] and math.dist(start, end) >= 3
    ok = planner.plan(np.array(start)[[0, 2, 1]], np.array(end)[[0, 2, 1]], optimize)
    if planner.expansions() > request['budget']:
        return dict(error='E_PLAN_BUDGET_EXCEEDED', detail='native PCT expansion budget')
    path = np.array(planner.get_debug_path(), copy=True)
    if not len(path):
        return dict(error='E_PLAN_NO_ROUTE', detail='native PCT found no supported path')
    if not ok:
        return dict(error='E_PLAN_NATIVE', detail='PCT optimizer failed')
    path[:, 1:] += lo
    proposal = []
    if optimize:
        trajectory = planner.get_trajectory_optimizer_wnoj().get_result_matrix()
        if not len(trajectory) or not np.isfinite(trajectory).all():
            raise ValueError('invalid GPMP trajectory')
        # Upstream quintic state is [col,v,a,row,v,a]. The public contract
        # uses ground coordinates, not the demo's fixed +0.5 m body offset.
        proposal = ((trajectory[:, [3, 0]] + lo + .5) * request['resolution']).tolist()
    metrics.update(astar_points=len(path), gpmp_points=len(proposal))
    return dict(nodes=path.astype(int).tolist(), proposal=proposal, diagnostics=metrics,
                expansions=planner.expansions())


if __name__ == '__main__':
    result = solve(json.loads(Path(sys.argv[1]).read_text()))
    Path(sys.argv[2]).write_text(json.dumps(result, allow_nan=False))
