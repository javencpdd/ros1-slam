/* Offline tests for the /nav/bt/status mission decision.
   Run: node subprojects/console/console/test_mission_events.js */
'use strict';

const fs = require('fs');
const path = require('path');
const M = require('./ui/assets/console/mission_events.js');

const ROOT = path.join(__dirname, '..');

let failures = 0;
function check(cond, what) {
  if (!cond) { failures += 1; console.log('FAIL  ' + what); }
  else console.log('PASS  ' + what);
}

function status(event, seq) {
  return JSON.stringify({ event: event, current_seq: seq, goal_seq: seq,
                          queue_depth: 0, path_state: 'ready' });
}

function stage(leaf, fields = {}, local = null) {
  const bt = M.parseStatus(JSON.stringify({
    tree: 'NavigateWithPlanner', root: 'RUNNING', event: 'localization_ok',
    current_seq: 2, goal_index: 2, goals_total: 4, path_state: 'ready', path_points: 13,
    nodes: [{ name: 'mission', status: 'RUNNING' }, { name: leaf, status: 'RUNNING' }],
    ...fields
  }));
  return M.planningStage(bt, local);
}
const tracking = { reason: 'track', stop: false, goal_seq: 2 };
check(stage('wait_goal', { path_state: 'running' }).kind === 'idle',
      'idle planner heartbeat cannot start a global stage');
check(stage('request_path').kind === 'global' &&
      stage('wait_path', { path_state: 'running' }, tracking).local === '等待全局路径',
      'global path request and wait take precedence over cached local feedback');
check(stage('wait_path', { path_state: 'failed' }).kind === 'error',
      'failed global route is visible');
check(stage('follow_path').kind === 'local' &&
      stage('wait_arrival', {}, tracking).local === '跟踪中' &&
      stage('wait_arrival', {}, tracking).global === '路径就绪 · 13 点',
      'BT localization callback does not obscure local tracking');
check(stage('wait_arrival', {}, { ...tracking, goal_seq: 1 }).local === '暂无当前目标反馈' &&
      stage('wait_arrival').local === '暂无当前目标反馈',
      'stale or missing feedback does not imply active tracking');
check(stage('wait_arrival', {}, { stop: true, reason: 'E_LOCAL_COLLISION' }).kind === 'hold' &&
      stage('wait_arrival', {}, { stop: true, reason: 'E_LOCAL_ROUTE_COMPLETE' }).label === '等待到点确认',
      'planner stop and completion are different from BT arrival');
check(stage('dwell_at_goal', { outcome: 'reached', outcome_seq: 2 }).label === '到点停留' &&
      stage('wait_goal', { outcome: 'reached', outcome_seq: 2, queue_depth: 2 }).label.includes('下一目标') &&
      stage('wait_path', { outcome: 'reached', outcome_seq: 1 }).kind === 'global',
      'dwell and previous leg completion never mark the next goal as reached');
check(stage('wait_arrival', { cancel_requested: true }, tracking).kind === 'hold' &&
      stage('recovery_on_failure').kind === 'hold' &&
      stage('wait_goal', { terminal_stop_latch: true, terminal_failure: 'recovered_skip' }).kind === 'error',
      'cancellation, recovery and latched failure override progress');
check(M.remainingMs(10, 10500) === 2000 && M.remainingMs(10, 12500) === 0 &&
      M.remainingMs(null, 12000) === 0 && M.remainingMs(14, 12000) === 0,
      'message lifetime expires even when the relay keeps writing snapshots');

const parsed = M.parseStatus(status('reached', 3));
check(parsed && parsed.event === 'reached' && parsed.current_seq === 3,
      'valid status parses');
const withNodes = M.parseStatus(JSON.stringify({
  event: 'arrival_start', current_seq: 1, goal_seq: 1,
  planner_mode: 'signal', arrival_signal: true,
  nodes: [{ name: 'follow_path', status: 'RUNNING' }, { name: 7 }, null],
}));
check(withNodes && withNodes.nodes.length === 1 &&
      withNodes.nodes[0].name === 'follow_path' &&
      withNodes.nodes[0].status === 'RUNNING', 'bt nodes parsed and malformed dropped');
