"""Run the original P4 judge with an owned master and installed HDL gate."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from sensors import ROOT, WINDOW, Window, gate, idle, wait


def inputs(out):
    fixtures = ROOT/'note/进度/00_专题/00_v9.1_R5-01_T12_HDL_2026-12-16/fixtures'
    graph = fixtures/'graph_3d_m1_world_hdl_bt_gated.yaml'
    support = ROOT/'data/maps/generated/m1_world_v1.json'
    config = fixtures/'local_native_app_mapped.yaml'
    text = graph.read_text().replace('config: ../configs/local_native_app_mapped.yaml',
                                     'config: '+os.path.relpath(config, out))
    if 'lio_topic: /hdl_odom_gated' not in text or str(support.relative_to(ROOT)) not in text:
        raise ValueError('unexpected P4 graph')
    with (out/'graph.yaml').open('x') as stream:
        stream.write(text)
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [graph, config, support]}


def run(out):
    out.mkdir(exist_ok=False)
    window = Window(out)
    summary = dict(window=WINDOW, sources=inputs(out), ok=False)
    gate(out)
    try:
        window.master()
        # mode_sim_hdl owns m2_gazebo (including the planar model).
        ok, message = window.start(window.stacks['loc_sim_hdl'])
        if not ok:
            raise RuntimeError(message)
        env = dict(os.environ, GRAPH=str(out/'graph.yaml'), EV_ROOT=str(out/'p4'),
                   EV=str(out), P4_WS_SETUP=os.environ['NAV_INSTALL_PREFIX']+'/setup.bash',
                   HDL_INSTALL='1', HDL_GATE_SERVICE='/hdl_gate/set_enabled',
                   GATE_IN='/hdl_odom', GATE_OUT='/hdl_odom_gated',
                   POSE_TOPIC='/hdl_odom_gated', ANCHOR_TOPIC='/hdl_odom_gated',
                   START_X='0.05', START_Y='-0.05', GOAL_X='-0.85', GOAL_Y='-1.25',
                   CANCEL_START_X='0.05', CANCEL_START_Y='-0.05',
                   CANCEL_GOAL_X='-0.85', CANCEL_GOAL_Y='-1.25')
        rc = subprocess.run(['bash', 'scripts/verify/p4_regression.sh'], cwd=ROOT, env=env).returncode
        summary.update(rc=rc, ok=rc == 0)
    finally:
        for key in reversed(window.processes):
            window.end(key)
        summary.update(processes=window.history, released=wait(idle, 6), counts=window.counts)
        (out/'summary.json').write_text(json.dumps(summary, indent=2))
        (out/'track.json').write_text(json.dumps(window.track))
    return summary['ok'] and summary['released']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    raise SystemExit(0 if run(parser.parse_args().out.resolve()) else 1)
