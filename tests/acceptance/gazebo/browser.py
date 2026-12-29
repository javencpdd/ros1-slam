"""Check the read-only console with a recorded cross-floor run on localhost."""
import argparse
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import sys
import threading
import time
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright


def run(source, out, chrome):
    key = source.name
    frames = list(map(json.loads, (source/'events.jsonl').read_text().splitlines()))
    result = json.loads((source/'result.json').read_text())
    if not result['ok'] or frames[-1]['stage'] != 'arrived':
        raise ValueError('supply an accepted patrol recording')
    out.mkdir(exist_ok=False)
    runs = out/'runs'
    folder = runs/key
    folder.mkdir(parents=True)
    shutil.copy(source/'events.jsonl', folder)
    state = dict(observed=True, run_id=key, scenario='two_floor', task_kind='free_nav', visualize=True,
                 bt_tree='navigate_with_planner.xml', status='running', updated_at='recording',
                 task_label='跨层测试', patrol=json.loads((source/'patrol.json').read_text())['route'])
    os.environ.update(ROS1_SLAM_CONSOLE_DATA=str(out), ROS1_SLAM_CONSOLE_RUN=str(out))
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]/'apps/sim_console'))
    import server

    def save():
        server.capability.write_json_atomic(runs/(key+'.json'), state)

    def stage(name, stale=False):
        # Only the display clock is substituted in this temporary copy.
        frame = dict(next(f for f in frames if f['stage'] == name))
        now = int(time.time()*1000)
        frame.update(time_ms=now, expires_ms=now+(-1 if stale else 12000), observation='current')
        server.capability.write_json_atomic(folder/'projection.json', frame)

    save()
    stage('planning')
    with ThreadingHTTPServer(('127.0.0.1', 0), server.Handler) as httpd, sync_playwright() as driver:
        origin = 'http://127.0.0.1:'+str(httpd.server_port)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        browser = driver.chromium.launch(executable_path=chrome, headless=True)
        page = browser.new_page(viewport={'width': 1450, 'height': 1100})

        def local(route):
            req = route.request
            if req.method != 'GET':
                return route.abort()
            if req.url.endswith('assets/console/config.json'):
                return route.fulfill(json=dict(agent=origin, rosbridge='ws://127.0.0.1:1'))
            if req.url.startswith('http://127.0.0.1:8780/'):
                return route.fulfill(response=page.request.get(req.url.replace('http://127.0.0.1:8780', origin)))
            if not req.url.startswith(origin+'/'):
                return route.abort()
            return route.continue_()

        page.route('**/*', local)
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        try:
            page.goto(origin, wait_until='domcontentloaded')
            page.locator('button[data-tab="gazebo"]').click()
            for name, label in [('planning', '全局规划中'), ('following', '局部跟踪中'), ('expired', '已过期')]:
                if name != 'planning':
                    stage('following', stale=name == 'expired')
                expect(page.locator('#bt-progress')).to_contain_text(label)
                if name == 'following':
                    expect(page.locator('#bt-tree-view [data-bt-id]')).to_have_count(len(frames[0]['nodes']))
                    expect(page.locator('[data-bt-node="wait_arrival"] .bt-tree-badge')).to_have_text('RUNNING')
                if name == 'expired':
                    expect(page.locator('#bt-tree-view [data-bt-id]')).to_have_count(0)
                page.locator('#bt-tree-card').screenshot(path=str(out/(name+'.png')))
            # Temporary XML and a matching synthetic snapshot exercise
            # identical names with distinct statuses, independent of the
            # real recording above. Invert event order to rule out zipping.
            tree = out/'duplicate.xml'
            tree.write_text('<BehaviorTree ID="Duplicate"><Sequence name="root">'
                            '<WaitForGoal name="step"/><WaitForGoal name="step"/>'
                            '</Sequence></BehaviorTree>')
            sample = server.bt_tree._parse(tree)
            stage('following')
            frame = json.loads((folder/'projection.json').read_text())
            frame.update(tree='Duplicate', tree_sha256=sample['sha256'], nodes=[
                dict(id=3, parent=1, order=1, name='step', type='WaitForGoal', status='RUNNING'),
                dict(id=2, parent=1, order=0, name='step', type='WaitForGoal', status='SUCCESS'),
                dict(id=1, parent=-1, order=0, name='root', type='Sequence', status='RUNNING')])
            with patch.object(server.bt_tree, 'load_tree', return_value=dict(sample, ok=True)):
                server.capability.write_json_atomic(folder/'projection.json', frame)
                page.locator('#bt-tree-refresh').dispatch_event('click')
                badges = page.locator('[data-bt-node="step"] .bt-tree-badge')
                expect(badges).to_have_text(['SUCCESS', 'RUNNING'])
                frame['nodes'][0]['order'] = 0
                server.capability.write_json_atomic(folder/'projection.json', frame)
                expect(badges).to_have_count(0)
            stage('following', stale=True)
            state.update(status='done', stop_reason='arrived', success=True)
            save()
            page.locator('#bt-reload').click()
            link = page.locator('#bt-replay')
            expect(link).to_have_attribute('href', origin+'/api/tasks/runs/'+key+'/replay')
            page.goto(link.get_attribute('href'), wait_until='domcontentloaded')
            expect(page.locator('#verdict')).to_contain_text('轨迹验收通过')
            page.locator('#chart').click()
            expect(page.locator('#sample')).to_contain_text('m/s')
            page.screenshot(path=str(out/'replay.png'), full_page=True)
            page.locator('#slider').press('End')
            expect(page.locator('#axes')).to_contain_text('已停稳')
            if errors:
                raise RuntimeError(errors)
            print('PASS', key, len(frames))
        finally:
            browser.close()
            httpd.shutdown()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--chrome', default=shutil.which('google-chrome'))
    args = parser.parse_args()
    run(args.run.resolve(), args.output.resolve(), args.chrome)