check(withNodes && withNodes.planner_mode === 'signal' &&
      withNodes.arrival_signal === true, 'planner mode and arrival flag parsed');
const cancelStatus = M.parseStatus(JSON.stringify({
  event: 'cancelled', current_seq: 4, goal_seq: 4, outcome: 'cancelled',
  outcome_seq: 4, cancel_requested: false, cancel_ack: 'cancelled',
  attempts: 1, recovery_mode: 'retry', goal_index: 2, goals_total: 3,
  localization_ok: false, localization_check: true,
}));
check(cancelStatus && cancelStatus.outcome === 'cancelled' &&
      cancelStatus.cancel_ack === 'cancelled' && cancelStatus.attempts === 1 &&
      cancelStatus.goal_index === 2 && cancelStatus.goals_total === 3 &&
      cancelStatus.localization_ok === false &&
      cancelStatus.localization_check === true, 'cancel/mission fields parsed');
const cancelVerdict = M.classify(cancelStatus, 3, null);
check(cancelVerdict.terminal === true && cancelVerdict.ok === false &&
      cancelVerdict.seq === 4, 'fresh cancelled terminal-failure');
check(M.classify(cancelStatus, 4, null).reason === 'stale_seq',
      'cancel with unchanged seq is stale');
check(M.classify(cancelStatus, 3, 4).reason === 'already_handled',
      'cancel outcome handled once');
check(M.parseStatus('') === null, 'empty status refused');
check(M.parseStatus('{oops') === null, 'malformed JSON refused');
check(M.parseStatus('null') === null, 'JSON null refused');
check(M.parseStatus('{"event":"reached"}') === null, 'missing current_seq refused');
check(M.parseStatus('{"event":"reached","current_seq":-1}') === null,
      'negative seq refused');
check(M.parseStatus(null) === null, 'non-string refused');

// Main check: a fresh success advances the mission.
const main = M.classify(parsed, 2, null);
check(main.terminal === true && main.ok === true && main.seq === 3,
      'main: fresh reached terminal-success');

// Injection effectiveness: the verdict is not a constant green.
check(M.classify(M.parseStatus(status('dwell', 3)), 2, null).terminal === false,
      'non-terminal event does not advance');
check(M.classify(M.parseStatus(status('request_path', 3)), 2, null).terminal === false,
      'path-request event does not advance');

// Reverse control: without a seq increase nothing is decided.
check(M.classify(parsed, 3, null).reason === 'stale_seq',
      'reverse control: unchanged seq is stale');
check(M.classify(M.parseStatus(status('reached', 2)), 3, null).reason === 'stale_seq',
      'older seq cannot advance');

// Edge de-duplication: status repeats at 2 Hz.
check(M.classify(parsed, 2, 3).reason === 'already_handled',
      'repeated terminal status handled once');

// Failure events end the goal without a false success.
M.FAILURE_EVENTS.forEach((event) => {
  const v = M.classify(M.parseStatus(status(event, 4)), 3, null);
  check(v.terminal === true && v.ok === false, 'failure event ' + event + ' ends goal');
});

check(M.classify(null, 0, null).reason === 'no_status',
      'unparsable status never advances');
check(M.classify(M.parseStatus(status('reached', 1)), 0, null).terminal === true,
      'first goal (seq 0 -> 1) advances');

// Live-caught defect: BT overwrites event with dwell/stop inside one tick, so
// a 2 Hz status subscriber never sees "reached".  Persistent outcome must
// still drive the mission, while event-only status stays supported.
function outcomeStatus(outcome, value, event) {
  return JSON.stringify({ event: event || 'stop', current_seq: value,
                          goal_seq: value, outcome: outcome, outcome_seq: value });
}
const persisted = M.parseStatus(outcomeStatus('reached', 3));
check(persisted && persisted.outcome === 'reached' && persisted.outcome_seq === 3,
      'persistent outcome parses');
check(M.classify(persisted, 2, null).terminal === true &&
      M.classify(persisted, 2, null).ok === true,
      'outcome reached advances even when event is stop');
