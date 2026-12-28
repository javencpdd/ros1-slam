/* Mission event bridge: turn /nav/bt/status into a mission decision.
   Pure logic, no DOM and no rosbridge dependency, so it can be unit-tested
   under node and shared by the browser console. */
(function (root, factory) {
  'use strict';
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.MissionEvents = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var SUCCESS_EVENTS = ['reached'];
  var FAILURE_EVENTS = ['path_failed', 'path_timeout', 'timeout',
                        'planner_fail', 'recovered'];

  function parseStatus(text) {
    if (typeof text !== 'string' || !text.trim()) return null;
    var value;
    try { value = JSON.parse(text); } catch (e) { return null; }
    if (!value || typeof value !== 'object') return null;
    var seq = Number(value.current_seq);
    if (!isFinite(seq) || seq < 0) return null;
    var nodes = Array.isArray(value.nodes) ? value.nodes.filter(function (node) {
      return node && typeof node.name === 'string';
    }).map(function (node) {
      return { name: node.name,
               status: typeof node.status === 'string' ? node.status : 'IDLE' };
    }) : [];
    return {
      tree: typeof value.tree === 'string' ? value.tree : '',
      root: typeof value.root === 'string' ? value.root : '',
      leg_active: value.leg_active,
      terminal_stop_latch: value.terminal_stop_latch === true,
      terminal_failure: typeof value.terminal_failure === 'string' ? value.terminal_failure : '',
      path_points: Number(value.path_points) || 0,
      event: typeof value.event === 'string' ? value.event : '',
      current_seq: seq,
      goal_seq: Number(value.goal_seq) || 0,
      queue_depth: Number(value.queue_depth) || 0,
      path_state: typeof value.path_state === 'string' ? value.path_state : '',
      outcome: typeof value.outcome === 'string' ? value.outcome : '',
      outcome_seq: Number(value.outcome_seq) || 0,
      planner_mode: typeof value.planner_mode === 'string' ? value.planner_mode : '',
      arrival_signal: value.arrival_signal === true,
      cancel_requested: value.cancel_requested === true,
      cancel_ack: typeof value.cancel_ack === 'string' ? value.cancel_ack : '',
      attempts: Number(value.attempts) || 0,
      recovery_mode: typeof value.recovery_mode === 'string' ? value.recovery_mode : '',
      goal_index: Number(value.goal_index) || 0,
      goals_total: Number(value.goals_total) || 0,
      localization_ok: value.localization_ok !== false,
      localization_check: value.localization_check === true,
      nodes: nodes
    };
  }

  // Display only. A BT event may be overwritten by localization callbacks
  // while the running leaf still owns the same navigation stage.
  function planningStage(bt, local) {
    var running = new Set(bt.nodes.filter(n => n.status === 'RUNNING').map(n => n.name));
    var current = bt.current_seq > 0 && bt.outcome_seq === bt.current_seq;
    var route = bt.path_state === 'ready'
      ? '路径就绪' + (bt.path_points > 0 ? ' · ' + bt.path_points + ' 点' : '')
      : bt.path_state === 'failed' ? '路径失败'
      : bt.path_state === 'running' ? '规划中' : '等待路径';
    function phase(kind, label, globalText, localText) {
      return { kind, label, global: globalText || '—', local: localText || '—' };
    }
    if (bt.terminal_stop_latch)
      return phase('error', '失败停机', null, bt.terminal_failure || '停止锁定');
    if (bt.cancel_requested || running.has('cancel_current'))
      return phase('hold', '正在取消', null, '等待停止回执');
    if (running.has('recovery_on_failure')) return phase('hold', '故障恢复');
    if (current && bt.outcome === 'cancelled') return phase('hold', '已取消');
    if (current && /^(cancel_ack_fail|cancel_unacked)$/.test(bt.outcome))
      return phase('error', '取消未确认');
    if (running.has('dwell_at_goal')) return phase('done', '到点停留', route, '已到达');
    if (running.has('stop_after_success')) return phase('done', '到点停车', route, '停止中');
    if (current && bt.outcome === 'reached' && bt.leg_active !== true)
      return phase('done', bt.queue_depth ? '已到达 · 等待下一目标' : '目标已到达', route, '已到达');
    if (bt.root === 'FAILURE' || (current && bt.outcome && bt.outcome !== 'reached'))
      return phase('error', '目标未完成', route, bt.outcome || 'BT 失败');
    if (running.has('wait_goal')) return phase('idle', '等待目标');
    if (bt.localization_check && !bt.localization_ok) return phase('hold', '等待定位恢复');
    if (running.has('check_localization')) return phase('idle', '检查定位');
    if (running.has('request_path') || running.has('wait_path')) {
      if (bt.path_state === 'failed') return phase('error', '全局规划失败', route);
      return phase('global', '全局规划', route, '等待全局路径');
    }
    if (running.has('follow_path') || running.has('wait_arrival')) {
      if (local && local.goal_seq != null && local.goal_seq !== bt.current_seq) local = null;
      if (!local) return phase('local', '局部阶段 · 等待到点', route, '暂无当前目标反馈');
      if (local.reason === 'E_LOCAL_ROUTE_COMPLETE' || local.reason === 'arrived')
        return phase('local', '等待到点确认', route, '已走完局部路线');
      if (local.stop || local.latched)
        return phase('hold', '局部规划 · 请求停车', route, local.reason || '停止请求');
      return phase('local', '局部规划与跟踪', route,
                   local.reason === 'track' ? '跟踪中' : local.reason || '等待到点');
    }
    return phase('idle', '等待阶段更新');
  }

  // 2 Hz BT publisher. Neither a relay heartbeat nor repeated HTTP reads
  // extend the lifetime of a received message.
  const STALE_MS = 2500;
  function remainingMs(receivedAt, serverMs) {
    if (!Number.isFinite(receivedAt) || receivedAt <= 0) return 0;
    const age = serverMs - receivedAt * 1000;
    // HTTP Date has only second precision.
    return age < -1000 ? 0 : Math.max(0, STALE_MS - Math.max(0, age));
  }

  /* Edge-triggered decision.
     sentSeq    = current_seq observed when this mission goal was published.
     handledSeq = current_seq whose terminal event was already consumed.
     A queued goal only counts once the BT has actually dequeued it
     (current_seq increased), and status messages repeat at 2 Hz, so both
     guards are needed to avoid a stale success or a double advance. */
  function classify(status, sentSeq, handledSeq) {
    if (!status) return { terminal: false, reason: 'no_status' };

    if (status.outcome === 'cancelled' || status.outcome === 'cancel_unacked' ||
        status.outcome === 'cancel_ack_fail') {
      var cancelSeq = status.outcome_seq > 0 ? status.outcome_seq : status.current_seq;
      if (!(cancelSeq > sentSeq)) return { terminal: false, reason: 'stale_seq' };
      if (cancelSeq === handledSeq) return { terminal: false, reason: 'already_handled' };
      return { terminal: true, ok: false,
               reason: 'BT 已取消（' + status.outcome + '）', seq: cancelSeq };
    }

    // Preferred path: the BT records a persistent outcome per goal.  A plain
    // `event` is overwritten by dwell/stop within one tick, so a 0.5 s status
    // subscriber would otherwise never observe "reached".  Verified live.
    if (status.outcome === 'reached' || status.outcome === 'failed') {
      var seq = status.outcome_seq > 0 ? status.outcome_seq : status.current_seq;
      if (!(seq > sentSeq)) return { terminal: false, reason: 'stale_seq' };
      if (seq === handledSeq) return { terminal: false, reason: 'already_handled' };
      return { terminal: true, ok: status.outcome === 'reached',
               reason: status.outcome === 'reached' ? 'BT 判定到点' : 'BT 目标失败',
               seq: seq };
    }

    // Legacy fallback for a BT build that only publishes `event`.
    if (!(status.current_seq > sentSeq)) return { terminal: false, reason: 'stale_seq' };
    if (status.current_seq === handledSeq) return { terminal: false, reason: 'already_handled' };
    if (SUCCESS_EVENTS.indexOf(status.event) >= 0) {
      return { terminal: true, ok: true, reason: 'BT 判定到点', seq: status.current_seq };
    }
    if (FAILURE_EVENTS.indexOf(status.event) >= 0) {
      return { terminal: true, ok: false,
               reason: 'BT 事件：' + status.event, seq: status.current_seq };
    }
    return { terminal: false, reason: 'non_terminal' };
  }

  return {
    SUCCESS_EVENTS: SUCCESS_EVENTS,
    FAILURE_EVENTS: FAILURE_EVENTS,
    parseStatus: parseStatus,
    planningStage: planningStage,
    remainingMs: remainingMs,
    STALE_MS: STALE_MS,
    classify: classify
  };
});
