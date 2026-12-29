"""Run the original P4 judge with an owned master and installed HDL gate."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import yaml

from sensors import ROOT, WINDOW, Window, gate, idle, wait


def inputs(out):
    graph = ROOT/'navigation/platform/nav_platform/framework/fixtures/graphs/graph_3d_m1_hdl_bt.yaml'
    support = ROOT/'data/maps/generated/m1_world_v1.json'
    tree = ROOT/'navigation/platform/nav_bt/trees/navigate_scan_hdl.xml'
    spec = yaml.safe_load(graph.read_text())
    nodes = {i['id']: i for i in spec['instances']}
    if nodes['local']['component'] != 'nav.fw.scan_local' or not nodes['local']['params']['path_task_mode']:
        raise ValueError('P4 requires SCAN atomic path goals')
    # Same M1 fixture and constraints as the T12 gated experiment.
    nodes['map']['params']['map_json'] = str(support.relative_to(ROOT))
    nodes['global']['params'].update(robot_radius_m=.25, robot_height_m=.35,
                                     min_clearance_m=.45, budget=20000)
    nodes['loc']['params']['lio_topic'] = '/hdl_odom_gated'
    with (out/'graph.yaml').open('x') as stream:
        yaml.safe_dump(spec, stream, sort_keys=False)
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [graph, tree, support]}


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
