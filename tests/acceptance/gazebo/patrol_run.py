"""Exercise the console's actual two_floor commands inside a network-disabled x86 window."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from sensors import ROOT, idle, wait

sys.path.insert(0, str(ROOT/'apps/sim_console'))
import patrol
import scenarios
import test_tasks


def task(name, key, algorithm='support'):
    if name in ('upstairs', 'downstairs', 'upper_detour'):
        return dict(flow='fixed', idempotency_key=key, task_id='two_floor_'+name,
                    params={'global': algorithm, 'local': 'scan_planner'})
    start = [-5.1, 1.1, 1.1, 0]
    one = [-7.1, 1.1, 1.1, 0]
    two = start
    if name == 'cross':
        start = [5, 1, 0, 0]
        one, two = [-5.9, 1.1, 1.1, 0], one
    free = dict(flow='free', idempotency_key=key, test_type='navigation',
                scene='two_floor_open', initial_pose=start, visualize=True,
                algorithms={'global': algorithm, 'local': 'scan_planner'})
    if name == 'free':
        return dict(free, goal_pose=one)
    return dict(free, patrol=dict(laps=1 if name == 'cross' else 2, waypoints=[
        dict(pose=one, dwell_s=1), dict(pose=two, dwell_s=2)]))


def interrupt_bt(process, directory):
    # The sole BT publisher is a child of our own private app. Suspend
    # publication temporarily, without touching any host or foreign PID.
    matches = []
    for entry in Path('/proc').glob('[0-9]*'):
        if (entry/'exe').resolve().name != 'bt_console':
            continue
        ancestor = int(entry.name)
        while ancestor > 1 and ancestor != process.pid:
            fields = Path('/proc/%d/status' % ancestor).read_text().splitlines()
            ancestor = int(next(row.split()[1] for row in fields if row.startswith('PPid:')))
        if ancestor == process.pid:
            matches.append(int(entry.name))
    if len(matches) != 1:
        raise RuntimeError('BT source ownership not established')
    pid, = matches
    os.kill(pid, signal.SIGSTOP)
    try:
        time.sleep(3.15)
    finally:
        if Path('/proc/%d/exe' % pid).resolve().name == 'bt_console':
            os.kill(pid, signal.SIGCONT)
    (directory/'disconnect.json').write_text(json.dumps(dict(pid=pid, seconds=3.15)))


def run(name, key, fault, algorithm='support'):
    if set(os.listdir('/sys/class/net')) != {'lo'} or not idle():
        raise RuntimeError('requires isolated container and unused loopback ports')
    if algorithm == 'pct':
        os.environ['NAV_PCT_ENGINE'] = 'native'
    body = task(name, key, algorithm)
    request = scenarios.validate_request(test_tasks.prepare_dispatch(body, root=ROOT)['scenario_request'], root=ROOT)
    plan = scenarios.build_dispatch(request, run_id=key)
    directory = Path(plan['host_dir'])
    directory.mkdir(exist_ok=False, parents=True)
    if 'patrol' in request:
        patrol.prepare_inputs(ROOT, directory, key, request)
    (directory/'request.json').write_text(json.dumps(dict(body=body, normalized=request,
                                                        command=plan['preview'], fault=fault), indent=2))
    live = directory/'live.json'
    relay = subprocess.Popen([sys.executable, 'apps/sim_console/live_telemetry.py',
                              '--master', os.environ['ROS_MASTER_URI'], '--out', str(live),
                              '--tag', key], start_new_session=True)
    process = None
    injected = False
    try:
        command = plan['argv'][-1] + {'link': ' --disconnect-bt', 'crossing': ' --crossing'}.get(fault, '')
        process = subprocess.Popen(['bash', '-c', command], start_new_session=True)
        while process.poll() is None:
            if fault and not injected and (directory/'projection.json').exists():
                f = json.loads((directory/'projection.json').read_text())
                if f['stage'] == 'following' and any(abs(v) > .05 for v in f['velocity']):
                    (directory/'injection.json').write_text(json.dumps(f))
                    if fault == 'cancel':
                        (directory/'cancel.request').touch(exist_ok=False)
                    elif fault == 'disconnect':
                        interrupt_bt(process, directory)
                    injected = True
            time.sleep(.05)
    finally:
        for child in (process, relay):
            if child is None or child.poll() is not None:
                continue
            os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
    released = wait(idle, 8)
    (directory/'released.json').write_text(json.dumps(dict(released=released, rc=process.returncode)))
    if not released:
        raise RuntimeError('ports still occupied')
    result = json.loads((directory/'result.json').read_text())
    frame = json.loads((directory/'projection.json').read_text())
    print('terminal', frame['stage'], frame['stop_reason'], frame.get('confirmed'))
    if algorithm == 'pct':
        trace = json.loads((directory/'result.trace.json').read_text())
        offline = result['offline_plan']['tomograms']
        statuses = [e['payload'] for e in trace['events']
                    if e['kind'] == 'global_status' and e['payload'].get('ok')]
        online = [s.get('tomogram', {}) for s in statuses]
        if not offline or not online or not all(
                t.get('engine') == 'native' and t.get('device') and t.get('cuda_ms')
                for t in offline + online):
            raise RuntimeError('missing native PCT evidence in preview or ROS trace')
        sequences = {s.get('goal_seq') for s in statuses} - {None}
        if not fault and result['ok'] and len(sequences) < len(offline):
            raise RuntimeError('incomplete native PCT status history')
        print('native PCT', online[0]['device'], 'preview', len(offline), 'online', len(online))
    if fault == 'link':
        frames = map(json.loads, (directory/'events.jsonl').read_text().splitlines())
        return (any(f['reason'] == 'bt_link_disconnected' for f in frames)
                and frame['stop_reason'] == 'bt_stream_lost' and frame['confirmed'] and not result['ok'])
    if fault == 'disconnect':
        return (injected and frame['stop_reason'] == 'bt_stream_lost'
                and frame['confirmed'] and not result['ok'])
    if fault == 'crossing':
        frames = list(map(json.loads, (directory/'events.jsonl').read_text().splitlines()))
        waiting = [f for f in frames if f.get('crossing') and f['goal_index'] == 1
                   and f['stage'] == 'waiting_target_time' and f['velocity'] == [0., 0., 0.]]
        resumed = waiting and any(f['stage'] == 'following' and f['goal_index'] == 1
                                  and f['seq'] > waiting[-1]['seq'] for f in frames)
        return injected and resumed and frame['confirmed'] and result['ok']
    if fault:
        return injected and frame['stage'] == 'cancelled' and frame['confirmed'] and not result['ok']
    return result['ok'] and frame['confirmed'] and live.is_file()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', choices=('upstairs', 'downstairs', 'upper_detour', 'free', 'laps', 'cross'))
    parser.add_argument('key')
    parser.add_argument('--fault', choices=('cancel', 'disconnect', 'link', 'crossing'))
    parser.add_argument('--global', dest='algorithm', choices=('support', 'pct'), default='support')
    args = parser.parse_args()
    sys.exit(0 if run(args.case, args.key, args.fault, args.algorithm) else 1)