check(M.classify(M.parseStatus(outcomeStatus('failed', 4)), 3, null).ok === false,
      'outcome failed ends goal');
check(M.classify(persisted, 2, 3).reason === 'already_handled',
      'persistent outcome handled once');
check(M.classify(M.parseStatus(outcomeStatus('reached', 2)), 2, null).reason === 'stale_seq',
      'stale outcome does not advance');

// Wiring assertions: a green pure-function test is worthless if the browser
// never loads the module or onTopic never dispatches the status message.
const html = fs.readFileSync(path.join(ROOT, 'console/ui/console.html'), 'utf8');
const js = fs.readFileSync(path.join(ROOT, 'console/ui/assets/console/console.js'), 'utf8');
const iModule = html.indexOf('assets/console/mission_events.js');
const iMain = html.indexOf('assets/console/console.js');
check(iModule >= 0 && iMain >= 0 && iModule < iMain,
      'console.html loads mission_events before console.js');
check(js.indexOf("topic === '/nav/bt/status'") >= 0 &&
      js.indexOf('onBtStatus(msg)') >= 0,
      'onTopic dispatches /nav/bt/status to onBtStatus');
check(js.indexOf('window.MissionEvents.classify') >= 0 &&
      js.indexOf('mission.btSentSeq') >= 0,
      'mission uses the shared decision module');
check(html.indexOf('id="viz-backend"') >= 0 &&
      html.indexOf('id="foxglove-guide"') >= 0 &&
      html.indexOf('ros1_slam_sim_layout.json') >= 0,
      'console.html has viz backend switch and Foxglove guide');
check(js.indexOf('applyVizMode') >= 0 &&
      js.indexOf("VIZ_HEAVY_TOPICS") >= 0 &&
      js.indexOf('/api/stacks') < 0 &&
      js.indexOf('/api/voxels') < 0 &&
      js.indexOf('stopServerVoxels') < 0,
      'console.js stops web-side load when Foxglove mode is chosen; no web voxel API');
// T-20261215-06: 2D MBF removed from the console UI/JS.
const MB = 'move' + '_base';
check(html.indexOf(MB) < 0 && js.indexOf(MB) < 0 &&
      js.indexOf('/initialpose') < 0,
      'no 2D MBF / initialpose paths remain in console.html/console.js');
check(html.indexOf('id="target-interface"') >= 0 &&
      html.indexOf('/nav/bt/goal') >= 0,
      'target interface is labelled and points at /nav/bt/goal');
check(js.indexOf('reference_preview') >= 0 && js.indexOf('isReferenceMap') >= 0,
      'reference preview read-only guard is wired in console.js');
check(js.indexOf('el.mode.value') < 0 && js.indexOf("el.mode.addEventListener") < 0 &&
      html.indexOf('id="mode"') < 0,
      '2D/3D backend selector removed');
// T-20261220-01: public stack page/real-robot stack removed; free simulation tools added.
check(html.indexOf('⑤ 作业栈') < 0 && html.indexOf('panel-stacks') < 0 &&
      html.indexOf('scan_real') < 0 &&
      html.indexOf('自由导航测试') >= 0 &&
      html.indexOf('自由建图测试') >= 0 &&
      html.indexOf('自由定位测试') >= 0 &&
      html.indexOf('<code>sim_m1 + mapping_save + mapping_mux</code>') >= 0 &&
      html.indexOf('mapping_m1_super') < 0 && html.indexOf('scan_flat_super') < 0 &&
      html.indexOf('scan_ramp_super') < 0,
      'console.html exposes split free navigation/mapping/localization tests');
check(js.indexOf("'test_yard'") >= 0 &&
      js.indexOf("'stair_lab_stairs_easy'") < 0 &&
      js.indexOf("'nist_stairs_120_s020x170'") < 0 &&
      js.indexOf("'nist_stairs_120'") < 0,
      'console.js fallback maps to unified test_yard; NIST removed');

console.log((failures ? 'FAILED' : 'ALL PASS') + ' (' + failures + ' failures)');
process.exit(failures ? 1 : 0);
