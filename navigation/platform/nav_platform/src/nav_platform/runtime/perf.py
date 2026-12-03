"""F7 startup-only overhead benchmark; never used in the 500 Hz send path."""
import time

from pathlib import Path
import sys
_PKG_SRC = Path(__file__).resolve().parents[1] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly import graph as graph_mod
from nav_platform.assembly import render


def benchmark(graph, catalog, iterations=50):
    samples = []
    for _ in range(iterations):
        started = time.perf_counter()
        report = graph_mod.check(graph, catalog)
        render.render_plan(graph, catalog, report)
        samples.append((time.perf_counter() - started) * 1e3)
    ordered = sorted(samples)
    return {'iterations': iterations,
            'p50_ms': round(ordered[len(ordered) // 2], 3),
            'p95_ms': round(ordered[min(len(ordered) - 1, int(len(ordered) * .95))], 3),
            'max_ms': round(ordered[-1], 3),
            'startup_only': True,
            'note': 'check+plan runs before launch; the 500 Hz command path is the boundary adapter'}
