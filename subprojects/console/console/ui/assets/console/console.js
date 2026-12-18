/* Lite3 3D console: map mission + monitor + teleop over rosbridge.
 * P2/P3 interaction layer only; stack/launch lifecycle stays in the CLI work orders. */
(function () {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const el = {
    bridgeUrl: $('bridge-url'), connect: $('connect'), bridgeStatus: $('bridge-status'),
    clientRole: $('client-role'), localRoleHint: $('local-role-hint'), localNote: $('local-note'),
    mapSelect: $('map-select'), surface: $('surface'), goalZ: $('goal-z'),
    cloudWrap: $('cloud-wrap'), cloudSummary: $('cloud-summary'), cloudCanvas: $('cloud-canvas'),
    cloudTopic: $('cloud-topic'), cloudLive: $('cloud-live'), cloudLiveState: $('cloud-live-state'),
    cloudLiveRate: $('cloud-live-rate'), worldScene: $('world-scene'), cloudLayer: $('cloud-layer'),
    cloudSource: $('cloud-source'), cloudReset: $('cloud-reset'), cloudHint: $('cloud-hint'),
    view3dJump: $('view-3d-jump'),
    overlayToggle: $('overlay-toggle'),
    mPath: $('m-path'), mGoal: $('m-goal'),
    mBtStage: $('m-bt-stage'), mBtMission: $('m-bt-mission'), btStage: $('bt-stage'),
    mapGuard: $('map-guard'), mapGuardState: $('map-guard-state'),
    goalTimeout: $('goal-timeout'), missionContinue: $('mission-continue'),
    missionExportJson: $('mission-export-json'), missionExportCsv: $('mission-export-csv'),
    mapRefresh: $('map-refresh'), mapOpsState: $('map-ops-state'),
    goalYaw: $('goal-yaw'), canvas: $('map-canvas'), mapMeta: $('map-meta'),
    modeGoal: $('mode-goal'), modeStart: $('mode-start'), send: $('send'),
    sendAll: $('send-all'), btSend: $('bt-send'), btCancel: $('bt-cancel'),
    clear: $('clear'),
    goals: $('goals').querySelector('tbody'), log: $('log'),
    rates: $('rates').querySelector('tbody'), mBridge: $('m-bridge'), mMission: $('m-mission'),
    mMaster: $('m-master'), mTf: $('m-tf'), tfTree: $('tf-tree'),
    refresh: $('refresh-ros'), rosapiState: $('rosapi-state'),
    rosNodes: $('ros-nodes'), rosTopics: $('ros-topics'),
    vMax: $('v-max'), wMax: $('w-max'), vVal: $('v-val'), wVal: $('w-val'),
    deadman: $('deadman'), estop: $('estop'), unlock: $('unlock'), estopState: $('estop-state'),
    agentUrl: $('agent-url'), agentRefresh: $('agent-refresh'), agentState: $('agent-state'),
    stackList: $('stack-list'), stackLog: $('stack-log'),
    scenarioSelect: $('scenario-select'), scenarioCase: $('scenario-case'),
    scenarioOrchestrator: $('scenario-orchestrator'), scenarioAlgorithm: $('scenario-algorithm'),
    scenarioRoleMapping: $('scenario-role-mapping'),
    scenarioRoleLocalization: $('scenario-role-localization'),
    scenarioRoleLocal: $('scenario-role-local'),
    scenarioTree: $('scenario-tree'), scenarioMode: $('scenario-mode'),
    scenarioWindow: $('scenario-window'), scenarioPort: $('scenario-port'),
    scenarioTimeout: $('scenario-timeout'), scenarioDispatch: $('scenario-dispatch'),
    scenarioRefresh: $('scenario-refresh'), scenarioMeta: $('scenario-meta'),
    scenarioLog: $('scenario-log'),
    p4SuiteRun: $('p4-suite-run'), p4SuiteRefresh: $('p4-suite-refresh'),
    p4SuiteState: $('p4-suite-state'), p4SuiteMeta: $('p4-suite-meta'),
    p4SuiteLog: $('p4-suite-log'),
    r5Summary: $('r5-summary'), r5Verdict: $('r5-verdict'),
    r5ExitLatest: $('r5-exit-latest'), r5MatrixLatest: $('r5-matrix-latest'),
    r5Generation: $('r5-generation'), r5GateRun: $('r5-gate-run'),
    r5MatrixRun: $('r5-matrix-run'), r5Refresh: $('r5-refresh'),
    r5State: $('r5-state'), r5RunMeta: $('r5-run-meta'),
    r5Runs: $('r5-runs') ? $('r5-runs').querySelector('tbody') : null,
    r5Log: $('r5-log'),
    fixedTaskSelect: $('fixed-task-select'), fixedTaskParams: $('fixed-task-params'),
    fixedTaskDispatch: $('fixed-task-dispatch'), fixedTaskRefresh: $('fixed-task-refresh'),
    fixedTaskState: $('fixed-task-state'), fixedTaskMeta: $('fixed-task-meta'),
    fixedTaskRunMeta: $('fixed-task-run-meta'), fixedTaskLog: $('fixed-task-log'),
    freeScene: $('free-scene-select'), freeBtTree: $('free-bt-tree'),
    freeVisualize: $('free-visualize'), freeAlgMapping: $('free-alg-mapping'),
    freeAlgLocalization: $('free-alg-localization'), freeAlgGlobal: $('free-alg-global'),
    freeAlgLocal: $('free-alg-local'), freeInitialPose: $('free-initial-pose'),
    freeGoalPose: $('free-goal-pose'), freeRandomInitial: $('free-random-initial'),
    freeRandomGoal: $('free-random-goal'), freeDispatch: $('free-dispatch'),
    freeRefresh: $('free-refresh'), freeState: $('free-state'), freeMeta: $('free-meta'),
    freeRunMeta: $('free-run-meta'), freeLog: $('free-log'),
    vizBackend: $('viz-backend'), foxgloveGuide: $('foxglove-guide'),
    foxgloveWs: $('foxglove-ws'),
  };

  const BT_STAGES = [
    ['wait_goal', '等目标'], ['request_path', '请求路径'], ['wait_path', '等路径'],
    ['follow_path', '跟随路径'], ['wait_arrival', '等到点'], ['dwell_at_goal', '到点停留'],
    ['stop_after_success', '停止'], ['recovery_on_failure', '失败恢复'],
  ];

  const TOPIC_SPECS = [
    { topic: '/cmd_vel', type: 'geometry_msgs/Twist', label: '/cmd_vel', expect: 20 },
    { topic: '/nav/3d/global/path', type: 'nav_msgs/Path', label: '/nav/3d/global/path', expect: 0 },
    { topic: '/nav/local/trajectory', type: 'nav_msgs/Path', label: '/nav/local/trajectory', expect: 10 },
    { topic: '/nav/local/pose', type: 'geometry_msgs/PoseStamped', label: '/nav/local/pose', expect: 20 },
    { topic: '/tf', type: 'tf2_msgs/TFMessage', label: '/tf', expect: 20 },
    { topic: '/tf_static', type: 'tf2_msgs/TFMessage', label: '/tf_static', expect: 0 },
    { topic: '/nav/bt/status', type: 'std_msgs/String', label: '/nav/bt/status', expect: 2 },
  ];
  const AD_TOPICS = [
    ['/nav/3d/global/start', 'geometry_msgs/PoseStamped'],
    ['/nav/bt/goal', 'geometry_msgs/PoseStamped'],
    ['/nav/bt/cancel', 'std_msgs/String'],
    ['/nav/bt/goal_mission', 'std_msgs/String'],
    ['/robot/teleop/app_cmd_vel', 'geometry_msgs/Twist'],
    ['/robot/safety/estop_cmd_vel', 'geometry_msgs/Twist'],
  ];
  const TELEOP_TOPIC = '/robot/teleop/app_cmd_vel';
  const ESTOP_TOPIC = '/robot/safety/estop_cmd_vel';

  let bridge = null;
  let online = false;
  let maps = [];
  let stackSnapshot = [];
  let current = null;
  let mapImage = null;
  let view = null;
  let goals = [];
  let start = null;
  let selected = -1;
  let clickMode = 'goal';
  let estopLatched = false;
  let teleop = { active: false, v: 0, w: 0, last: 0, holding: false };
  const rates = Object.create(null);
  const tfPairs = new Map();
  let tfCount = 0;
  let cloud = { points: [], colors: [], zmin: 0, zmax: 1, yaw: -0.9, pitch: 0.55, dist: 10,
                center: [0, 0, 0], fitPending: true, mode: 'map', note: '' };
  let live = { enabled: false, topic: null, count: 0, points: 0, last: 0, window: 0 };
  let scene = { id: '', boxes: [], meshes: [], bounds: null, triCount: 0, layer: 'both',
                cache: Object.create(null) };
  let worldIndex = [];
  let serverVox = { enabled: false, timer: null, meta: null, stamp: null, fetching: false,
                    points: 0, error: '', stale: false };
  let clientIdentity = { local: null, checked: false, reason: '' };
  let clientRoleTimer = null;
  let robotCloudLast = 0;
  let overlay = { enabled: true, global: null, local: null, tf: Object.create(null), robot: null };
  let mission = { active: false, queue: [], index: -1, goal: null, sentAt: 0, sentSecs: 0,
                  pathM: 0, lastPose: null, error: null,
                  timeoutS: 60, continueOnFail: false,
                  btSentSeq: 0, btHandledSeq: null };
  let btStatus = { text: '', parsed: null };

  // ---------------------------------------------------------------- utilities
  function log(message, cls) {
    const stamp = new Date().toLocaleTimeString('zh-CN', { hour12: false });
    const line = document.createElement('div');
    if (cls) line.className = cls;
    line.textContent = '[' + stamp + '] ' + message;
    el.log.appendChild(line);
    while (el.log.childNodes.length > 200) el.log.removeChild(el.log.firstChild);
    el.log.scrollTop = el.log.scrollHeight;
  }
  function fmt(value, digits) {
    return value == null || !isFinite(value) ? '—' : Number(value).toFixed(digits == null ? 3 : digits);
  }
  function stamp() {
    const t = Date.now() / 1000;
    return { secs: Math.floor(t), nsecs: Math.round((t - Math.floor(t)) * 1e9) };
  }
  function poseStamped(x, y, z, yaw) {
    const h = yaw * Math.PI / 180.0;
    return {
      header: { frame_id: 'map', stamp: stamp() },
      pose: {
        position: { x: x, y: y, z: z },
        orientation: { x: 0, y: 0, z: Math.sin(h / 2), w: Math.cos(h / 2) },
      },
    };
  }
  function twist(v, w) {
    return { linear: { x: v, y: 0, z: 0 }, angular: { x: 0, y: 0, z: w } };
  }
  function isFormTarget(target) {
    return ['INPUT', 'SELECT', 'TEXTAREA', 'BUTTON'].indexOf(target && target.tagName) >= 0;
  }

  // ---------------------------------------------------------------- rosbridge
  function connect() {
    const url = el.bridgeUrl.value.trim();
    if (!url) { log('先填 rosbridge 地址', 'err'); return; }
    if (bridge) bridge.close();
    bridge = new RosBridge(url, {
      open: onOpen, close: onClose, status: onStatus,
    });
    bridge.connect();
    setBridge('连接中…', '');
    log('连接 ' + url);
  }
  function onOpen() {
    online = true;
    setBridge('已连接', 'on');
    el.mBridge.textContent = '已连接';
    log('rosbridge 已连接', 'ok');
    AD_TOPICS.forEach(([topic, type]) => {
      try { bridge.advertise(topic, type); } catch (e) { log('advertise 失败 ' + topic + ': ' + e.message, 'err'); }
    });
    setupSubscriptions();
    refreshRosapi();
  }
  function onClose() {
    online = false;
    setBridge('已断开', 'err');
    el.mBridge.textContent = '已断开';
    stopTeleop(false);
    if (live.enabled) stopLiveCloud(false);
    log('rosbridge 断开', 'err');
    const url = el.bridgeUrl.value.trim();
    if (url) setTimeout(() => {
      if (!online && el.bridgeUrl.value.trim() === url) {
        log('自动重连 ' + url);
        connect();
      }
    }, 5000);
  }
  function onStatus(state) {
    if (state === 'error') setBridge('连接错误', 'err');
    if (state === 'offline') setBridge('未连接', '');
  }
  function setBridge(text, cls) {
    el.bridgeStatus.textContent = text;
    el.bridgeStatus.className = 'pill ' + cls;
  }
  function taskKey() {
    try { return crypto.randomUUID(); } catch (e) { return 'k-' + Date.now() + '-' + Math.random().toString(16).slice(2); }
  }
  async function apiTask(request) {
    try {
      const response = await fetch('api/tasks', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(request),
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) {
        log('任务 API 拒绝: ' + (payload.error || ('HTTP ' + response.status)), 'err');
        return null;
      }
      log('任务 ' + payload.task.task_id + (payload.duplicate ? '（重复请求已去重）' : '') +
          ' gen=' + payload.task.generation, 'ok');
      return payload.task;
    } catch (e) {
      log('任务 API 失败: ' + e.message, 'err');
      return null;
    }
  }
  function taskMap() {
    return { id: (current && current.id) || 'live',
             version: (current && (current.version || current.hash)) || 1 };
  }
  function pub(topic, type, msg) {
    if (!bridge || !online) { log('未连接，丢弃 ' + topic, 'err'); return false; }
    try { bridge.publish(topic, type, msg); return true; }
    catch (e) { log('publish 失败 ' + topic + ': ' + e.message, 'err'); return false; }
  }

  // ---------------------------------------------------------------- map / mission
  async function refreshMaps(preserve) {
    const response = await fetch('assets/data/maps.json', { cache: 'no-store' });
    if (!response.ok) throw new Error('HTTP ' + response.status);
    const payload = await response.json();
    const previous = preserve || (current ? current.id : null);
    maps = payload.maps || [];
    if (!maps.length) {
      el.mapSelect.innerHTML = '';
      el.mapMeta.textContent = '没有可用地图/参考预览';
      return;
    }
    el.mapSelect.innerHTML = maps.map((m) =>
      '<option value="' + m.id + '">' + escapeHtml(m.label) + '</option>').join('');
    let target = maps.some((m) => m.id === previous) ? previous : null;
    if (!target) target = maps.some((m) => m.id === 'two_floor_nav') ? 'two_floor_nav' : maps[0].id;
    el.mapSelect.value = target;
    selectMap(target);
    const supports = maps.filter((m) => m.kind === 'support_map').length;
    const refs = maps.filter((m) => m.kind === 'reference_preview').length;
    log('地图/参考预览 ' + maps.length + ' 项（支撑图 ' + supports + '｜只读参考预览 ' + refs +
        '）｜ HEAD ' + (payload.git_head || '—'));
  }
  async function loadMaps() {
    try {
      await refreshMaps(null);
    } catch (e) {
      el.mapMeta.textContent = '地图库加载失败：' + e.message;
      log('地图库加载失败：' + e.message, 'err');
    }
  }
  function mapOps(text, cls) {
    el.mapOpsState.textContent = text;
    el.mapOpsState.className = 'pill ' + (cls || '');
  }
  async function refreshMapLibrary() {
    mapOps('刷新中…');
    try {
      const response = await fetch(agentBase() + '/api/maps/refresh', { method: 'POST' });
      const payload = await response.json();
      if (!payload.ok) throw new Error(payload.error || payload.output || 'agent 失败');
      await refreshMaps(current ? current.id : null);
      mapOps('地图库已刷新', 'on');
    } catch (error) {
      mapOps('刷新失败', 'err');
      const hint = /Failed to fetch|NetworkError/i.test(error.message)
        ? '（agent 不可达，检查 ' + agentBase() + ' 与 LITE3_AGENT_BIND）' : '';
      log('地图库刷新失败：' + error.message + hint, 'err');
    }
  }
  function selectMap(id) {
    if (mission.active) stopMission('切换地图');
    current = maps.find((m) => m.id === id) || null;
    goals = []; start = null; selected = -1;
    el.mapGuard.checked = false;
    checkMapGuard();
    if (!current) return;
    selectWorldForMap(current);
    paintGoals();
    const img = new Image();
    img.onload = () => { mapImage = img; draw(); updateMeta(); updateSurfaces(); updateMissionState(); };
    loadCloud(current);
    img.onerror = () => { mapImage = null; el.mapMeta.textContent = '预览图加载失败：' + current.preview; };
    img.src = current.preview;
  }
  function updateMeta() {
    if (!current) return;
    const kindLabel = current.kind === 'reference_preview' ? '参考预览 · 只读（非规划底图）' :
      (current.kind === 'support_map' ? '支撑图（可作目标底图）' : current.kind);
    const parts = [
      '<span>类型 <b>' + escapeHtml(kindLabel) + '</b></span>',
      '<span>尺寸 <b>' + current.width + '×' + current.height + '</b></span>',
      '<span>分辨率 <b>' + current.resolution + ' m/px</b></span>',
      '<span>原点 <b>' + current.origin.slice(0, 2).map((v) => Number(v).toFixed(2)).join(', ') + '</b></span>',
    ];
    if (current.world) parts.push('<span>world <b>' + escapeHtml(current.world) + '</b></span>');
    if (current.z_range) parts.push('<span>z <b>' + current.z_range[0] + '…' + current.z_range[1] + ' m</b></span>');
    if (current.surfaces) parts.push('<span>支撑面 <b>' + current.surfaces.length + '</b></span>');
    const files = (current.files || []).map((f) =>
      '<a href="../' + escapeHtml(f) + '" target="_blank" rel="noopener">' +
      escapeHtml(f.split('/').pop()) + '</a>').join(' · ');
    if (files) parts.push('<span>证据 ' + files + '</span>');
    el.mapMeta.innerHTML = parts.join('');
    updateMissionState();
  }
  function updateSurfaces() {
    const surfaces = (current && current.surfaces) || [];
    el.surface.innerHTML = '';
    if (!surfaces.length) {
      el.surface.innerHTML = '<option value="">固定 z</option>';
      el.surface.disabled = true;
      return;
    }
    el.surface.disabled = false;
    el.surface.innerHTML = '<option value="custom">自定义 z</option>' + surfaces.map((s) =>
      '<option value="' + escapeHtml(s.id) + '">' + escapeHtml(s.id) + ' · z=' + s.z + '</option>').join('');
  }
  function surfaceZ() {
    if (!current || !current.surfaces) return 0;
    const value = el.surface.value;
    if (!value || value === 'custom') return parseFloat(el.goalZ.value) || 0;
    const surface = current.surfaces.find((s) => s.id === value);
    return surface ? Number(surface.z) : parseFloat(el.goalZ.value) || 0;
  }
  function draw() {
    const canvas = el.canvas;
    const ctx = canvas.getContext('2d');
    ctx.imageSmoothingEnabled = false;
    ctx.fillStyle = '#04080d';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    if (!mapImage) return;
    const scale = Math.min(canvas.width / mapImage.width, canvas.height / mapImage.height);
    const ox = (canvas.width - mapImage.width * scale) / 2;
    const oy = (canvas.height - mapImage.height * scale) / 2;
    view = { scale: scale, ox: ox, oy: oy };
    ctx.drawImage(mapImage, ox, oy, mapImage.width * scale, mapImage.height * scale);
    // 1 m scale bar
    if (current) {
      const bar = Math.max(12, scale * (1 / current.resolution));
      ctx.strokeStyle = 'rgba(220,235,245,.75)';
      ctx.fillStyle = 'rgba(220,235,245,.75)';
      ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(ox + 12, oy + 16); ctx.lineTo(ox + 12 + bar, oy + 16); ctx.stroke();
      ctx.font = '12px ui-monospace,monospace';
      ctx.fillText('1 m', ox + 12, oy + 31);
    }
    paintOverlay(ctx);
    paintGoals(ctx);
  }
  function mapToPixel(x, y) {
    if (!current || !mapImage || !view) return null;
    const px = (x - current.origin[0]) / current.resolution;
    const py = current.height - (y - current.origin[1]) / current.resolution;
    return { x: view.ox + px * view.scale, y: view.oy + py * view.scale };
  }
  function pixelToMap(cx, cy) {
    if (!current || !mapImage || !view) return null;
    const px = (cx - view.ox) / view.scale;
    const py = (cy - view.oy) / view.scale;
    if (px < 0 || py < 0 || px > current.width || py > current.height) return null;
    return {
      x: current.origin[0] + px * current.resolution,
      y: current.origin[1] + (current.height - py) * current.resolution,
    };
  }
  function paintOverlay(ctx) {
    if (!overlay.enabled || !view || !current) return;
    paintPath(ctx, overlay.global, '#4cc9f0', 1.8);
    paintPath(ctx, overlay.local, '#ffb703', 1.5);
    if (overlay.robot) {
      const p = mapToPixel(overlay.robot.x, overlay.robot.y);
      if (p) {
        ctx.beginPath(); ctx.arc(p.x, p.y, 6, 0, Math.PI * 2);
        ctx.fillStyle = '#7bf1a8'; ctx.fill();
        ctx.strokeStyle = '#04121c'; ctx.lineWidth = 1.5; ctx.stroke();
        ctx.beginPath(); ctx.moveTo(p.x, p.y);
        ctx.lineTo(p.x + Math.cos(overlay.robot.yaw) * 14,
                   p.y - Math.sin(overlay.robot.yaw) * 14);
        ctx.strokeStyle = '#7bf1a8'; ctx.lineWidth = 2; ctx.stroke();
      }
    }
  }
  function paintPath(ctx, message, color, width) {
    const poses = message && message.poses;
    if (!poses || !poses.length) return;
    let started = false;
    ctx.beginPath();
    poses.forEach((pose) => {
      const position = (pose.pose && pose.pose.position) || pose.position;
      if (!position) return;
      const p = mapToPixel(position.x, position.y);
      if (!p) return;
      if (!started) { ctx.moveTo(p.x, p.y); started = true; } else { ctx.lineTo(p.x, p.y); }
    });
    if (!started) return;
    ctx.strokeStyle = color; ctx.lineWidth = width; ctx.globalAlpha = 0.85;
    ctx.stroke(); ctx.globalAlpha = 1;
  }
  function rotateQ(q, v) {
    const x = q.x, y = q.y, z = q.z, w = q.w == null ? 1 : q.w;
    const t = [2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])];
    return [v[0] + w * t[0] + y * t[2] - z * t[1],
            v[1] + w * t[1] + z * t[0] - x * t[2],
            v[2] + w * t[2] + x * t[1] - y * t[0]];
  }
  function applyTF(tf, p) {
    const t = tf.translation || { x: 0, y: 0, z: 0 };
    const q = tf.rotation || { x: 0, y: 0, z: 0, w: 1 };
    const r = rotateQ(q, p);
    return [r[0] + (t.x || 0), r[1] + (t.y || 0), r[2] + (t.z || 0)];
  }
  function quatMul(a, b) {
    const ax = a.x || 0, ay = a.y || 0, az = a.z || 0, aw = a.w == null ? 1 : a.w;
    const bx = b.x || 0, by = b.y || 0, bz = b.z || 0, bw = b.w == null ? 1 : b.w;
    return {
      x: aw * bx + ax * bw + ay * bz - az * by,
      y: aw * by - ax * bz + ay * bw + az * bx,
      z: aw * bz + ax * by - ay * bx + az * bw,
      w: aw * bw - ax * bx - ay * by - az * bz,
    };
  }
  function quatYaw(q) {
    return Math.atan2(2 * ((q.w || 0) * (q.z || 0) + (q.x || 0) * (q.y || 0)),
                      1 - 2 * ((q.y || 0) * (q.y || 0) + (q.z || 0) * (q.z || 0)));
  }
  function computeRobot() {
    const start = 'map', goal = 'base_link';
    const edges = Object.keys(overlay.tf).map((key) => key.split('|'));
    const queue = [[start, []]];
    const seen = new Set([start]);
    let chain = null;
    while (queue.length) {
      const item = queue.shift();
      if (item[0] === goal) { chain = item[1]; break; }
      edges.forEach((edge) => {
        if (edge[0] === item[0] && !seen.has(edge[1])) {
          seen.add(edge[1]);
          queue.push([edge[1], item[1].concat([overlay.tf[edge[0] + '|' + edge[1]]])]);
        }
      });
    }
    if (!chain) { overlay.robot = null; requestRobotCloudDraw(); return; }
    let p = [0, 0, 0];
    let q = { x: 0, y: 0, z: 0, w: 1 };
    for (let i = chain.length - 1; i >= 0; i--) {
      p = applyTF(chain[i], p);
      q = quatMul(chain[i].rotation || { x: 0, y: 0, z: 0, w: 1 }, q);
    }
    overlay.robot = { x: p[0], y: p[1], z: p[2], yaw: quatYaw(q) };
    requestRobotCloudDraw();
  }
  function paintGoals(ctx) {
    if (!ctx) { draw(); return; }
    if (!view || !current) return;
    const circle = (x, y, color, label) => {
      ctx.beginPath(); ctx.arc(x, y, 7, 0, Math.PI * 2);
      ctx.fillStyle = color; ctx.fill();
      ctx.strokeStyle = '#04121c'; ctx.lineWidth = 1.5; ctx.stroke();
      if (label != null) {
        ctx.fillStyle = '#04121c';
        ctx.font = 'bold 10px ui-monospace,monospace';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(String(label), x, y + 0.5);
        ctx.textAlign = 'start'; ctx.textBaseline = 'alphabetic';
      }
    };
    if (start) {
      const p = mapToPixel(start.x, start.y);
      if (p) { circle(p.x, p.y, '#7bf1a8', 'S'); }
    }
    goals.forEach((goal, index) => {
      const p = mapToPixel(goal.x, goal.y);
      if (!p) return;
      if (index === selected) {
        ctx.beginPath(); ctx.arc(p.x, p.y, 11, 0, Math.PI * 2);
        ctx.strokeStyle = '#ffb703'; ctx.lineWidth = 2; ctx.stroke();
      }
      circle(p.x, p.y, '#4cc9f0', index + 1);
    });
  }
  function updateMissionState() {
    const name = current ? current.id : '—';
    el.mMission.textContent = name + ' ｜ ' + goals.length + ' 目标' + (start ? ' ｜ 有起点' : '');
    if (!mission.active) {
      el.mGoal.textContent = '空闲';
    } else {
      const goal = mission.goal;
      el.mGoal.textContent = (mission.index + 1) + '/' + goals.length +
        (goal ? ' · ' + goal.state + ' · ' + fmt(mission.error, 2) + ' m' : ' · 等待');
    }
  }

  // ---------------------------------------------------------------- 3D point preview
  function scenePrimitiveCount() { return scene.boxes.length + scene.meshes.length; }
  function solidVisible() { return scenePrimitiveCount() > 0 && scene.layer !== 'cloud'; }
  function cloudVisible() { return scene.layer !== 'solid'; }
  function updateCloudSummary() {
    const parts = [];
    if (solidVisible()) {
      parts.push('实体 ' + scene.boxes.length + ' box' +
        (scene.triCount ? ' / ' + scene.triCount + ' 面' : ''));
    }
    if (cloudVisible() && cloud.points.length) parts.push('点云 ' + cloud.points.length + ' 点');
    if (cloudVisible() && cloud.note) parts.push(cloud.note);
    parts.push('拖拽旋转 / 滚轮缩放');
    el.cloudSummary.textContent = '3D 场景 · ' + parts.join(' · ');
  }
  function pointBounds(points) {
    if (!points.length) return null;
    let minx = Infinity, miny = Infinity, minz = Infinity;
    let maxx = -Infinity, maxy = -Infinity, maxz = -Infinity;
    points.forEach((p) => {
      minx = Math.min(minx, p[0]); maxx = Math.max(maxx, p[0]);
      miny = Math.min(miny, p[1]); maxy = Math.max(maxy, p[1]);
      minz = Math.min(minz, p[2]); maxz = Math.max(maxz, p[2]);
    });
    return [minx, miny, minz, maxx, maxy, maxz];
  }
  function unionBounds(a, b) {
    if (!a) return b ? b.slice() : null;
    if (!b) return a.slice();
    return [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.min(a[2], b[2]),
            Math.max(a[3], b[3]), Math.max(a[4], b[4]), Math.max(a[5], b[5])];
  }
  function fitView(force) {
    if (!force && !cloud.fitPending) return;
    let bounds = null;
    if (solidVisible()) {
      bounds = scene.bounds;
    } else if (cloudVisible()) {
      bounds = pointBounds(cloud.points);
    }
    if (overlay.robot && !bounds) {
      const robot = overlay.robot;
      const z = Number.isFinite(robot.z) ? robot.z : 0.15;
      bounds = [robot.x, robot.y, z - 0.1, robot.x, robot.y, z + 0.6];
    }
    if (!bounds) return;
    cloud.center = [(bounds[0] + bounds[3]) / 2, (bounds[1] + bounds[4]) / 2,
                    (bounds[2] + bounds[5]) / 2];
    const span = Math.max(bounds[3] - bounds[0], bounds[4] - bounds[1],
                          bounds[5] - bounds[2], 1.0);
    cloud.dist = span * 1.5;
    cloud.fitPending = false;
  }
  function loadCloud(map) {
    if (serverVox.enabled) { drawCloud(); return; }
    if (live.enabled) { drawCloud(); return; }
    cloud.points = [];
    cloud.colors = [];
    cloud.mode = 'map';
    cloud.note = map && map.points3d ? '' : '该地图无点云样本';
    cloud.fitPending = true;
    updateCloudSummary();
    drawCloud();
    if (!map || !map.points3d) return;
    fetch(map.points3d, { cache: 'no-store' }).then((response) => {
      if (!response.ok) throw new Error('HTTP ' + response.status);
      return response.json();
    }).then((payload) => {
      if (serverVox.enabled || live.enabled) return;
      const points = payload.points || [];
      if (!points.length) return;
      let zmin = Infinity, zmax = -Infinity;
      points.forEach((p) => {
        if (p[2] < zmin) zmin = p[2];
        if (p[2] > zmax) zmax = p[2];
      });
      cloud.points = points;
      cloud.colors = [];
      cloud.zmin = payload.z_range ? payload.z_range[0] : zmin;
      cloud.zmax = payload.z_range ? payload.z_range[1] : zmax;
      cloud.mode = 'map';
      cloud.note = '';
      cloud.fitPending = true;
      updateCloudSummary();
      drawCloud();
    }).catch((error) => {
      cloud.note = '点云加载失败：' + error.message;
      updateCloudSummary();
      drawCloud();
    });
  }
  async function loadWorldIndex() {
    try {
      const response = await fetch('assets/data/worlds/worlds.json', { cache: 'no-store' });
      if (!response.ok) throw new Error('HTTP ' + response.status);
      const payload = await response.json();
      worldIndex = payload.worlds || [];
      const keep = el.worldScene.value;
      el.worldScene.innerHTML = '<option value="">不加载实体</option>' + worldIndex.map((world) =>
        '<option value="' + escapeHtml(world.id) + '">' + escapeHtml(world.label) +
        '（' + world.boxes + ' box' + (world.triangles ? ' / ' + world.triangles + ' 面' : '') +
        '）</option>').join('');
      if (keep && worldIndex.some((world) => world.id === keep)) el.worldScene.value = keep;
    } catch (error) {
      log('实体世界索引加载失败：' + error.message, 'err');
    }
  }
  function applyWorldScene(id, payload) {
    scene.id = id;
    scene.boxes = payload.boxes || [];
    scene.meshes = payload.meshes || [];
    scene.bounds = payload.bounds || null;
    scene.triCount = scene.meshes.reduce((total, mesh) => total + (mesh.faces || []).length, 0);
    cloud.fitPending = true;
    updateCloudSummary();
    drawCloud();
    const skipped = payload.stats && payload.stats.skipped ? payload.stats.skipped.length : 0;
    log('实体世界 ' + id + '：' + scene.boxes.length + ' box / ' + scene.triCount + ' 面' +
        (skipped ? '（跳过 ' + skipped + ' 项）' : ''), 'ok');
  }
  async function loadWorldScene(id) {
    if (!id) {
      scene.id = ''; scene.boxes = []; scene.meshes = []; scene.bounds = null;
      scene.triCount = 0; cloud.fitPending = true;
      updateCloudSummary(); drawCloud();
      return;
    }
    if (scene.cache[id]) { applyWorldScene(id, scene.cache[id]); return; }
    try {
      const entry = worldIndex.find((world) => world.id === id);
      const url = entry ? entry.file : 'assets/data/worlds/' + id + '.json';
      const response = await fetch(url, { cache: 'no-store' });
      if (!response.ok) throw new Error('HTTP ' + response.status);
      const payload = await response.json();
      scene.cache[id] = payload;
      applyWorldScene(id, payload);
    } catch (error) {
      log('实体世界加载失败：' + error.message, 'err');
    }
  }
  function worldForMap(map) {
    if (!map || !worldIndex.length) return '';
    if (map.world_id && worldIndex.some((world) => world.id === map.world_id)) {
      return map.world_id;
    }
    const text = String(map.world || '').toLowerCase();
    if (!text || text.includes('真机')) return '';
    const exact = worldIndex.slice()
      .sort((a, b) => b.id.length - a.id.length)
      .find((world) => text.includes(world.id.toLowerCase()));
    if (exact) return exact.id;
    if (text.includes('m1')) return 'm1_world';
    if (text.includes('nist')) return 'nist_stairs_120_s020x170';
    if (text.includes('stair_lab') || text.includes('stairstudy') || text.includes('test_yard')) return 'test_yard';
    return '';
  }
  function selectWorldForMap(map) {
    const id = worldForMap(map);
    el.worldScene.value = id;
    loadWorldScene(id);
  }
  function cloudColour(t) {
    t = Math.max(0, Math.min(1, t));
    const stops = [[0, [30, 60, 140]], [.3, [30, 170, 190]], [.55, [80, 200, 90]],
                   [.78, [230, 200, 60]], [1, [230, 80, 60]]];
    for (let i = 0; i < stops.length - 1; i++) {
      if (t <= stops[i + 1][0]) {
        const f = (t - stops[i][0]) / (stops[i + 1][0] - stops[i][0]);
        return stops[i][1].map((v, j) => Math.round(v + (stops[i + 1][1][j] - v) * f));
      }
    }
    return stops[stops.length - 1][1];
  }
  function applyBoxMatrix(matrix, point) {
    const [x, y, z] = point;
    return [
      matrix[0] * x + matrix[1] * y + matrix[2] * z + matrix[3],
      matrix[4] * x + matrix[5] * y + matrix[6] * z + matrix[7],
      matrix[8] * x + matrix[9] * y + matrix[10] * z + matrix[11],
    ];
  }
  const LIGHT = (() => {
    const v = [0.35, -0.55, 0.76];
    const n = Math.hypot(v[0], v[1], v[2]) || 1;
    return [v[0] / n, v[1] / n, v[2] / n];
  })();
  const BOX_FACES = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4],
                     [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]];
  function shadeColour(colour, intensity) {
    const rgb = Array.isArray(colour) && colour.length >= 3 ? colour : [0.6, 0.62, 0.68];
    const scale = Math.max(0, Math.min(1.25, intensity));
    return 'rgb(' + rgb.slice(0, 3).map((v) =>
      Math.max(0, Math.min(255, Math.round(v * 255 * scale)))).join(',') + ')';
  }
  function drawCloud() {
    const canvas = el.cloudCanvas;
    const ctx = canvas.getContext('2d');
    const width = canvas.width, height = canvas.height;
    ctx.fillStyle = '#04080d';
    ctx.fillRect(0, 0, width, height);
    const showSolid = solidVisible();
    const showCloud = cloudVisible() && cloud.points.length > 0;
    const showRobot = !!overlay.robot;
    if (!showSolid && !showCloud && !showRobot) {
      ctx.fillStyle = '#8899ab';
      ctx.font = '12px ui-monospace,monospace';
      const message = scene.layer === 'solid'
        ? '未加载实体世界；在“世界”下拉框选择 m1 / 楼梯 / two_floor。'
        : (scenePrimitiveCount() ? '该图层没有点云；切到“点云 + 实体”或“仅实体”。'
                                 : '该地图没有 3D 点云样本；可加载实体世界或订阅实时点云。');
      ctx.fillText(message, 16, 24);
      return;
    }
    fitView(false);
    const [cx, cy, cz] = cloud.center;
    const dist = cloud.dist;
    const cp = [cx + dist * Math.cos(cloud.yaw) * Math.cos(cloud.pitch),
                cy + dist * Math.sin(cloud.yaw) * Math.cos(cloud.pitch),
                cz + dist * Math.sin(cloud.pitch)];
    const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
    const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
                             a[0] * b[1] - a[1] * b[0]];
    const norm = (a) => { const n = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / n, a[1] / n, a[2] / n]; };
    const forward = norm([cx - cp[0], cy - cp[1], cz - cp[2]]);
    const right = norm(cross(forward, [0, 0, 1]));
    const up = cross(right, forward);
    const focal = Math.min(width, height) * 0.9;
    const project = (point) => {
      const v = [point[0] - cp[0], point[1] - cp[1], point[2] - cp[2]];
      const zc = dot(v, forward);
      if (zc <= 0.05) return null;
      return { x: width / 2 + focal * dot(v, right) / zc,
               y: height / 2 - focal * dot(v, up) / zc, z: zc };
    };

    if (showSolid) {
      const bounds = scene.bounds || [-5, -5, 0, 5, 5, 2];
      const x0 = Math.floor(bounds[0] / 5) * 5 - 2;
      const x1 = Math.ceil(bounds[3] / 5) * 5 + 2;
      const y0 = Math.floor(bounds[1] / 5) * 5 - 2;
      const y1 = Math.ceil(bounds[4] / 5) * 5 + 2;
      const step = Math.max(x1 - x0, y1 - y0) > 40 ? 2 : 1;
      for (let x = x0; x <= x1; x += step) {
        const a = project([x, y0, 0]), b = project([x, y1, 0]);
        if (!a || !b) continue;
        ctx.strokeStyle = Math.abs(x % 5) < 1e-6 ? '#1b2c3b' : '#101c26';
        ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
      }
      for (let y = y0; y <= y1; y += step) {
        const a = project([x0, y, 0]), b = project([x1, y, 0]);
        if (!a || !b) continue;
        ctx.strokeStyle = Math.abs(y % 5) < 1e-6 ? '#1b2c3b' : '#101c26';
        ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
      }
    }

    const items = [];
    let robotScreen = null;
    const addFace = (worldPoints, colour) => {
      const projected = worldPoints.map(project);
      if (projected.some((point) => !point)) return;
      const centroid = [0, 0, 0];
      worldPoints.forEach((point) => {
        centroid[0] += point[0] / worldPoints.length;
        centroid[1] += point[1] / worldPoints.length;
        centroid[2] += point[2] / worldPoints.length;
      });
      const normal = norm(cross(sub(worldPoints[1], worldPoints[0]),
                                sub(worldPoints[2], worldPoints[0])));
      const intensity = 0.35 + 0.65 * Math.abs(dot(normal, LIGHT));
      items.push({
        kind: 'face',
        depth: dot(sub(centroid, cp), forward),
        pts: projected,
        colour: shadeColour(colour, intensity),
      });
    };
    if (showSolid) {
      scene.boxes.forEach((box) => {
        const half = [box.size[0] / 2, box.size[1] / 2, box.size[2] / 2];
        const corners = [
          [-half[0], -half[1], -half[2]], [half[0], -half[1], -half[2]],
          [half[0], half[1], -half[2]], [-half[0], half[1], -half[2]],
          [-half[0], -half[1], half[2]], [half[0], -half[1], half[2]],
          [half[0], half[1], half[2]], [-half[0], half[1], half[2]],
        ].map((point) => applyBoxMatrix(box.matrix, point));
        BOX_FACES.forEach((face) => addFace(face.map((index) => corners[index]), box.color));
      });
      scene.meshes.forEach((mesh) => {
        mesh.faces.forEach((face) => {
          const points = face.map((index) => mesh.vertices[index]);
          if (points.length === 3 && points.every(Boolean)) addFace(points, mesh.color);
        });
      });
    }
    if (showCloud) {
      const zspan = Math.max(cloud.zmax - cloud.zmin, 1e-3);
      cloud.points.forEach((point, index) => {
        const screen = project(point);
        if (!screen) return;
        let colour;
        if (cloud.colors[index]) {
          const rgb = cloud.colors[index];
          colour = 'rgb(' + rgb[0] + ',' + rgb[1] + ',' + rgb[2] + ')';
        } else {
          colour = 'rgb(' + cloudColour((point[2] - cloud.zmin) / zspan).join(',') + ')';
        }
        items.push({ kind: 'point', depth: screen.z, x: screen.x, y: screen.y, colour: colour });
      });
    }
    if (showRobot) {
      const robot = overlay.robot;
      const z = Number.isFinite(robot.z) ? robot.z : 0.15;
      const yaw = Number.isFinite(robot.yaw) ? robot.yaw : 0;
      const cosYaw = Math.cos(yaw), sinYaw = Math.sin(yaw);
      const local = (lx, ly, lz) => [
        robot.x + cosYaw * lx - sinYaw * ly,
        robot.y + sinYaw * lx + cosYaw * ly,
        z + lz,
      ];
      const robotBox = (cx, cy, cz, sx, sy, sz, colour) => {
        const half = [sx / 2, sy / 2, sz / 2];
        const corners = [
          [-half[0], -half[1], -half[2]], [half[0], -half[1], -half[2]],
          [half[0], half[1], -half[2]], [-half[0], half[1], -half[2]],
          [-half[0], -half[1], half[2]], [half[0], -half[1], half[2]],
          [half[0], half[1], half[2]], [-half[0], half[1], half[2]],
        ].map((p) => local(cx + p[0], cy + p[1], cz + p[2]));
        BOX_FACES.forEach((face) => addFace(face.map((index) => corners[index]), colour));
      };
      robotBox(0, 0, 0, 0.42, 0.31, 0.22, [0.98, 0.65, 0.16]);
      robotBox(0.23, 0, 0.02, 0.08, 0.20, 0.10, [0.98, 0.35, 0.18]);
      robotBox(0, 0, 0.225, 0.05, 0.05, 0.23, [0.65, 0.85, 0.95]);
      const arrowZ = Math.max(0.02, z - 0.13);
      const arrowStart = project([robot.x, robot.y, arrowZ]);
      const arrowTip = project(local(0.55, 0, arrowZ - z));
      if (arrowStart && arrowTip) {
        ctx.strokeStyle = '#7bf1a8';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(arrowStart.x, arrowStart.y);
        ctx.lineTo(arrowTip.x, arrowTip.y);
        ctx.stroke();
      }
      const label = project(local(0, 0, 0.55));
      robotScreen = {
        center: project(local(0, 0, 0)),
        heading: project(local(0.8, 0, 0)),
        top: project(local(0, 0, 0.8)),
        label: label,
      };
    }
    items.sort((a, b) => b.depth - a.depth);
    items.forEach((item) => {
      if (item.kind === 'point') {
        ctx.fillStyle = item.colour;
        ctx.fillRect(item.x - 0.9, item.y - 0.9, 1.8, 1.8);
        return;
      }
      ctx.beginPath();
      ctx.moveTo(item.pts[0].x, item.pts[0].y);
      for (let i = 1; i < item.pts.length; i++) ctx.lineTo(item.pts[i].x, item.pts[i].y);
      ctx.closePath();
      ctx.fillStyle = item.colour;
      ctx.strokeStyle = item.colour;
      ctx.lineWidth = 0.6;
      ctx.fill();
      ctx.stroke();
    });

    if (robotScreen) {
      if (robotScreen.center && robotScreen.heading) {
        ctx.strokeStyle = '#7bf1a8';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(robotScreen.center.x, robotScreen.center.y);
        ctx.lineTo(robotScreen.heading.x, robotScreen.heading.y);
        ctx.stroke();
      }
      if (robotScreen.center && robotScreen.top) {
        ctx.strokeStyle = 'rgba(255,209,102,.7)';
        ctx.lineWidth = 1;
        ctx.setLineDash([3, 3]);
        ctx.beginPath();
        ctx.moveTo(robotScreen.center.x, robotScreen.center.y);
        ctx.lineTo(robotScreen.top.x, robotScreen.top.y);
        ctx.stroke();
        ctx.setLineDash([]);
      }
      if (robotScreen.center) {
        ctx.beginPath();
        ctx.arc(robotScreen.center.x, robotScreen.center.y, 10, 0, Math.PI * 2);
        ctx.strokeStyle = '#ffd166';
        ctx.lineWidth = 2;
        ctx.stroke();
        ctx.fillStyle = 'rgba(255,209,102,.18)';
        ctx.fill();
        ctx.fillStyle = '#ffd166';
        ctx.font = 'bold 11px ui-monospace,monospace';
        ctx.fillText('载体', robotScreen.center.x + 13, robotScreen.center.y - 8);
      }
    }

    ctx.fillStyle = 'rgba(220,235,245,.78)';
    ctx.font = '11px ui-monospace,monospace';
    const z0 = showCloud && cloud.points.length ? cloud.zmin : (scene.bounds ? scene.bounds[2] : 0);
    const z1 = showCloud && cloud.points.length ? cloud.zmax : (scene.bounds ? scene.bounds[5] : 1);
    const layers = [];
    if (showSolid) layers.push(scene.boxes.length + ' box / ' + scene.triCount + ' 面');
    if (showCloud) layers.push(cloud.points.length + ' pts');
    const layerName = { both: '点云+实体', solid: '仅实体', cloud: '仅点云' }[scene.layer] || scene.layer;
    ctx.fillText('z ' + z0.toFixed(2) + '…' + z1.toFixed(2) + ' m · ' + layers.join(' + ') +
                 ' · ' + layerName, 10, 18);
    ctx.fillStyle = 'rgba(255,209,102,.9)';
    ctx.fillText(overlay.robot
      ? '载体 x=' + overlay.robot.x.toFixed(2) + ' y=' + overlay.robot.y.toFixed(2) +
        ' z=' + (Number.isFinite(overlay.robot.z) ? overlay.robot.z.toFixed(2) : '—') +
        '（Gazebo 方盒载体，无腿）'
      : '载体位姿：未收到 TF map→base_link', 10, 34);
    if (cloud.mode === 'server' && cloud.note) {
      ctx.fillStyle = 'rgba(255,179,191,.85)';
      ctx.fillText(cloud.note, 10, 50);
    }
  }
  function bindCloud() {
    const canvas = el.cloudCanvas;
    let drag = null;
    canvas.addEventListener('pointerdown', (event) => {
      drag = { x: event.clientX, y: event.clientY };
      canvas.setPointerCapture(event.pointerId);
      canvas.style.cursor = 'grabbing';
    });
    canvas.addEventListener('pointermove', (event) => {
      if (!drag) return;
      const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
      drag = { x: event.clientX, y: event.clientY };
      cloud.yaw -= dx * 0.008;
      cloud.pitch = Math.max(0.08, Math.min(1.45, cloud.pitch + dy * 0.006));
      drawCloud();
    });
    const end = () => { drag = null; canvas.style.cursor = 'grab'; };
    canvas.addEventListener('pointerup', end);
    canvas.addEventListener('pointercancel', end);
    canvas.addEventListener('wheel', (event) => {
      event.preventDefault();
      cloud.dist *= Math.exp(event.deltaY * 0.0015);
      drawCloud();
    }, { passive: false });
    el.cloudWrap.addEventListener('toggle', () => { if (el.cloudWrap.open) drawCloud(); });
    el.view3dJump.addEventListener('click', () => {
      showTab('gazebo');
      el.cloudWrap.open = true;
      el.cloudWrap.scrollIntoView({ behavior: 'smooth', block: 'center' });
      drawCloud();
    });
    el.cloudReset.addEventListener('click', () => {
      fitView(true);
      drawCloud();
    });
    el.cloudLayer.addEventListener('change', () => {
      scene.layer = el.cloudLayer.value;
      cloud.fitPending = true;
      updateCloudSummary();
      drawCloud();
    });
    el.worldScene.addEventListener('change', () => loadWorldScene(el.worldScene.value));
    el.cloudSource.addEventListener('change', () => {
      if (el.cloudSource.value === 'server') startServerVoxels();
      else stopServerVoxels();
    });
    el.cloudLive.addEventListener('click', () => {
      if (serverVox.enabled) {
        log('当前是服务端体素源；先切回“浏览器抽稀”再订阅 rosbridge', 'err');
        return;
      }
      if (live.enabled) stopLiveCloud(); else startLiveCloud();
    });
    el.cloudTopic.addEventListener('change', () => {
      if (live.enabled) { stopLiveCloud(false); startLiveCloud(); }
    });
    el.vizBackend.addEventListener('change', () => applyVizMode(el.vizBackend.value, true));
  }
  function setLiveState(text, cls) {
    el.cloudLiveState.textContent = text;
    el.cloudLiveState.className = 'pill ' + (cls || '');
  }
  function startLiveCloud() {
    if (serverVox.enabled) { log('当前是服务端体素源；先切回“浏览器抽稀”', 'err'); return; }
    if (!bridge || !online) { log('rosbridge 未连接，不能订阅实时点云', 'err'); return; }
    const topic = el.cloudTopic.value;
    live.enabled = true;
    live.topic = topic;
    live.count = 0; live.points = 0; live.last = 0; live.window = performance.now();
    try {
      bridge.subscribe(topic, 'sensor_msgs/PointCloud2', onLiveCloud, 500);
    } catch (error) {
      log('订阅 ' + topic + ' 失败：' + error.message, 'err');
      live.enabled = false;
      return;
    }
    el.cloudLive.textContent = '停止实时点云';
    setLiveState('等待点云', '');
    el.cloudLiveRate.textContent = '';
    el.cloudWrap.open = true;
    cloud.points = [];
    cloud.colors = [];
    cloud.mode = 'live';
    cloud.note = topic === '/rslidar_points' ? '原始点云为传感器系，与实体叠加仅示意' : '';
    cloud.fitPending = true;
    updateCloudSummary();
    drawCloud();
    setTimeout(() => {
      if (live.enabled && !live.points) {
        const hint = live.topic === '/cloud_registered'
          ? '无消息：先启 mapping_m1（依赖 world 栈），或改用 /rslidar_points'
          : '无消息：先启一个 Gazebo world 栈（sim_m1）';
        setLiveState(live.topic === '/cloud_registered' ? '无消息 · 需 mapping_m1' : '无消息 · 需 world 栈', 'err');
        log(hint, 'err');
      }
    }, 4000);
  }
  function stopLiveCloud(restore) {
    if (live.topic && bridge) {
      try { bridge.unsubscribe(live.topic); } catch (error) {}
    }
    live.enabled = false;
    live.topic = null;
    el.cloudLive.textContent = '订阅实时点云';
    setLiveState('离线', '');
    el.cloudLiveRate.textContent = '';
    cloud.mode = 'map';
    cloud.note = '';
    if (restore !== false) loadCloud(current); else drawCloud();
  }
  function onLiveCloud(msg) {
    live.count += 1;
    live.last = performance.now();
    const fields = msg.fields || [];
    const find = (name) => fields.findIndex((field) => field.name === name);
    const ix = find('x'), iy = find('y'), iz = find('z');
    const n = (msg.width || 0) * (msg.height || 1);
    if (ix < 0 || iy < 0 || iz < 0 || !n || !msg.data) return;
    const step = msg.point_step;
    if (!step) return;
    let bytes;
    if (typeof msg.data === 'string') {
      const binary = atob(msg.data);
      bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
    } else {
      bytes = Uint8Array.from(msg.data);
    }
    const view = new DataView(bytes.buffer);
    const stride = Math.max(1, Math.floor(n / 8000));
    const points = [];
    let zmin = Infinity, zmax = -Infinity;
    for (let i = 0; i < n; i += stride) {
      const offset = i * step;
      const x = view.getFloat32(offset + fields[ix].offset, true);
      const y = view.getFloat32(offset + fields[iy].offset, true);
      const z = view.getFloat32(offset + fields[iz].offset, true);
      if (!isFinite(x) || !isFinite(y) || !isFinite(z)) continue;
      points.push([x, y, z]);
      if (z < zmin) zmin = z;
      if (z > zmax) zmax = z;
    }
    if (!points.length) return;
    const first = !cloud.points.length || cloud.mode !== 'live';
    const frame = msg.header && msg.header.frame_id;
    cloud.points = points;
    cloud.colors = [];
    cloud.zmin = zmin; cloud.zmax = zmax;
    cloud.mode = 'live';
    cloud.note = live.topic === '/rslidar_points'
      ? '原始点云为传感器系，与实体叠加仅示意'
      : (frame && frame !== 'map' && frame !== 'world'
        ? '帧 ' + frame + '：与实体叠加仅示意' : '');
    if (first) cloud.fitPending = true;
    live.points = points.length;
    setLiveState('实时', 'on');
    el.cloudLiveRate.textContent = points.length + ' pts · ' + live.count + ' msg';
    updateCloudSummary();
    drawCloud();
  }
  function setServerControls(enabled) {
    el.cloudTopic.disabled = enabled;
    el.cloudLive.disabled = enabled;
  }
  function startServerVoxels() {
    if (live.enabled) stopLiveCloud(false);
    serverVox.enabled = true;
    serverVox.stamp = null;
    serverVox.points = 0;
    serverVox.error = '';
    serverVox.stale = false;
    setServerControls(true);
    setLiveState('服务端等待', '');
    cloud.note = '';
    updateCloudSummary();
    el.cloudWrap.open = true;
    if (serverVox.timer) clearInterval(serverVox.timer);
    serverVox.timer = setInterval(pollServerVoxels, 600);
    pollServerVoxels();
    log('服务端体素源已启用；先启动 voxel_stream 栈，或等待已有快照', 'ok');
  }
  function stopServerVoxels() {
    if (serverVox.timer) clearInterval(serverVox.timer);
    serverVox.timer = null;
    serverVox.enabled = false;
    setServerControls(false);
    setLiveState('离线', '');
    el.cloudLiveRate.textContent = '';
    cloud.colors = [];
    cloud.note = '';
    loadCloud(current);
  }
  async function pollServerVoxels() {
    if (!serverVox.enabled || serverVox.fetching) return;
    serverVox.fetching = true;
    try {
      const metaResponse = await fetch(agentBase() + '/api/voxels/meta', { cache: 'no-store' });
      if (!metaResponse.ok) {
        throw new Error(metaResponse.status === 404
          ? '无快照（先启动 voxel_stream 栈）' : 'HTTP ' + metaResponse.status);
      }
      const meta = await metaResponse.json();
      serverVox.meta = meta;
      if (serverVox.stamp !== meta.stamp || serverVox.points !== meta.count) {
        const binaryResponse = await fetch(agentBase() + '/api/voxels/latest', { cache: 'no-store' });
        if (!binaryResponse.ok) throw new Error('二进制 HTTP ' + binaryResponse.status);
        const parsed = parseVoxelBinary(await binaryResponse.arrayBuffer());
        const first = serverVox.stamp == null || !cloud.points.length;
        serverVox.stamp = meta.stamp;
        serverVox.points = parsed.points.length;
        cloud.points = parsed.points;
        cloud.colors = parsed.colors;
        cloud.zmin = parsed.zmin;
        cloud.zmax = parsed.zmax;
        cloud.mode = 'server';
        cloud.note = parsed.frame && parsed.frame !== 'map' && parsed.frame !== 'world'
          ? '帧 ' + parsed.frame + '：与实体叠加仅示意'
          : '';
        if (first) cloud.fitPending = true;
        updateCloudSummary();
        drawCloud();
      }
      const age = meta.written ? Math.max(0, Date.now() / 1000 - meta.written) : null;
      if (age != null && age > 3) {
        setLiveState('快照 ' + age.toFixed(1) + ' s', 'err');
        if (!serverVox.stale) {
          serverVox.stale = true;
          log('服务端体素快照已 ' + age.toFixed(1) + ' s 未更新（voxel_stream 已停？）', 'err');
        }
      } else {
        serverVox.stale = false;
        setLiveState('服务端 ' + meta.count + ' 点', 'on');
      }
      el.cloudLiveRate.textContent = 'leaf ' + meta.leaf + ' m · ' +
        (age == null ? '—' : age.toFixed(1) + ' s') + (meta.source ? ' · ' + meta.source : '');
      serverVox.error = '';
    } catch (error) {
      setLiveState('服务端离线', 'err');
      if (serverVox.error !== error.message) {
        serverVox.error = error.message;
        log('服务端体素：' + error.message, 'err');
      }
    } finally {
      serverVox.fetching = false;
    }
  }
  function parseVoxelBinary(buffer) {
    const view = new DataView(buffer);
    const magic = String.fromCharCode(view.getUint8(0), view.getUint8(1),
                                      view.getUint8(2), view.getUint8(3));
    if (magic !== 'V8VX') throw new Error('体素快照 magic 不符');
    const count = view.getUint32(8, true);
    const frameLength = view.getUint16(48, true);
    const frameEnd = 50 + frameLength;
    if (buffer.byteLength < frameEnd + count * 16) throw new Error('体素快照长度不足');
    const frame = new TextDecoder('utf-8').decode(new Uint8Array(buffer, 50, frameLength));
    const points = new Array(count);
    const colors = new Array(count);
    let zmin = Infinity, zmax = -Infinity;
    for (let i = 0; i < count; i++) {
      const offset = frameEnd + i * 16;
      const x = view.getFloat32(offset, true);
      const y = view.getFloat32(offset + 4, true);
      const z = view.getFloat32(offset + 8, true);
      points[i] = [x, y, z];
      colors[i] = [view.getUint8(offset + 12), view.getUint8(offset + 13),
                   view.getUint8(offset + 14)];
      if (z < zmin) zmin = z;
      if (z > zmax) zmax = z;
    }
    return {
      points: points,
      colors: colors,
      frame: frame,
      zmin: isFinite(zmin) ? zmin : 0,
      zmax: isFinite(zmax) ? zmax : 1,
    };
  }

  // ---------------------------------------------------------------- goal editing
  function canvasPoint(event) {
    const rect = el.canvas.getBoundingClientRect();
    const cx = (event.clientX - rect.left) * el.canvas.width / rect.width;
    const cy = (event.clientY - rect.top) * el.canvas.height / rect.height;
    return pixelToMap(cx, cy);
  }
  function isReferenceMap() {
    return !!(current && (current.navigable === false || current.kind === 'reference_preview'));
  }
  function addGoal(point) {
    if (isReferenceMap()) {
      log('当前是参考预览（非规划底图，只读），不可添加目标；请选支撑图（two_floor_nav / nist_stairs）', 'err');
      return;
    }
    if (mission.active) { log('任务运行中不能加目标；先取消任务', 'err'); return; }
    const goal = {
      x: point.x, y: point.y, z: surfaceZ(),
      yaw: parseFloat(el.goalYaw.value) || 0, state: '待发',
    };
    goals.push(goal);
    selected = goals.length - 1;
    renderGoals();
    paintGoals();
    updateMissionState();
    log('加目标 #' + goals.length + ' (' + fmt(goal.x, 2) + ', ' + fmt(goal.y, 2) + ', z=' + fmt(goal.z, 2) + ')');
  }
  function setStart(point) {
    if (isReferenceMap()) {
      log('当前是参考预览（非规划底图，只读），不可设起点；请选支撑图', 'err');
      return;
    }
    if (mission.active) { log('任务运行中不能改起点；先取消任务', 'err'); return; }
    start = {
      x: point.x, y: point.y, z: surfaceZ(),
      yaw: parseFloat(el.goalYaw.value) || 0,
    };
    renderGoals();
    paintGoals();
    updateMissionState();
    publishStart(true);
  }
  function renderGoals() {
    const rows = [];
    if (start) {
      rows.push('<tr data-start="1"><td>S</td><td>起点</td><td>' + fmt(start.x, 3) + '</td><td>' +
        fmt(start.y, 3) + '</td><td>' + fmt(start.z, 2) + '</td><td>' + fmt(start.yaw, 1) +
        '</td><td>已设</td><td>—</td><td>—</td><td>—</td></tr>');
    }
    goals.forEach((goal, index) => {
      rows.push('<tr data-index="' + index + '"' + (index === selected ? ' class="sel"' : '') +
        '><td>' + (index + 1) + '</td><td>目标</td><td>' + fmt(goal.x, 3) + '</td><td>' +
        fmt(goal.y, 3) + '</td><td>' + fmt(goal.z, 2) + '</td><td>' + fmt(goal.yaw, 1) +
        '</td><td>' + escapeHtml(goal.state) + '</td>' +
        '<td>' + (goal.metrics && goal.metrics.duration != null ? goal.metrics.duration.toFixed(1) + ' s' : '—') + '</td>' +
        '<td>' + (goal.metrics && goal.metrics.path != null ? goal.metrics.path.toFixed(2) + ' m' : '—') + '</td>' +
        '<td>' + (goal.metrics && goal.metrics.error != null ? goal.metrics.error.toFixed(2) + ' m' : '—') + '</td></tr>');
    });
    el.goals.innerHTML = rows.join('') || '<tr><td colspan="10" style="color:#8899ab">还没有目标；在地图上点击添加</td></tr>';
  }
  function publishStart(fromClick) {
    if (!start) return;
    apiTask({ type: 'start3d', idempotency_key: taskKey(), generation: 1,
              map: taskMap(),
              start: { x: start.x, y: start.y, z: start.z || 0, yaw: start.yaw || 0 } })
      .then((task) => { if (task) log((fromClick ? '设起点并' : '') + '提交 3D 起点到任务 API', 'ok'); });
  }
  function goalOwner() {
    const owner = stackSnapshot.find((stack) =>
      stack.goal_authority === '3d' && stack.state === 'running');
    return owner ? owner.name : null;
  }
  function publishGoal(goal) {
    if (isReferenceMap()) {
      goal.state = '失败';
      log('参考预览只读（非规划底图），不支持下发目标', 'err');
      return false;
    }
    if (!goalOwner()) {
      goal.state = '失败';
      log('3D 目标写入权在 bt_console；先启动作业栈“行为树控制台”或 SCAN 栈', 'err');
      return false;
    }
    const goalRequest = { type: 'goal3d', idempotency_key: taskKey(), generation: 1,
              map: taskMap(),
              goal: { x: goal.x, y: goal.y, z: goal.z || 0, yaw: goal.yaw || 0,
                      surface_id: (goal.surface_id || (current && current.surface_id) || 'auto') } };
    if (start) goalRequest.start = { x: start.x, y: start.y, z: start.z || 0, yaw: start.yaw || 0 };
    else log('提示：3D 未设起点，规划器可能用当前位姿；可先“设起点”', 'err');
    apiTask(goalRequest);
    goal.state = '已交任务 API';
    log('提交 3D 目标 /nav/bt/goal 到任务 API z=' + fmt(goal.z, 2) + '（服务端身份/幂等/审计）', 'ok');
    return true;
  }
  function guardHint(action) {
    if (isReferenceMap()) return '当前是参考预览（非规划底图，只读），请先选支撑图再' + action;
    const mapWorld = current && current.world ? current.world : '—';
    return '先确认“地图与运行 world 一致”再' + action +
      '（地图 world：' + mapWorld + '；作业栈 world 见右栏，无运行 world 时不要勾选）';
  }
  function sendSelected() {
    if (mission.active) { log('任务运行中不能单发；先取消任务', 'err'); return; }
    if (selected < 0 || !goals[selected]) { log('先在地图上加一个目标', 'err'); return; }
    if (!el.mapGuard.checked) { log(guardHint('发送'), 'err'); return; }
    publishGoal(goals[selected]);
    renderGoals();
  }
  function sendAll() {
    if (mission.active) stopMission('重新启动');
    if (!goals.length) { log('没有目标', 'err'); return; }
    if (!el.mapGuard.checked) { log(guardHint('发任务'), 'err'); return; }
    mission.active = true;
    mission.queue = goals;
    mission.index = 0;
    mission.goal = null;
    mission.timeoutS = Math.max(10, parseFloat(el.goalTimeout.value) || 60);
    mission.continueOnFail = !!el.missionContinue.checked;
    goals.forEach((goal) => { goal.state = '待发'; goal.metrics = {}; });
    log('任务开始：' + goals.length + ' 目标 ｜ 目标接口 3D（/nav/bt/goal）' +
        ' ｜ 逐目标超时 ' + mission.timeoutS + ' s ｜ 失败' +
        (mission.continueOnFail ? '继续' : '停止'));
    log('到点判据＝BT /nav/bt/status 回执（可视化载体位姿只用于统计，不再判到点）');
    sendMissionGoal();
  }
  function sendMissionGoal() {
    if (!mission.active) return;
    if (mission.index >= goals.length) { finishMission('全部结束'); return; }
    const goal = goals[mission.index];
    mission.goal = goal;
    mission.sentAt = performance.now();
    mission.sentSecs = Date.now() / 1000;
    mission.btSentSeq = btStatus.parsed ? btStatus.parsed.current_seq : 0;
    mission.btHandledSeq = null;
    mission.pathM = 0;
    mission.lastPose = null;
    mission.arrivalSince = 0;
    mission.error = null;
    goal.state = '发送中';
    goal.metrics = {};
    renderGoals();
    updateMissionState();
    if (!publishGoal(goal)) { missionGoalDone(false, '发送失败'); return; }
    goal.state = '发送中';
    renderGoals();
    log('任务目标 ' + (mission.index + 1) + '/' + goals.length + ' 发送 (' +
        fmt(goal.x, 2) + ', ' + fmt(goal.y, 2) + ')');
  }
  function missionTick() {
    if (!mission.active || !mission.goal) return;
    const now = performance.now();
    if (now - mission.sentAt > mission.timeoutS * 1000) {
      missionGoalDone(false, '超时'); return;
    }
    const robot = overlay.robot;
    if (robot) {
      if (mission.lastPose) {
        mission.pathM += Math.hypot(robot.x - mission.lastPose.x, robot.y - mission.lastPose.y);
      }
      mission.lastPose = { x: robot.x, y: robot.y };
      const goal = mission.goal;
      mission.error = Math.hypot(goal.x - robot.x, goal.y - robot.y);
      // Arrival is owned by the BT /nav/bt/status events.  The visualised
      // carrier pose is used for metrics only, never as a verdict.
    }
    updateMissionState();
  }
  function missionGoalDone(ok, reason) {
    if (!mission.goal) return;
    const goal = mission.goal;
    const duration = (performance.now() - mission.sentAt) / 1000;
    goal.state = ok ? '成功' : (reason === '超时' ? '超时' : '失败');
    goal.metrics = { duration: duration, path: mission.pathM, error: mission.error };
    mission.goal = null;
    mission.arrivalSince = 0;
    renderGoals();
    updateMissionState();
    log('任务目标 ' + (mission.index + 1) + ' ' + goal.state + '：' + reason +
        ' ｜ 耗时 ' + duration.toFixed(1) + ' s ｜ 路径 ' + mission.pathM.toFixed(2) +
        ' m ｜ 终点误差 ' + fmt(mission.error, 2) + ' m', ok ? 'ok' : 'err');
    if (ok || mission.continueOnFail) {
      mission.index += 1;
      if (mission.index < goals.length) {
        setTimeout(() => { if (mission.active) sendMissionGoal(); }, 500);
      } else {
        finishMission('全部结束');
      }
    } else {
      finishMission('失败停止');
    }
  }
  function finishMission(reason) {
    const wasActive = mission.active;
    mission.active = false;
    mission.queue = [];
    mission.goal = null;
    mission.index = -1;
    mission.lastPose = null;
    mission.btSentSeq = 0;
    mission.btHandledSeq = null;
    renderGoals();
    updateMissionState();
    if (wasActive) log('任务结束：' + reason);
  }
  function stopMission(reason) {
    if (!mission.active) return;
    if (mission.goal) {
      mission.goal.state = '取消';
      mission.goal.metrics = {
        duration: (performance.now() - mission.sentAt) / 1000,
        path: mission.pathM, error: mission.error,
      };
    }
    mission.active = false;
    mission.goal = null;
    mission.index = -1;
    mission.queue = [];
    mission.lastPose = null;
    mission.btSentSeq = 0;
    mission.btHandledSeq = null;
    renderGoals();
    updateMissionState();
    log('任务停止：' + reason, 'err');
  }
  function requestRobotCloudDraw() {
    if (!el.cloudWrap || !el.cloudWrap.open) return;
    const now = performance.now();
    if (now - robotCloudLast < 200) return;
    robotCloudLast = now;
    drawCloud();
  }
  function setRobotPose(x, y, yaw, z) {
    overlay.robot = { x: x, y: y, z: z == null ? 0 : z, yaw: yaw == null ? 0 : yaw };
    requestRobotCloudDraw();
  }
  function updateTargetControls() {
    const readOnly = !current || isReferenceMap();
    [el.send, el.sendAll, el.btSend, el.modeStart].forEach((button) => {
      if (button) button.disabled = readOnly;
    });
    if (el.mapGuard) el.mapGuard.disabled = readOnly;
  }
  function checkMapGuard() {
    updateTargetControls();
    if (!current) {
      el.mapGuardState.textContent = '未选地图';
      el.mapGuardState.className = 'pill';
      return;
    }
    if (isReferenceMap()) {
      el.mapGuard.checked = false;
      el.mapGuardState.textContent = '参考预览：只读（非规划底图），不参与目标';
      el.mapGuardState.className = 'pill err';
      return;
    }
    el.mapGuardState.textContent = '支撑图：请人工确认与运行 world 一致';
    el.mapGuardState.className = 'pill';
  }

  // ---------------------------------------------------------------- stack lifecycle (host agent)
  function agentBase() {
    const value = (el.agentUrl.value || '').trim().replace(/\/$/, '');
    return value || ('http://' + (location.hostname || '127.0.0.1') + ':8780');
  }
  function setClientRole(local, reason) {
    const known = local === true || local === false;
    clientIdentity.local = known ? local : null;
    clientIdentity.checked = known;
    clientIdentity.reason = reason || '';
    document.body.classList.toggle('local', local === true);
    document.body.classList.toggle('remote', local === false);
    document.body.classList.toggle('unknown', !known);
    el.clientRole.textContent = local === true ? '客户端：本机' :
      (local === false ? '客户端：远程 · 本机功能锁定' : '客户端：未知 · 本机功能锁定');
    el.clientRole.className = 'pill ' + (local === true ? 'on' : 'err');
    el.localRoleHint.textContent = local === true ? '本机可用' : '远程锁定';
    el.localNote.textContent = local === true
      ? '本机可用：以下命令在宿主桌面/终端执行。'
      : '远程锁定：以下命令只能在宿主桌面/终端执行；远程请用任务台。';
  }
  async function loadClientRole() {
    if (clientRoleTimer) { clearTimeout(clientRoleTimer); clientRoleTimer = null; }
    try {
      const response = await fetch(agentBase() + '/api/whoami', { cache: 'no-store' });
      if (!response.ok) throw new Error('HTTP ' + response.status);
      const payload = await response.json();
      const local = payload.local === true ? true : payload.local === false ? false : null;
      const changed = clientIdentity.local !== local || clientIdentity.reason !== (payload.reason || '');
      setClientRole(local, payload.reason || '');
      if (changed) {
        log('客户端身份：' + (local === true ? '本机' : local === false ? '远程' : '未知') +
            '（' + (payload.reason || '?') + (payload.client ? ' · ' + payload.client : '') + '）',
            local === true ? 'ok' : '');
      }
    } catch (error) {
      setClientRole(null, 'agent 不可达');
      clientRoleTimer = setTimeout(loadClientRole, 5000);
    }
  }
  function setAgentState(text, cls) {
    el.agentState.textContent = text;
    el.agentState.className = 'pill ' + (cls || '');
  }
  async function refreshStacks() {
    try {
      const response = await fetch(agentBase() + '/api/stacks', { cache: 'no-store' });
      if (!response.ok) throw new Error('HTTP ' + response.status);
      const payload = await response.json();
      stackSnapshot = payload.stacks || [];
      setAgentState('agent 在线', 'on');
      renderStacks(stackSnapshot);
    } catch (error) {
      setAgentState('agent 未连接', 'err');
      el.stackList.innerHTML = '<div class="stack-empty">agent 未连接（' +
        escapeHtml(agentBase()) + '）：先运行 <code>bash subprojects/console/console/start_agent.sh</code></div>';
    }
  }
  function renderStacks(stacks) {
    if (!stacks.length) {
      el.stackList.innerHTML = '<div class="stack-empty">白名单为空</div>';
      return;
    }
    el.stackList.innerHTML = stacks.map((stack) => {
      const stateText = stack.state === 'running' ? '运行中' :
        stack.state === 'stopped' ? '已停止' : stack.state;
      const stateClass = 'pill stack-' + escapeHtml(stack.state);
      const locked = stack.local_only && clientIdentity.local !== true;
      const choices = stack.world_choices || [];
      const selectedWorld = stack.selected_world || stack.world || '';
      const worldSelect = choices.length
        ? '<select data-world="' + escapeHtml(stack.name) + '" title="Gazebo world"' +
          (locked || stack.state === 'running' ? ' disabled' : '') + '>' +
          choices.map((choice) => '<option value="' + escapeHtml(choice.file) + '"' +
            (choice.file === selectedWorld ? ' selected' : '') + '>' +
            escapeHtml(choice.label) + '</option>').join('') + '</select>'
        : '';
      return '<div class="stack-row">' +
        '<div class="stack-meta"><b>' + escapeHtml(stack.label) + '</b>' +
        '<span>' + escapeHtml(stack.description || '') + '</span>' +
        '<span>' + escapeHtml(stack.notes || '') +
        (stack.world ? ' ｜ world：' + escapeHtml(stack.selected_world || stack.world) : '') +
        (stack.requires && stack.requires.length ? ' ｜ 依赖：' + escapeHtml(stack.requires.join(', ')) : '') +
        '</span></div>' +
        '<div class="stack-actions"><span class="' + stateClass + '">' + escapeHtml(stateText) + '</span>' +
        (locked ? '<span class="pill err">仅本机</span>' : '') + worldSelect +
        '<button data-stack="' + escapeHtml(stack.name) + '" data-action="start"' +
        (locked || stack.state === 'running' ? ' disabled' : '') + '>启动</button>' +
        '<button data-stack="' + escapeHtml(stack.name) + '" data-action="stop"' +
        (locked || stack.state !== 'running' ? ' disabled' : '') + '>停止</button>' +
        '<button data-stack="' + escapeHtml(stack.name) + '" data-action="log">日志</button>' +
        '</div></div>';
    }).join('');
  }
  async function stackAction(name, action, world) {
    if (action === 'log') {
      try {
        const response = await fetch(agentBase() + '/api/stacks/' + encodeURIComponent(name) + '/log?tail=80');
        const payload = await response.json();
        el.stackLog.textContent = payload.log || '（空日志）';
      } catch (error) {
        el.stackLog.textContent = '日志读取失败：' + error.message;
      }
      return;
    }
    el.stackLog.textContent = '请求 ' + action + ' ' + name +
      (world ? ' world=' + world : '') + ' …';
    try {
      const options = { method: 'POST' };
      if (action === 'start' && world) {
        options.headers = { 'Content-Type': 'application/json' };
        options.body = JSON.stringify({ world: world });
      }
      const response = await fetch(agentBase() + '/api/stacks/' + encodeURIComponent(name) + '/' + action,
        options);
      const payload = await response.json();
      el.stackLog.textContent = (payload.message || payload.error || '') + '\n';
      await refreshStacks();
      if (action === 'start') {
        const logResponse = await fetch(agentBase() + '/api/stacks/' + encodeURIComponent(name) + '/log?tail=40');
        const logPayload = await logResponse.json();
        el.stackLog.textContent += (logPayload.log || '').slice(-2000);
      }
    } catch (error) {
      el.stackLog.textContent = action + ' 失败：' + error.message;
    }
  }
  function bindStacks() {
    el.agentUrl.value = 'http://' + (location.hostname || '127.0.0.1') + ':8780';
    el.agentRefresh.addEventListener('click', refreshStacks);
    el.agentUrl.addEventListener('change', () => {
      refreshStacks();
      loadClientRole();
    });
    el.stackList.addEventListener('click', (event) => {
      const button = event.target.closest('button[data-stack]');
      if (!button) return;
      const row = button.closest('.stack-row');
      const worldSelect = row ? row.querySelector('select[data-world]') : null;
      stackAction(button.dataset.stack, button.dataset.action,
                  worldSelect ? worldSelect.value : '');
    });
    setInterval(refreshStacks, 4000);
    refreshStacks();
  }

  // ---------------------------------------------------------------- viz backend
  // 网页内建 / Foxglove 二选一。Foxglove 模式停网页侧重载，只留 /nav/bt/status。
  const VIZ_HEAVY_TOPICS = TOPIC_SPECS.map((spec) => spec.topic)
    .filter((topic) => topic !== '/nav/bt/status');
  let vizMode = 'web';

  function applyVizMode(mode, userAction) {
    vizMode = mode === 'foxglove' ? 'foxglove' : 'web';
    try { localStorage.setItem('lite3-viz-mode', vizMode); } catch (e) {}
    const fox = vizMode === 'foxglove';
    el.vizBackend.value = vizMode;
    if (el.cloudWrap) el.cloudWrap.hidden = fox;
    el.foxgloveGuide.hidden = !fox;
    const url = (el.bridgeUrl.value ||
                 ('ws://' + (location.hostname || '127.0.0.1') + ':9090')).trim();
    el.foxgloveWs.textContent = url;
    if (!userAction) return;
    if (fox) {
      if (serverVox.enabled) stopServerVoxels();
      if (live.enabled) stopLiveCloud(false);
      if (bridge && online) {
        VIZ_HEAVY_TOPICS.forEach((topic) => {
          try { bridge.unsubscribe(topic); } catch (e) {}
        });
      }
      fetch(agentBase() + '/api/stacks/voxel_stream/stop', { method: 'POST' })
        .catch(() => {});
      log('已切到 Foxglove：停服务端体素流/实时点云/3D 与重载订阅（保留 /nav/bt/status）；'
          + 'rosbridge 保持给 Foxglove 用', 'ok');
    } else {
      if (bridge && online) setupSubscriptions();
      log('已切回网页内建可视化；体素流如需请到作业栈重启 voxel_stream', 'ok');
    }
  }

  function setupSubscriptions() {
    TOPIC_SPECS.forEach((spec) => {
      if (vizMode === 'foxglove' && VIZ_HEAVY_TOPICS.indexOf(spec.topic) >= 0) return;
      rates[spec.topic] = { count: 0, last: 0, window: performance.now() };
      try {
        bridge.subscribe(spec.topic, spec.type, (msg) => onTopic(spec.topic, msg));
      } catch (e) { log('subscribe 失败 ' + spec.topic + ': ' + e.message, 'err'); }
    });
    renderRates();
  }
  function onTopic(topic, msg) {
    const rate = rates[topic];
    if (!rate) return;
    rate.count += 1;
    rate.last = performance.now();
    if (topic === '/nav/local/pose') {
      if (msg.pose && msg.pose.position) {
        setRobotPose(msg.pose.position.x, msg.pose.position.y,
                     quatYaw(msg.pose.orientation), msg.pose.position.z);
        draw();
      }
    } else if (topic === '/tf' || topic === '/tf_static') {
      tfCount += 1;
      (msg.transforms || []).forEach((transform) => {
        const parent = String(transform.header && transform.header.frame_id || '').replace(/^\//, '');
        const child = String(transform.child_frame_id || '').replace(/^\//, '');
        if (parent && child) {
          tfPairs.set(parent + '→' + child, true);
          overlay.tf[parent + '|' + child] = transform.transform || {};
        }
      });
      el.mTf.textContent = tfPairs.size + ' 对（' + tfCount + ' 条消息）';
      el.tfTree.textContent = Array.from(tfPairs.keys()).sort().slice(0, 120).join('\n') || '（尚无 TF）';
      computeRobot();
      draw();
    } else if (topic === '/nav/3d/global/path') {
      overlay.global = msg;
      updatePathState();
      draw();
    } else if (topic === '/nav/local/trajectory') {
      overlay.local = msg;
      updatePathState();
      draw();
    } else if (topic === '/nav/bt/status') {
      onBtStatus(msg);
    }
  }
  function onBtStatus(msg) {
    const text = msg && typeof msg.data === 'string' ? msg.data : '';
    btStatus.text = text;
    const parsed = window.MissionEvents.parseStatus(text);
    if (!parsed) return;
    btStatus.parsed = parsed;
    renderBtStage(parsed);
    renderBtTreeStatus();
    if (!mission.active || !mission.goal) return;
    const verdict = window.MissionEvents.classify(parsed, mission.btSentSeq,
                                                  mission.btHandledSeq);
    if (verdict.terminal) {
      mission.btHandledSeq = verdict.seq;
      log('BT 编排回执 seq=' + verdict.seq + '：' + verdict.reason,
          verdict.ok ? 'ok' : 'err');
      missionGoalDone(verdict.ok, verdict.reason);
    }
  }
  function renderBtStage(status) {
    if (!el.btStage) return;
    const nodes = status && Array.isArray(status.nodes) ? status.nodes : [];
    if (!nodes.length) {
      el.btStage.innerHTML = '';
      el.mBtStage.textContent = '—';
      return;
    }
    const byName = {};
    nodes.forEach((node) => { if (node && node.name) byName[node.name] = node.status; });
    let running = '';
    el.btStage.innerHTML = '';
    BT_STAGES.forEach(([name, label]) => {
      const state = byName[name] || 'IDLE';
      if (state === 'RUNNING' && !running) running = label;
      const chip = document.createElement('span');
      chip.className = 'bt-node bt-' + String(state).toLowerCase();
      chip.textContent = label;
      chip.title = name + ' · ' + state;
      el.btStage.appendChild(chip);
    });
    const parts = [running || '空闲',
                   'seq ' + (status.current_seq || 0) + '/' + (status.goal_seq || 0)];
    if (status.queue_depth) parts.push('队列 ' + status.queue_depth);
    if (status.planner_mode) parts.push(status.planner_mode);
    if (status.arrival_signal) parts.push('arrived');
    if (status.event) parts.push(status.event);
    el.mBtStage.textContent = parts.join(' ｜ ');
    const missionParts = [];
    if (status.goal_index || status.goals_total)
      missionParts.push('目标 ' + (status.goal_index || 0) + '/' + (status.goals_total || 0));
    if (status.attempts) missionParts.push('尝试 ' + status.attempts);
    if (status.recovery_mode) missionParts.push('恢复 ' + status.recovery_mode);
    if (status.cancel_requested) missionParts.push('取消中');
    if (status.cancel_ack) missionParts.push('取消回执 ' + status.cancel_ack);
    if (status.localization_check)
      missionParts.push('定位 ' + (status.localization_ok ? 'OK' : '丢失'));
    if (el.mBtMission)
      el.mBtMission.textContent = missionParts.length ? missionParts.join(' ｜ ') : '—';
  }

  function updatePathState() {
    const count = (message) => message && message.poses ? message.poses.length : 0;
    el.mPath.textContent = 'global ' + count(overlay.global) + ' ｜ local ' + count(overlay.local);
  }
  function renderRates() {
    el.rates.innerHTML = TOPIC_SPECS.map((spec) => {
      return '<tr><td>' + escapeHtml(spec.label) + '</td><td id="rate-' + cssId(spec.topic) +
        '">—</td><td>' + (spec.expect ? spec.expect + ' Hz' : '事件') + '</td></tr>';
    }).join('');
  }
  function updateRates() {
    const now = performance.now();
    TOPIC_SPECS.forEach((spec) => {
      const rate = rates[spec.topic];
      const cell = document.getElementById('rate-' + cssId(spec.topic));
      if (!cell) return;
      if (!rate) { cell.textContent = '—'; return; }
      const seconds = (now - rate.window) / 1000;
      const hz = seconds > 0 ? rate.count / seconds : 0;
      const age = rate.last ? (now - rate.last) / 1000 : null;
      cell.textContent = hz.toFixed(1) + ' Hz' + (age == null ? '' : ' · ' + age.toFixed(1) + ' s 前');
      cell.classList.toggle('rate-low', !!(spec.expect && hz < spec.expect * 0.5));
      rate.count = 0;
      rate.window = now;
    });
    if (live.enabled) {
      const seconds = (now - live.window) / 1000;
      const hz = seconds > 0 ? live.count / seconds : 0;
      el.cloudLiveRate.textContent = hz.toFixed(1) + ' Hz';
      live.count = 0;
      live.window = now;
    }
  }
  function cssId(topic) { return topic.replace(/[^a-zA-Z0-9]/g, '_'); }
  function refreshRosapi() {
    if (!bridge || !online) { el.rosapiState.textContent = 'rosapi 未连接'; return; }
    el.rosapiState.textContent = 'rosapi 请求中…';
    bridge.callService('/rosapi/nodes', {}, (response) => {
      if (response.result && response.values && response.values.nodes) {
        const nodes = response.values.nodes;
        el.mMaster.textContent = '在线';
        el.rosapiState.textContent = 'rosapi 在线';
        el.rosNodes.textContent = nodes.join('\n') || '（无节点）';
      } else {
        el.mMaster.textContent = 'rosapi 未响应（无 master？）';
        el.rosapiState.textContent = 'rosapi 不可用';
        el.rosNodes.textContent = '（rosapi /rosapi/nodes 未返回；确认 roscore 与 rosbridge 的 master 一致）';
      }
    });
    bridge.callService('/rosapi/topics', {}, (response) => {
      if (response.result && response.values && response.values.topics) {
        const topics = response.values.topics;
        const types = response.values.types || [];
        el.rosTopics.textContent = topics.map((name, index) =>
          name + (types[index] ? '  [' + types[index] + ']' : '')).join('\n') || '（无话题）';
      } else {
        el.rosTopics.textContent = '（rosapi /rosapi/topics 未返回）';
      }
    });
  }

  // ---------------------------------------------------------------- teleop
  // D3.1：浏览器不直写 ROS。人工遥控/急停需独立会话、心跳与 Safety 授权（D3.2 另裁），
  // 本页仅保留只读显示；按钮调用此函数只会给出提示，不产生任何发布。
  let teleopNoticeShown = false;
  function teleopBlocked() {
    if (!teleopNoticeShown) {
      teleopNoticeShown = true;
      log('人工遥控/急停未启用：需独立会话与 Safety 授权（浏览器直写已停用）', 'err');
    }
    return false;
  }
  function publishApp(_v, _w) { return teleopBlocked(); }
  function publishEstop(_v, _w) { return teleopBlocked(); }
  function setCommand(v, w, holding) {
    if (estopLatched) return;
    const wasActive = teleop.active;
    teleop.v = v; teleop.w = w; teleop.holding = !!holding;
    teleop.active = !!(v || w); teleop.last = performance.now();
    el.deadman.textContent = teleop.active ? (teleop.holding ? '按住发送' : '发送中') : '空闲';
    if (!teleop.active && wasActive) publishApp(0, 0);
  }
  function stopTeleop(sendZero) {
    teleop.active = false; teleop.v = 0; teleop.w = 0; teleop.holding = false;
    el.deadman.textContent = '空闲';
    if (sendZero) publishApp(0, 0);
  }
  function teleopTick() {
    if (!online) return;
    if (estopLatched) {
      publishEstop(0, 0);
      return;
    }
    if (teleop.active) {
      if (teleop.holding) teleop.last = performance.now();
      if (performance.now() - teleop.last > 500) {
        stopTeleop(true);
        el.deadman.textContent = 'deadman 停';
        log('deadman 0.5 s：已停', 'err');
      } else {
        publishApp(teleop.v, teleop.w);
      }
    }
  }
  function setEstop(on) {
    estopLatched = on;
    el.estop.disabled = on;
    el.unlock.disabled = !on;
    el.estopState.textContent = on ? '急停锁存' : '未急停';
    el.estopState.className = 'pill ' + (on ? 'err' : '');
    if (on) {
      stopMission('急停');
      stopTeleop(true);
      publishEstop(0, 0);
      log('急停：持续发 /robot/safety/estop_cmd_vel 零速；解锁前遥控锁定', 'err');
    } else {
      publishEstop(0, 0);
      log('急停解除', 'ok');
    }
  }
  function bindTeleop() {
    document.querySelectorAll('.pad button').forEach((button) => {
      const press = (event) => {
        event.preventDefault();
        const v = (parseFloat(el.vMax.value) || 0.3) * (parseFloat(button.dataset.v) || 0);
        const w = (parseFloat(el.wMax.value) || 0.4) * (parseFloat(button.dataset.w) || 0);
        setCommand(v, w, true);
      };
      const release = () => setCommand(0, 0, false);
      button.addEventListener('pointerdown', press);
      button.addEventListener('pointerup', release);
      button.addEventListener('pointerleave', release);
      button.addEventListener('pointercancel', release);
    });
    const keyMap = { w: [1, 0], s: [-1, 0], a: [0, 1], d: [0, -1], ' ': [0, 0],
                     arrowup: [1, 0], arrowdown: [-1, 0], arrowleft: [0, 1], arrowright: [0, -1] };
    const onKey = (down) => (event) => {
      if (isFormTarget(event.target)) return;
      const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
      const map = keyMap[key];
      if (!map) return;
      event.preventDefault();
      if (!down) { setCommand(0, 0, false); return; }
      setCommand((parseFloat(el.vMax.value) || 0.3) * map[0],
                 (parseFloat(el.wMax.value) || 0.4) * map[1], true);
    };
    document.addEventListener('keydown', onKey(true));
    document.addEventListener('keyup', onKey(false));
    el.vMax.addEventListener('input', () => { el.vVal.textContent = Number(el.vMax.value).toFixed(2); });
    el.wMax.addEventListener('input', () => { el.wVal.textContent = Number(el.wMax.value).toFixed(2); });
    el.estop.addEventListener('click', () => setEstop(true));
    el.unlock.addEventListener('click', () => setEstop(false));
    document.addEventListener('visibilitychange', () => { if (document.hidden) stopTeleop(true); });
    window.addEventListener('blur', () => stopTeleop(true));
    setInterval(teleopTick, 100);
  }

  // ---------------------------------------------------------------- mission run export
  function missionRecord() {
    return {
      schema: 'lite3_console_mission/v1',
      generated_at: new Date().toISOString(),
      map: current ? current.id : null,
      world: current ? (current.world || null) : null,
      target_interface: '3d',
      start: start,
      goals: goals.map((goal, index) => ({
        index: index + 1,
        x: goal.x, y: goal.y, z: goal.z, yaw: goal.yaw,
        state: goal.state,
        metrics: goal.metrics || {},
      })),
      mission_active: mission.active,
      note: 'console mission export; per-goal metrics from pose/BT status; not a formal verdict',
    };
  }
  function downloadText(name, text, type) {
    const blob = new Blob([text], { type: type || 'text/plain;charset=utf-8' });
    const anchor = document.createElement('a');
    anchor.href = URL.createObjectURL(blob);
    anchor.download = name;
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
    URL.revokeObjectURL(anchor.href);
  }
  function exportMissionJson() {
    downloadText('mission_' + Date.now() + '.json',
                 JSON.stringify(missionRecord(), null, 1), 'application/json;charset=utf-8');
    log('已导出任务 JSON');
  }
  function exportMissionCsv() {
    const record = missionRecord();
    const lines = ['index,type,x,y,z,yaw,state,duration_s,path_m,error_m'];
    (record.start ? [['S', record.start.x, record.start.y, record.start.z, record.start.yaw,
                      '起点', '', '', '']] : []).forEach((row) => lines.push(row.join(',')));
    record.goals.forEach((goal) => {
      const m = goal.metrics || {};
      lines.push([goal.index, '目标', goal.x, goal.y, goal.z, goal.yaw, goal.state,
                  m.duration != null ? m.duration.toFixed(3) : '',
                  m.path != null ? m.path.toFixed(3) : '',
                  m.error != null ? m.error.toFixed(3) : ''].join(','));
    });
    downloadText('mission_' + Date.now() + '.csv', '\ufeff' + lines.join('\n'), 'text/csv;charset=utf-8');
    log('已导出任务 CSV');
  }

  // ---------------------------------------------------------------- scenario dispatch
  const scenarioState = { catalog: null, selected: null, activeRun: null, timer: null };
  function scenarioValue(id) {
    const node = $(id);
    return node ? node.value : '';
  }
  function fillScenarioSelect(id, items, valueKey, labelFn) {
    const node = $(id);
    if (!node) return;
    const previous = node.value;
    node.innerHTML = items.map((item) => {
      const value = typeof item === 'string' ? item : item[valueKey];
      const label = typeof item === 'string' ? item : labelFn(item);
      return '<option value="' + escapeHtml(value) + '">' + escapeHtml(label) + '</option>';
    }).join('');
    if (items.some((item) => (typeof item === 'string' ? item : item[valueKey]) === previous)) {
      node.value = previous;
    }
  }
  function renderScenarioMeta() {
    const scenario = scenarioState.selected;
    if (!scenario || !el.scenarioMeta) return;
    const needs = (scenario.requires || []).join('；');
    el.scenarioMeta.textContent = scenario.label + ' ｜ ' + (scenario.description || '') +
      (needs ? ' ｜ 前置：' + needs : '');
    const windows = (scenarioState.catalog && scenarioState.catalog.windows) || [];
    const usesWindow = scenario.id === 'two_floor';
    if (el.scenarioWindow) {
      el.scenarioWindow.disabled = !usesWindow;
      el.scenarioWindow.placeholder = windows.length
        ? '窗口 ID（已注册：' + windows.map((item) => item.id).slice(0, 4).join(', ') + '…）'
        : 'two_floor execute 需先在 _window_receipt.tsv 注册窗口';
    }
    if (el.scenarioPort) el.scenarioPort.disabled = !usesWindow;
    if (el.scenarioTimeout) el.scenarioTimeout.disabled = !usesWindow;
  }
  function refreshScenarioOptions() {
    const catalog = scenarioState.catalog;
    if (!catalog) return;
    const scenario = (catalog.scenarios || []).find((item) => item.id === scenarioValue('scenario-select'));
    scenarioState.selected = scenario || (catalog.scenarios || [])[0];
    if (!scenarioState.selected) return;
    fillScenarioSelect('scenario-case', scenarioState.selected.cases || [], 'id',
                       (item) => item.label + ' (' + item.id + ')');
    const chosenCase = (scenarioState.selected.cases || []).find(
      (item) => item.id === scenarioValue('scenario-case')) || (scenarioState.selected.cases || [])[0];
    fillScenarioSelect('scenario-orchestrator',
                       (chosenCase && chosenCase.orchestrators) || scenarioState.selected.orchestrators || [],
                       'id', (item) => item);
    fillScenarioSelect('scenario-algorithm', scenarioState.selected.algorithms || [], 'id',
                       (item) => item.label + ' (' + item.id + ')');
    const roles = scenarioState.selected.roles || {};
    fillScenarioSelect('scenario-role-mapping', roles.mapping || [], 'id',
                       (item) => item.label + ' (' + item.id + ')');
    fillScenarioSelect('scenario-role-localization', roles.localization || [], 'id',
                       (item) => item.label + ' (' + item.id + ')');
    fillScenarioSelect('scenario-role-local', roles.local || [], 'id',
                       (item) => item.label + ' (' + item.id + ')');
    fillScenarioSelect('scenario-tree', scenarioState.selected.bt_trees || [], 'id', (item) => item);
    fillScenarioSelect('scenario-mode', scenarioState.selected.modes || [], 'id', (item) => item);
    if (scenarioState.selected.modes && scenarioState.selected.modes.length === 1) {
      el.scenarioMode.value = scenarioState.selected.modes[0];
    }
    renderScenarioMeta();
  }
  async function refreshScenarios() {
    try {
      const response = await fetch(agentBase() + '/api/scenarios', { cache: 'no-store' });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      scenarioState.catalog = payload;
      fillScenarioSelect('scenario-select', payload.scenarios || [], 'id',
                         (item) => item.label + ' (' + item.id + ')');
      refreshScenarioOptions();
      const runs = payload.runs || [];
      if (!scenarioState.activeRun && runs.length) scenarioState.activeRun = runs[0].run_id;
      if (scenarioState.activeRun) {
        el.scenarioMeta.textContent += ' ｜ 最近运行：' + scenarioState.activeRun;
        await refreshScenarioRun(scenarioState.activeRun);
      }
    } catch (error) {
      if (el.scenarioMeta) el.scenarioMeta.textContent = '场景目录加载失败：' + error.message;
    }
  }
  async function refreshScenarioRun(runId) {
    if (!runId) return null;
    try {
      const response = await fetch(agentBase() + '/api/scenarios/runs/' + encodeURIComponent(runId),
                                   { cache: 'no-store' });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const run = payload.run || {};
      if (el.scenarioLog) {
        el.scenarioLog.textContent = '[' + run.run_id + '] ' + (run.status || '') +
          (run.returncode == null ? '' : ' rc=' + run.returncode) +
          (run.error ? ' error=' + run.error : '') +
          (run.install_prefix ? ' install=' + run.install_prefix : '') +
          '\n' + (payload.log || '');
      }
      if (run.status === 'done' || run.status === 'failed') {
        if (scenarioState.timer) { clearInterval(scenarioState.timer); scenarioState.timer = null; }
      }
      return run;
    } catch (error) {
      if (el.scenarioLog) el.scenarioLog.textContent = '运行状态读取失败：' + error.message;
      return null;
    }
  }
  async function dispatchScenario() {
    const scenario = scenarioState.selected;
    if (!scenario) { log('场景目录未加载', 'err'); return; }
    const body = {
      idempotency_key: taskKey(), scenario: scenario.id,
      case: scenarioValue('scenario-case'), orchestrator: scenarioValue('scenario-orchestrator'),
      algorithm: scenarioValue('scenario-algorithm'), bt_tree: scenarioValue('scenario-tree'),
      mode: scenarioValue('scenario-mode'),
    };
    if (scenario.roles) {
      body.roles = {
        mapping: scenarioValue('scenario-role-mapping'),
        localization: scenarioValue('scenario-role-localization'),
        global: body.algorithm,
        local: scenarioValue('scenario-role-local'),
      };
    }
    if (body.mode === 'execute' && scenario.id === 'two_floor') {
      body.window_id = (el.scenarioWindow ? el.scenarioWindow.value : '').trim();
      const port = parseInt(scenarioValue('scenario-port'), 10);
      const timeout = parseFloat(scenarioValue('scenario-timeout'));
      if (Number.isFinite(port)) body.port = port;
      if (Number.isFinite(timeout)) body.timeout_s = timeout;
    }
    if (el.scenarioLog) el.scenarioLog.textContent = '下发中…';
    try {
      const response = await fetch(agentBase() + '/api/scenarios/dispatch', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const run = payload.run || {};
      scenarioState.activeRun = run.run_id;
      log('场景任务已下发 ' + run.run_id + '（' + scenario.id + '/' + body.case + '/' + body.mode + '）', 'ok');
      await refreshScenarioRun(run.run_id);
      if (scenarioState.timer) clearInterval(scenarioState.timer);
      scenarioState.timer = setInterval(() => refreshScenarioRun(run.run_id), 2000);
    } catch (error) {
      if (el.scenarioLog) el.scenarioLog.textContent = '下发失败：' + error.message;
      log('场景任务下发失败：' + error.message, 'err');
    }
  }
  function bindScenarios() {
    if (!el.scenarioSelect) return;
    el.scenarioSelect.addEventListener('change', refreshScenarioOptions);
    el.scenarioCase.addEventListener('change', refreshScenarioOptions);
    el.scenarioRefresh.addEventListener('click', refreshScenarios);
    el.scenarioDispatch.addEventListener('click', dispatchScenario);
    refreshScenarios();
  }

  // ---------------------------------------------------------------- P4 HDL suite one-click
  const p4SuiteState = { activeRun: null, timer: null };
  async function refreshP4SuiteRun(runId) {
    if (!runId) return null;
    try {
      const response = await fetch(agentBase() + '/api/scenarios/runs/' + encodeURIComponent(runId),
                                   { cache: 'no-store' });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const run = payload.run || {};
      if (el.p4SuiteState) el.p4SuiteState.textContent = run.status || '—';
      if (el.p4SuiteMeta) {
        el.p4SuiteMeta.textContent = 'run=' + (run.run_id || '—') +
          (run.install_prefix ? ' ｜ install=' + run.install_prefix : '') +
          ' ｜ rc=' + (run.returncode == null ? '…' : run.returncode) +
          (run.error ? ' ｜ error=' + run.error : '');
      }
      if (el.p4SuiteLog) {
        el.p4SuiteLog.textContent = '[' + (run.run_id || '') + '] ' + (run.status || '') +
          (run.returncode == null ? '' : ' rc=' + run.returncode) + '\n' + (payload.log || '');
      }
      if (run.status === 'done' || run.status === 'failed') {
        if (p4SuiteState.timer) { clearInterval(p4SuiteState.timer); p4SuiteState.timer = null; }
      }
      return run;
    } catch (error) {
      if (el.p4SuiteLog) el.p4SuiteLog.textContent = '运行状态读取失败：' + error.message;
      return null;
    }
  }
  async function refreshP4Suite() {
    try {
      const response = await fetch(agentBase() + '/api/scenarios/runs', { cache: 'no-store' });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const runs = payload.runs || [];
      const run = runs.find((item) => item.scenario === 'p4_hdl_suite') || null;
      if (!run) {
        if (el.p4SuiteState) el.p4SuiteState.textContent = '未运行';
        if (el.p4SuiteMeta) el.p4SuiteMeta.textContent = '暂无 P4 四工况运行记录';
        return;
      }
      p4SuiteState.activeRun = run.run_id;
      const latest = await refreshP4SuiteRun(run.run_id);
      if (latest && (latest.status === 'starting' || latest.status === 'running')) {
        if (p4SuiteState.timer) clearInterval(p4SuiteState.timer);
        p4SuiteState.timer = setInterval(() => refreshP4SuiteRun(run.run_id), 2000);
      }
    } catch (error) {
      if (el.p4SuiteMeta) el.p4SuiteMeta.textContent = '读取 P4 运行记录失败：' + error.message;
    }
  }
  async function dispatchP4Suite() {
    const body = {
      idempotency_key: taskKey(), scenario: 'p4_hdl_suite', case: 'suite',
      orchestrator: 'bt', algorithm: 'hdl_arrival005',
      bt_tree: 'navigate_with_planner.xml', mode: 'execute',
      roles: { mapping: 'prebuilt_map', localization: 'hdl', global: 'hdl_arrival005', local: 'local_native' },
    };
    if (el.p4SuiteLog) el.p4SuiteLog.textContent = '下发中…（自动准备 Gazebo+HDL 链，四工况可能耗时十余分钟）';
    if (el.p4SuiteState) el.p4SuiteState.textContent = '下发中';
    try {
      const response = await fetch(agentBase() + '/api/scenarios/dispatch', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const run = payload.run || {};
      p4SuiteState.activeRun = run.run_id;
      await refreshP4SuiteRun(run.run_id);
      if (p4SuiteState.timer) clearInterval(p4SuiteState.timer);
      p4SuiteState.timer = setInterval(() => refreshP4SuiteRun(run.run_id), 2000);
    } catch (error) {
      if (el.p4SuiteLog) el.p4SuiteLog.textContent = 'P4 四工况下发失败：' + error.message;
      if (el.p4SuiteState) el.p4SuiteState.textContent = '失败';
    }
  }
  function bindP4Suite() {
    if (!el.p4SuiteRun) return;
    el.p4SuiteRun.addEventListener('click', dispatchP4Suite);
    if (el.p4SuiteRefresh) el.p4SuiteRefresh.addEventListener('click', refreshP4Suite);
    refreshP4Suite();
  }

  // ---------------------------------------------------------------- R5 gate / matrix tasks
  const r5State = { activeRun: null, timer: null };
  function renderR5Summary(payload) {
    if (el.r5Summary) {
      const workspace = (payload.workspace_present ? '' : '（不存在）') + (payload.workspaces_root || '—');
      el.r5Summary.textContent = '出口文档：' + (payload.exit_doc_present ? payload.exit_doc : '缺失') +
        (payload.exit_updated ? '（更新 ' + payload.exit_updated + '）' : '') +
        ' ｜ 矩阵文档：' + (payload.matrix_doc_present ? payload.matrix_doc : '缺失') +
        ' ｜ 安装代际：' + ((payload.generations || []).length) + ' 个' +
        ' ｜ 矩阵计划：' + ((payload.matrix_plans || []).length) +
        ' ｜ 代际根：' + workspace;
    }
    if (el.r5Verdict) el.r5Verdict.textContent = payload.exit_verdict || '—';
    if (el.r5ExitLatest) el.r5ExitLatest.textContent = payload.exit_latest_section || '—';
    if (el.r5MatrixLatest) el.r5MatrixLatest.textContent = payload.matrix_latest_section || '—';
  }
  function fillR5Generations(items, selected) {
    if (!el.r5Generation) return;
    el.r5Generation.innerHTML = (items || []).map((item) => {
      const label = item.short + '…' + (item.identity_short ? ' / id ' + item.identity_short : '') +
        (item.updated_at ? ' · ' + item.updated_at : '');
      return '<option value="' + escapeHtml(item.id) + '">' + escapeHtml(label) + '</option>';
    }).join('');
    if (selected && (items || []).some((item) => item.id === selected)) {
      el.r5Generation.value = selected;
    }
    if (el.r5MatrixRun) el.r5MatrixRun.disabled = !(items || []).length;
  }
  async function refreshR5Summary() {
    try {
      const response = await fetch(agentBase() + '/api/r5/summary', { cache: 'no-store' });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      renderR5Summary(payload);
      fillR5Generations(payload.generations || [], payload.default_generation || '');
    } catch (error) {
      if (el.r5Summary) el.r5Summary.textContent = 'R5 摘要加载失败：' + error.message;
    }
  }
  function renderR5Runs(runs) {
    if (!el.r5Runs) return;
    el.r5Runs.innerHTML = (runs || []).map((run) => '<tr>' +
      '<td>' + escapeHtml(run.run_id || '') + '</td>' +
      '<td>' + escapeHtml(run.task || '') + '</td>' +
      '<td>' + escapeHtml((run.generation || '').slice(0, 12) || '—') + '</td>' +
      '<td>' + escapeHtml(run.status || '') + '</td>' +
      '<td>' + escapeHtml(run.returncode == null ? '…' : run.returncode) + '</td></tr>').join('');
  }
  async function loadR5RunList() {
    try {
      const response = await fetch(agentBase() + '/api/r5/runs', { cache: 'no-store' });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      renderR5Runs(payload.runs || []);
    } catch (error) {
      if (el.r5RunMeta) el.r5RunMeta.textContent = 'R5 运行列表读取失败：' + error.message;
    }
  }
  async function refreshR5Run(runId) {
    if (!runId) return null;
    try {
      const response = await fetch(agentBase() + '/api/r5/runs/' + encodeURIComponent(runId),
                                   { cache: 'no-store' });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const run = payload.run || {};
      if (el.r5State) el.r5State.textContent = run.status || '—';
      if (el.r5RunMeta) {
        el.r5RunMeta.textContent = 'run=' + (run.run_id || '—') +
          ' ｜ task=' + (run.task || '—') +
          (run.generation ? ' ｜ generation=' + run.generation.slice(0, 12) + '…' : '') +
          ' ｜ rc=' + (run.returncode == null ? '…' : run.returncode) +
          (run.evidence_dir ? ' ｜ evidence=' + run.evidence_dir : '') +
          (run.error ? ' ｜ error=' + run.error : '');
      }
      if (el.r5Log) {
        el.r5Log.textContent = '[' + (run.run_id || '') + '] ' + (run.task || '') + ' ' +
          (run.status || '') + (run.returncode == null ? '' : ' rc=' + run.returncode) +
          (run.generation ? ' gen=' + run.generation.slice(0, 12) + '…' : '') +
          (run.error ? ' error=' + run.error : '') + '\n' + (payload.log || '');
      }
      if (run.status === 'done' || run.status === 'failed') {
        if (r5State.timer) { clearInterval(r5State.timer); r5State.timer = null; }
        loadR5RunList();
      }
      return run;
    } catch (error) {
      if (el.r5Log) el.r5Log.textContent = 'R5 运行状态读取失败：' + error.message;
      return null;
    }
  }
  async function refreshR5Runs() {
    try {
      const response = await fetch(agentBase() + '/api/r5/runs', { cache: 'no-store' });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const runs = payload.runs || [];
      renderR5Runs(runs);
      if (!runs.length) {
        if (el.r5State) el.r5State.textContent = '未运行';
        if (el.r5RunMeta) el.r5RunMeta.textContent = '暂无 R5 任务记录';
        return;
      }
      const run = runs[0];
      r5State.activeRun = run.run_id;
      const latest = await refreshR5Run(run.run_id);
      if (latest && (latest.status === 'starting' || latest.status === 'running')) {
        if (r5State.timer) clearInterval(r5State.timer);
        r5State.timer = setInterval(() => refreshR5Run(run.run_id), 2000);
      }
    } catch (error) {
      if (el.r5RunMeta) el.r5RunMeta.textContent = '读取 R5 运行记录失败：' + error.message;
    }
  }
  async function refreshR5() {
    await refreshR5Summary();
    await refreshR5Runs();
  }
  async function dispatchR5Task(kind) {
    const isMatrix = kind === 'matrix';
    const generation = el.r5Generation ? el.r5Generation.value : '';
    if (isMatrix && !generation) {
      if (el.r5Log) el.r5Log.textContent = '没有可用安装代际（检查 V8_R5_WORKSPACES_ROOT）';
      return;
    }
    const body = isMatrix ? { generation: generation } : {};
    if (el.r5State) el.r5State.textContent = '下发中';
    if (el.r5Log) {
      el.r5Log.textContent = '下发中… ' + (isMatrix ? 'matrix ' + generation.slice(0, 12) + '…' : 'gate dev.py');
    }
    try {
      const endpoint = isMatrix ? '/api/r5/matrix' : '/api/r5/gate';
      const response = await fetch(agentBase() + endpoint, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const run = payload.run || {};
      r5State.activeRun = run.run_id;
      await refreshR5Run(run.run_id);
      loadR5RunList();
      if (r5State.timer) clearInterval(r5State.timer);
      r5State.timer = setInterval(() => refreshR5Run(run.run_id), 2000);
    } catch (error) {
      if (el.r5Log) el.r5Log.textContent = 'R5 任务下发失败：' + error.message;
      if (el.r5State) el.r5State.textContent = '失败';
    }
  }
  function bindR5() {
    if (!el.r5GateRun) return;
    if (el.r5Refresh) el.r5Refresh.addEventListener('click', refreshR5);
    el.r5GateRun.addEventListener('click', () => dispatchR5Task('gate'));
    if (el.r5MatrixRun) el.r5MatrixRun.addEventListener('click', () => dispatchR5Task('matrix'));
    refreshR5();
  }

  // ---------------------------------------------------------------- fixed test tasks + free scenario
  const fixedState = { catalog: null, selected: null, activeRun: null, timer: null, liveTimer: null, liveRun: null };
  const freeState = { catalog: null, activeRun: null, timer: null, liveTimer: null, liveRun: null };
  function taskOptionLabel(item) {
    return (item.label && item.label !== item.id) ? item.label + ' (' + item.id + ')' : item.id;
  }
  function fillSelect(node, options, value) {
    if (!node) return;
    node.innerHTML = (options || []).map((item) => '<option value="' + escapeHtml(item.id) + '">' +
      escapeHtml(taskOptionLabel(item)) + '</option>').join('');
    if (value && (options || []).some((item) => item.id === value)) node.value = value;
  }
  function renderFixedTaskParams() {
    const task = fixedState.selected;
    if (!el.fixedTaskParams) return;
    el.fixedTaskParams.innerHTML = '';
    if (!task) return;
    if (el.fixedTaskMeta) {
      el.fixedTaskMeta.textContent = task.label + (task.description ? ' ｜ ' + task.description : '');
    }
    if (!task.params || !task.params.length) {
      el.fixedTaskParams.textContent = '该任务无额外参数';
      return;
    }
    task.params.forEach((param) => {
      const wrap = document.createElement('label');
      wrap.className = 'task-param';
      const title = document.createElement('span');
      title.textContent = param.label + (param.help ? ' · ' + param.help : '');
      wrap.appendChild(title);
      let control;
      if (param.type === 'select') {
        control = document.createElement('select');
        control.dataset.paramId = param.id;
        control.dataset.paramType = 'select';
        fillSelect(control, param.options || [], param.default || '');
      } else if (param.type === 'pose') {
        control = document.createElement('input');
        control.type = 'text';
        control.style.width = '155px';
        control.placeholder = 'x,y,z,yaw';
        control.dataset.paramId = param.id;
        control.dataset.paramType = 'pose';
        control.value = (param.default || []).map((value) => Number(value).toString()).join(',');
      } else if (param.type === 'bool') {
        control = document.createElement('input');
        control.type = 'checkbox';
        control.dataset.paramId = param.id;
        control.dataset.paramType = 'bool';
        control.checked = !!param.default;
      }
      if (control) wrap.appendChild(control);
      el.fixedTaskParams.appendChild(wrap);
    });
  }
  function readFixedParams() {
    const task = fixedState.selected;
    const out = {};
    if (!task || !el.fixedTaskParams) return out;
    (task.params || []).forEach((param) => {
      const node = el.fixedTaskParams.querySelector('[data-param-id="' + param.id + '"]');
      if (!node) return;
      if (param.type === 'bool') out[param.id] = !!node.checked;
      else out[param.id] = node.value.trim();
    });
    return out;
  }
  function fillFreeCatalog(free) {
    if (!free) return;
    freeState.catalog = free;
    fillSelect(el.freeScene, free.scenes || [], free.defaults && free.defaults.scene);
    fillSelect(el.freeBtTree, free.bt_trees || [], free.defaults && free.defaults.bt_tree);
    fillSelect(el.freeAlgMapping, (free.algorithms || {}).mapping || [], free.defaults && free.defaults.algorithms.mapping);
    fillSelect(el.freeAlgLocalization, (free.algorithms || {}).localization || [], free.defaults && free.defaults.algorithms.localization);
    fillSelect(el.freeAlgGlobal, (free.algorithms || {}).global || [], free.defaults && free.defaults.algorithms.global);
    fillSelect(el.freeAlgLocal, (free.algorithms || {}).local || [], free.defaults && free.defaults.algorithms.local);
    if (el.freeInitialPose && !el.freeInitialPose.value) {
      el.freeInitialPose.value = (free.defaults.initial_pose || []).join(',');
    }
    if (el.freeGoalPose && !el.freeGoalPose.value) {
      el.freeGoalPose.value = (free.defaults.goal_pose || []).join(',');
    }
    if (el.freeVisualize) el.freeVisualize.checked = !!free.defaults.visualize;
  }
  async function refreshTaskCatalog() {
    try {
      const response = await fetch(agentBase() + '/api/tasks/catalog', { cache: 'no-store' });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      fixedState.catalog = payload;
      const tasks = payload.fixed || [];
      const previous = fixedState.selected ? fixedState.selected.id : '';
      fillSelect(el.fixedTaskSelect, tasks.map((task) => ({ id: task.id, label: task.label })), previous || (tasks[0] && tasks[0].id));
      fixedState.selected = tasks.find((task) => task.id === (el.fixedTaskSelect ? el.fixedTaskSelect.value : '')) || tasks[0] || null;
      renderFixedTaskParams();
      fillFreeCatalog(payload.free);
    } catch (error) {
      if (el.fixedTaskMeta) el.fixedTaskMeta.textContent = '测试任务目录加载失败：' + error.message;
    }
  }
  function stopTaskTimers(state) {
    if (state.timer) { clearInterval(state.timer); state.timer = null; }
    if (state.liveTimer) { clearInterval(state.liveTimer); state.liveTimer = null; }
    state.liveRun = null;
  }
  function applyLiveTelemetry(live) {
    if (!live) return;
    if (live.pose) {
      setRobotPose(live.pose.x, live.pose.y, live.pose.yaw, live.pose.z);
      try { draw(); } catch (error) { /* map not ready */ }
    }
    const toPath = (item) => (item && Array.isArray(item.points) && item.points.length)
      ? { poses: item.points.map((p) => ({ pose: { position: { x: p[0], y: p[1], z: p[2] } } })) }
      : null;
    if (live.global_path) overlay.global = toPath(live.global_path);
    if (live.local_trajectory) overlay.local = toPath(live.local_trajectory);
    if (live.global_path || live.local_trajectory) {
      try { updatePathState(); draw(); } catch (error) { /* map not ready */ }
    }
    if (live.bt_status) {
      try { onBtStatus({ data: live.bt_status }); } catch (error) { /* optional */ }
    }
    try { drawCloud(); } catch (error) { /* 3D not ready */ }
  }
  function startLivePolling(runId, state) {
    if (!runId) return;
    if (state.liveTimer && state.liveRun === runId) return;
    if (state.liveTimer) clearInterval(state.liveTimer);
    state.liveRun = runId;
    const poll = async () => {
      try {
        const response = await fetch(agentBase() + '/api/tasks/runs/' + encodeURIComponent(runId) + '/live',
                                     { cache: 'no-store' });
        if (!response.ok) return;
        const payload = await response.json();
        if (payload && payload.ok && payload.live) applyLiveTelemetry(payload.live);
      } catch (error) { /* live not ready yet */ }
    };
    poll();
    state.liveTimer = setInterval(poll, 400);
  }
  function taskUi(kind) {
    if (kind === 'fixed') {
      return { state: el.fixedTaskState, runMeta: el.fixedTaskRunMeta, log: el.fixedTaskLog };
    }
    return { state: el.freeState, runMeta: el.freeRunMeta, log: el.freeLog };
  }
  async function refreshTaskRun(runId, state, ui) {
    if (!runId) return null;
    try {
      const response = await fetch(agentBase() + '/api/tasks/runs/' + encodeURIComponent(runId),
                                   { cache: 'no-store' });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const run = payload.run || {};
      if (ui.state) ui.state.textContent = run.status || '—';
      if (ui.runMeta) {
        ui.runMeta.textContent = 'run=' + (run.run_id || '—') +
          (run.task_id ? ' ｜ task=' + run.task_id : (run.task ? ' ｜ task=' + run.task : '')) +
          (run.generation ? ' ｜ gen=' + String(run.generation).slice(0, 12) + '…' : '') +
          ' ｜ rc=' + (run.returncode == null ? '…' : run.returncode) +
          (run.visualize ? ' ｜ 可视化=on' : '') +
          (run.error ? ' ｜ error=' + run.error : '');
      }
      if (ui.log) {
        ui.log.textContent = '[' + (run.run_id || '') + '] ' +
          (run.task_id || run.task || run.scenario || '') + ' ' + (run.status || '') +
          (run.returncode == null ? '' : ' rc=' + run.returncode) +
          (run.generation ? ' gen=' + String(run.generation).slice(0, 12) + '…' : '') +
          (run.error ? ' error=' + run.error : '') + '\n' + (payload.log || '');
      }
      if (run.visualize) startLivePolling(runId, state);
      if (run.status === 'done' || run.status === 'failed') {
        stopTaskTimers(state);
        if (payload.live) applyLiveTelemetry(payload.live);
      }
      return run;
    } catch (error) {
      if (ui.log) ui.log.textContent = '任务状态读取失败：' + error.message;
      return null;
    }
  }
  async function startTaskPolling(runId, state, ui) {
    stopTaskTimers(state);
    state.activeRun = runId;
    const run = await refreshTaskRun(runId, state, ui);
    if (run && (run.status === 'starting' || run.status === 'running')) {
      if (run.visualize) startLivePolling(runId, state);
      state.timer = setInterval(async () => {
        const latest = await refreshTaskRun(runId, state, ui);
        if (latest && (latest.status === 'done' || latest.status === 'failed')) stopTaskTimers(state);
      }, 1000);
    }
  }
  async function refreshTaskLatest(state, ui, matcher) {
    try {
      const response = await fetch(agentBase() + '/api/tasks/runs', { cache: 'no-store' });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const run = (payload.runs || []).find(matcher);
      if (!run) {
        if (ui.state) ui.state.textContent = '未运行';
        if (ui.runMeta) ui.runMeta.textContent = '暂无任务记录';
        return;
      }
      await startTaskPolling(run.run_id, state, ui);
    } catch (error) {
      if (ui.runMeta) ui.runMeta.textContent = '读取任务记录失败：' + error.message;
    }
  }
  async function dispatchFixedTask() {
    const task = fixedState.selected;
    if (!task) { if (el.fixedTaskLog) el.fixedTaskLog.textContent = '任务目录未加载'; return; }
    const body = { flow: 'fixed', idempotency_key: taskKey(), task_id: task.id, params: readFixedParams() };
    if (el.fixedTaskState) el.fixedTaskState.textContent = '下发中';
    if (el.fixedTaskLog) el.fixedTaskLog.textContent = '下发中… ' + task.label;
    try {
      const response = await fetch(agentBase() + '/api/tasks/dispatch', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const run = payload.run || {};
      const ui = taskUi('fixed');
      await startTaskPolling(run.run_id, fixedState, ui);
      log('固定任务已下发 ' + run.run_id + '（' + task.label + '）', 'ok');
    } catch (error) {
      if (el.fixedTaskLog) el.fixedTaskLog.textContent = '下发失败：' + error.message;
      if (el.fixedTaskState) el.fixedTaskState.textContent = '失败';
    }
  }
  function setFreePose(kind) {
    const free = freeState.catalog;
    if (!free) return;
    const pool = kind === 'initial' ? (free.initial_points || []) : (free.goal_points || []);
    if (!pool.length) return;
    const value = pool[Math.floor(Math.random() * pool.length)];
    if (kind === 'initial' && el.freeInitialPose) el.freeInitialPose.value = value.join(',');
    if (kind === 'goal' && el.freeGoalPose) el.freeGoalPose.value = value.join(',');
  }
  async function dispatchFreeScenario() {
    const body = {
      flow: 'free', idempotency_key: taskKey(),
      scene: el.freeScene ? el.freeScene.value : '',
      initial_pose: el.freeInitialPose ? el.freeInitialPose.value.trim() : '',
      goal_pose: el.freeGoalPose ? el.freeGoalPose.value.trim() : '',
      algorithms: {
        mapping: el.freeAlgMapping ? el.freeAlgMapping.value : '',
        localization: el.freeAlgLocalization ? el.freeAlgLocalization.value : '',
        global: el.freeAlgGlobal ? el.freeAlgGlobal.value : '',
        local: el.freeAlgLocal ? el.freeAlgLocal.value : '',
      },
      bt_tree: el.freeBtTree ? el.freeBtTree.value : '',
      visualize: el.freeVisualize ? !!el.freeVisualize.checked : false,
    };
    if (el.freeState) el.freeState.textContent = '下发中';
    if (el.freeLog) el.freeLog.textContent = '下发中… 自由场景：' + body.scene;
    try {
      const response = await fetch(agentBase() + '/api/tasks/dispatch', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const run = payload.run || {};
      const ui = taskUi('free');
      await startTaskPolling(run.run_id, freeState, ui);
      log('自由场景任务已下发 ' + run.run_id, 'ok');
    } catch (error) {
      if (el.freeLog) el.freeLog.textContent = '下发失败：' + error.message;
      if (el.freeState) el.freeState.textContent = '失败';
    }
  }
  function bindFixedTask() {
    if (!el.fixedTaskSelect) return;
    el.fixedTaskSelect.addEventListener('change', () => {
      const tasks = (fixedState.catalog && fixedState.catalog.fixed) || [];
      fixedState.selected = tasks.find((task) => task.id === el.fixedTaskSelect.value) || tasks[0] || null;
      renderFixedTaskParams();
    });
    if (el.fixedTaskRefresh) el.fixedTaskRefresh.addEventListener('click', () => {
      refreshTaskCatalog();
      refreshTaskLatest(fixedState, taskUi('fixed'),
                        (run) => run.task_kind === 'fixed' || run.task === 'gate' || run.task === 'matrix');
    });
    el.fixedTaskDispatch.addEventListener('click', dispatchFixedTask);
    refreshTaskCatalog();
    refreshTaskLatest(fixedState, taskUi('fixed'),
                      (run) => run.task_kind === 'fixed' || run.task === 'gate' || run.task === 'matrix');
  }
  function bindFreeScenario() {
    if (!el.freeDispatch) return;
    if (el.freeRandomInitial) el.freeRandomInitial.addEventListener('click', () => setFreePose('initial'));
    if (el.freeRandomGoal) el.freeRandomGoal.addEventListener('click', () => setFreePose('goal'));
    if (el.freeRefresh) el.freeRefresh.addEventListener('click', () => {
      refreshTaskLatest(freeState, taskUi('free'), (run) => run.task_kind === 'free');
    });
    el.freeDispatch.addEventListener('click', dispatchFreeScenario);
    refreshTaskLatest(freeState, taskUi('free'), (run) => run.task_kind === 'free');
  }

  // ---------------------------------------------------------------- BT tree / capability / route
  const BT_NODE_LABELS = {
    wait_goal: '等目标', check_localization: '检查定位', request_path: '请求路径',
    wait_path: '等路径', send_goal: '发导航目标', dispatch_navigation: '派发导航',
    follow_path: '跟随路径', wait_arrival: '等到点', wait_result: '等结果',
    confirm_terminal: '确认终态', dwell_at_goal: '到点停留', stop_after_success: '停止',
    recovery_on_failure: '失败恢复', recover_after_termination: '终止后恢复',
    cancel_current: '取消当前', cancelled: '已取消', not_cancelled: '未取消',
    mission_or_cancel_or_recovery: '任务/取消/恢复',
    navigate_or_cancel_or_stop: '导航/取消/停车',
  };
  const btTree = { list: null, loaded: null };
  let cap = { summary: null, assets: null, activeRun: null, pollTimer: null, pollRunId: '' };
  let routeApplied = null;
  let routeSampleRequested = false;

  async function fetchJson(url, options) {
    const response = await fetch(url, options || {});
    let payload = null;
    const text = await response.text();
    try { payload = text ? JSON.parse(text) : null; } catch (error) { payload = null; }
    if (!response.ok) {
      throw new Error((payload && (payload.error || payload.message)) || ('HTTP ' + response.status));
    }
    return payload;
  }
  function setPill(id, text, cls) {
    const node = $(id);
    if (!node) return;
    node.textContent = text;
    node.className = 'pill' + (cls ? ' ' + cls : '');
  }

  function btStatusOverlay() {
    const overlayMap = {};
    const parsed = btStatus.parsed;
    if (parsed && Array.isArray(parsed.nodes)) {
      parsed.nodes.forEach((node) => {
        if (node && node.name) overlayMap[node.name] = node.status || 'IDLE';
      });
    }
    return overlayMap;
  }
  function renderBtTree() {
    const box = $('bt-tree-view');
    if (!box) return;
    if (!btTree.loaded) {
      box.textContent = '尚未加载 BT 树';
      return;
    }
    const statuses = btStatusOverlay();
    function nodeHtml(node) {
      const state = statuses[node.name];
      const cls = state ? ' bt-' + String(state).toLowerCase().replace(/[^a-z0-9_-]/g, '') : '';
      const attrs = Object.keys(node.attrs || {}).map((key) =>
        escapeHtml(key) + '="' + escapeHtml(node.attrs[key]) + '"').join(' ');
      let html = '<div class="bt-tree-row' + cls + '"' +
        (node.name ? ' data-bt-node="' + escapeHtml(node.name) + '"' : '') + '>' +
        '<span class="bt-tree-tag">' + escapeHtml(node.tag) + '</span>';
      if (node.name) {
        html += '<span class="bt-tree-name">' + escapeHtml(node.name) + '</span>';
        if (BT_NODE_LABELS[node.name]) {
          html += '<span class="bt-tree-cn">' + escapeHtml(BT_NODE_LABELS[node.name]) + '</span>';
        }
      }
      if (attrs) html += '<span class="bt-tree-attrs">' + attrs + '</span>';
      if (state) html += '<span class="bt-tree-badge">' + escapeHtml(state) + '</span>';
      html += '</div>';
      if (node.children && node.children.length) {
        html += '<div class="bt-tree-children">' + node.children.map(nodeHtml).join('') + '</div>';
      }
      return html;
    }
    box.innerHTML = nodeHtml(btTree.loaded.root);
  }
  function updateBtTreeMeta() {
    const meta = $('bt-tree-meta');
    if (!meta || !btTree.loaded) return;
    const parts = [];
    parts.push('<b>' + escapeHtml(btTree.loaded.file) + '</b>');
    parts.push('main=' + escapeHtml(btTree.loaded.main_tree_to_execute || '—'));
    parts.push(btTree.loaded.node_count + ' 节点');
    parts.push('sha256 ' + escapeHtml(String(btTree.loaded.sha256 || '').slice(0, 12)) + '…');
    const parsed = btStatus.parsed;
    if (parsed) {
      const raw = (() => {
        try { return JSON.parse(btStatus.text || '{}'); } catch (error) { return null; }
      })();
      if (raw && raw.tree) parts.push('status tree=' + escapeHtml(raw.tree));
      if (raw && raw.root) parts.push('root=' + escapeHtml(raw.root));
      if (parsed.event) parts.push('event=' + escapeHtml(parsed.event));
      parts.push('seq ' + (parsed.current_seq || 0) + '/' + (parsed.goal_seq || 0));
    } else {
      parts.push('等待 /nav/bt/status');
    }
    meta.innerHTML = parts.join(' · ');
  }
  function renderBtTreeStatus() {
    if (!btTree.loaded) return;
    renderBtTree();
    updateBtTreeMeta();
    setPill('bt-tree-state', btStatus.parsed ? '已加载 · 状态在线' : '已加载（无状态）',
            btStatus.parsed ? 'on' : '');
  }
  async function loadBtTree(name) {
    if (!name) return;
    setPill('bt-tree-state', '读取中…');
    try {
      const payload = await fetchJson(agentBase() + '/api/bt/tree?name=' + encodeURIComponent(name));
      if (!payload || !payload.ok) throw new Error((payload && payload.error) || 'bad tree');
      btTree.loaded = payload;
      renderBtTree();
      updateBtTreeMeta();
      setPill('bt-tree-state', btStatus.parsed ? '已加载 · 状态在线' : '已加载',
              btStatus.parsed ? 'on' : '');
    } catch (error) {
      btTree.loaded = null;
      setPill('bt-tree-state', '加载失败', 'err');
      const box = $('bt-tree-view');
      if (box) box.textContent = 'BT 树加载失败：' + error.message;
    }
  }
  async function refreshBtTreeList() {
    setPill('bt-tree-state', '读取中…');
    try {
      const payload = await fetchJson(agentBase() + '/api/bt/trees');
      btTree.list = payload;
      const select = $('bt-tree-select');
      const items = (payload.trees || []).filter((item) => item.ok);
      const previous = select ? select.value : '';
      if (select) {
        select.innerHTML = items.map((item) => '<option value="' + escapeHtml(item.file) + '">' +
          escapeHtml(item.file) + ' · ' + item.node_count + ' 节点</option>').join('');
      }
      if (!items.length) {
        setPill('bt-tree-state', '无可用树', 'err');
        const box = $('bt-tree-view');
        if (box) box.textContent = '未找到导航 BT 树文件';
        return;
      }
      const names = items.map((item) => item.file);
      const target = previous && names.includes(previous)
        ? previous : (payload.default && names.includes(payload.default) ? payload.default : names[0]);
      if (select) select.value = target;
      await loadBtTree(target);
    } catch (error) {
      setPill('bt-tree-state', 'agent 未连接', 'err');
      const box = $('bt-tree-view');
      if (box) box.textContent = 'BT 树读取失败：' + error.message;
    }
  }
  function bindBtTree() {
    const select = $('bt-tree-select');
    if (!select) return;
    select.addEventListener('change', () => loadBtTree(select.value));
    $('bt-tree-refresh').addEventListener('click', refreshBtTreeList);
    refreshBtTreeList();
  }

  function capPct(value) {
    return value == null || !isFinite(value) ? '—' : (Number(value) * 100).toFixed(1) + '%';
  }
  function fillCapabilityTerrains(payload) {
    const box = $('capability-terrains');
    const select = $('cap-manual-terrain');
    const terrains = (payload && payload.terrains) || [];
    if (box) {
      box.innerHTML = terrains.map((terrain) => '<div class="terrain-chip"><b>' +
        escapeHtml(terrain.label || terrain.id) + '</b><span>' +
        escapeHtml(terrain.id) + ' · ' + escapeHtml(String(terrain.length_m || 4)) + ' m</span>' +
        '<small>' + escapeHtml(terrain.description || '') + '</small></div>').join('');
    }
    if (select && select.options.length === 0 && terrains.length) {
      select.innerHTML = terrains.map((terrain) => '<option value="' + escapeHtml(terrain.id) + '">' +
        escapeHtml(terrain.label || terrain.id) + ' (' + escapeHtml(terrain.id) + ')</option>').join('');
    }
  }
  function renderCapabilityTable() {
    const tbody = $('cap-table').querySelector('tbody');
    const payload = cap.summary;
    if (!payload) {
      tbody.innerHTML = '<tr><td colspan="11">—</td></tr>';
      return;
    }
    const filter = $('cap-filter-robot').value;
    const rows = (payload.rows || []).filter((row) => !filter || row.robot_id === filter);
    if (!rows.length) {
      tbody.innerHTML = '<tr><td colspan="11">尚无试验记录：运行 MuJoCo 批次或手工录入一次；' +
        '能力表为空时路网规划会失败关闭（NO_ROUTE），不会编造成功率。</td></tr>';
      return;
    }
    tbody.innerHTML = rows.map((row) => {
      const reasons = Object.keys(row.failure_breakdown || {})
        .map((key) => key + ':' + row.failure_breakdown[key]).join(', ');
      return '<tr' + (row.small_sample ? ' class="warn-row"' : '') + '>' +
        '<td>' + escapeHtml(row.robot_id) + '</td>' +
        '<td>' + escapeHtml(row.terrain_label || row.terrain) + '</td>' +
        '<td>' + fmt(row.speed_mps, 2) + '</td>' +
        '<td>' + row.n + (row.small_sample ? ' <span class="hint">小样本</span>' : '') + '</td>' +
        '<td>' + row.success_count + ' / ' + row.failure_count +
        (reasons ? '<span class="cap-reasons">' + escapeHtml(reasons) + '</span>' : '') + '</td>' +
        '<td>' + fmt(row.mean_pass_time_s, 2) + '</td>' +
        '<td>' + fmt(row.beta_alpha, 0) + ', ' + fmt(row.beta_beta, 0) + '</td>' +
        '<td>' + capPct(row.posterior_mean) + '</td>' +
        '<td>' + capPct(row.posterior_std) + '</td>' +
        '<td><b>' + capPct(row.conservative_p) + '</b></td>' +
        '<td>' + capPct(row.ci95_low) + ' – ' + capPct(row.ci95_high) + '</td>' +
        '</tr>';
    }).join('');
  }
  function updateCapabilityRobots() {
    const payload = cap.summary;
    const robots = (payload && payload.robots) || [];
    const filter = $('cap-filter-robot');
    if (filter) {
      const prev = filter.value;
      filter.innerHTML = '<option value="">全部</option>' + robots.map((robot) =>
        '<option value="' + escapeHtml(robot) + '">' + escapeHtml(robot) + '</option>').join('');
      filter.value = robots.includes(prev) ? prev : '';
    }
    const routeRobot = $('route-robot');
    if (routeRobot) {
      const prev = routeRobot.value;
      const values = robots.length ? robots : ['lite3'];
      routeRobot.innerHTML = values.map((robot) =>
        '<option value="' + escapeHtml(robot) + '">' + escapeHtml(robot) +
        (robots.length ? '' : '（暂无数据）') + '</option>').join('');
      routeRobot.value = values.includes(prev) ? prev : values[0];
    }
  }
  async function refreshCapability() {
    setPill('cap-summary-state', '读取中…');
    try {
      const payload = await fetchJson(agentBase() + '/api/capability/summary');
      cap.summary = payload;
      fillCapabilityTerrains(payload);
      updateCapabilityRobots();
      renderCapabilityTable();
      setPill('cap-summary-state', 'n=' + payload.total_trials + ' · 无效行 ' + payload.invalid_lines, 'on');
    } catch (error) {
      setPill('cap-summary-state', 'agent 未连接', 'err');
      const tbody = $('cap-table').querySelector('tbody');
      if (tbody && !cap.summary) {
        tbody.innerHTML = '<tr><td colspan="11">能力表读取失败：' + escapeHtml(error.message) + '</td></tr>';
      }
    }
  }
  async function refreshCapabilityAssets() {
    try {
      const payload = await fetchJson(agentBase() + '/api/capability/assets');
      cap.assets = payload;
      const select = $('cap-policy');
      const previous = select.value;
      const policies = payload.policies || [];
      select.innerHTML = policies.length
        ? policies.map((name) => '<option value="' + escapeHtml(name) + '">' +
            escapeHtml(name) + '</option>').join('')
        : '<option value="' + escapeHtml(payload.default_policy || 'lite3_walk_policy.onnx') + '">' +
            escapeHtml(payload.default_policy || 'lite3_walk_policy.onnx') + '（未找到）</option>';
      const preferred = payload.default_policy || policies[0] || previous;
      select.value = policies.includes(previous) ? previous : preferred;
      if (!policies.includes(select.value) && select.options.length) select.selectedIndex = 0;
      $('cap-assets-path').textContent = payload.root || '—';
      const ready = !!(payload.root_exists && payload.xml_exists && payload.python_exists);
      setPill('cap-assets-state', ready ? '资产 / venv 就绪' : '缺资产或 venv', ready ? 'on' : 'err');
    } catch (error) {
      setPill('cap-assets-state', '资产检测失败', 'err');
    }
  }
  function renderRunState(run) {
    if (!run) return;
    const statusText = { starting: '启动中', running: '运行中', done: '已完成', failed: '失败' }[run.status] || run.status;
    const total = Number(run.total_trials || 0);
    const completed = Number(run.completed_trials || 0);
    const ratio = total > 0 ? Math.max(0, Math.min(100, completed / total * 100)) : 0;
    $('cap-run-bar').style.width = ratio.toFixed(1) + '%';
    const state = $('cap-run-state');
    state.textContent = (run.run_id || '—') + ' · ' + statusText + ' · ' +
      completed + '/' + total + ' · 成功 ' + (run.passed || 0) + ' / 失败 ' + (run.failed || 0);
    const lines = [];
    lines.push('run_id=' + (run.run_id || ''));
    lines.push('robot=' + (run.robot_id || '') + ' · policy=' + (run.policy || '') +
      ' · speeds=' + JSON.stringify(run.speeds || []) +
      ' · trials/cell=' + (run.trials_per_cell || 0));
    lines.push('terrains=' + JSON.stringify(run.terrains || []) +
      ' · heading_hold=' + (run.heading_hold == null ? '?' : run.heading_hold));
    if (run.current && run.current.terrain) {
      lines.push('current: ' + run.current.terrain + ' @ ' + run.current.speed_mps + ' m/s · trial ' +
        run.current.trial + ' · ' + (run.current.last_success ? 'PASS' : 'FAIL') +
        ' ' + (run.current.last_reason || '') + ' · max_s=' + fmt(run.current.max_seconds, 1));
    }
    if (run.error) lines.push('error: ' + run.error);
    if (run.started_at) lines.push('started_at=' + run.started_at +
      (run.finished_at ? ' · finished_at=' + run.finished_at : ''));
    $('cap-run-log').textContent = lines.join('\n');
  }
  function pollCapabilityRun(runId) {
    if (cap.pollTimer) clearTimeout(cap.pollTimer);
    cap.pollRunId = runId;
    const tick = async () => {
      cap.pollTimer = null;
      try {
        const payload = await fetchJson(agentBase() + '/api/capability/runs/' + encodeURIComponent(runId));
        const run = payload.run;
        cap.activeRun = run;
        renderRunState(run);
        if (run.status === 'starting' || run.status === 'running') {
          cap.pollTimer = setTimeout(tick, 1500);
        } else {
          $('cap-run').disabled = false;
          await refreshCapability();
          await refreshCapabilityRuns(false);
        }
      } catch (error) {
        $('cap-run-log').textContent = (($('cap-run-log').textContent || '') +
          '\n轮询失败：' + error.message).slice(-2000);
        cap.pollTimer = setTimeout(tick, 3000);
      }
    };
    cap.pollTimer = setTimeout(tick, 400);
  }
  async function refreshCapabilityRuns(pollActive) {
    try {
      const payload = await fetchJson(agentBase() + '/api/capability/runs');
      const runs = payload.runs || [];
      const active = runs.find((run) => run.status === 'starting' || run.status === 'running');
      if (active) {
        cap.activeRun = active;
        renderRunState(active);
        $('cap-run').disabled = true;
        if (pollActive !== false) pollCapabilityRun(active.run_id);
      } else if (runs.length) {
        if (!cap.activeRun || cap.activeRun.run_id !== runs[0].run_id) {
          cap.activeRun = runs[0];
          renderRunState(runs[0]);
        }
      } else if (!cap.activeRun) {
        $('cap-run-state').textContent = '尚无批次';
      }
    } catch (error) { /* reported by capability summary/asset states */ }
  }
  async function startCapabilityBench() {
    const robot = $('cap-robot').value.trim();
    const policy = $('cap-policy').value;
    const trials = parseInt($('cap-trials').value, 10);
    const speedText = $('cap-speeds').value.trim();
    const speeds = speedText.split(',').map((item) => Number(item.trim()))
      .filter((value) => isFinite(value) && value > 0);
    if (!robot) { $('cap-run-log').textContent = '机器人 id 必填'; return; }
    if (!Number.isInteger(trials) || trials < 1 || trials > 500) {
      $('cap-run-log').textContent = '每格次数需为 1..500 的整数'; return;
    }
    if (!speeds.length) { $('cap-run-log').textContent = '速度列表为空或非法（逗号分隔 m/s）'; return; }
    const body = {
      robot_id: robot, policy: policy, trials_per_cell: trials, speeds: speeds,
      heading_hold: $('cap-heading').checked,
    };
    $('cap-run').disabled = true;
    $('cap-run-state').textContent = '提交批量测试…';
    try {
      const payload = await fetchJson(agentBase() + '/api/capability/bench', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      cap.activeRun = payload.run;
      renderRunState(payload.run);
      pollCapabilityRun(payload.run.run_id);
    } catch (error) {
      $('cap-run').disabled = false;
      $('cap-run-state').textContent = '启动失败';
      $('cap-run-log').textContent = '启动失败：' + error.message;
    }
  }
  async function saveManualTrial() {
    const note = $('cap-manual-note');
    const success = $('cap-manual-success').value === '1';
    const rawTime = $('cap-manual-time').value.trim();
    const timeValue = rawTime === '' ? null : Number(rawTime);
    if (success && (timeValue == null || !isFinite(timeValue) || timeValue <= 0)) {
      note.textContent = '成功时必须填写 >0 的通过时间（s）。';
      note.className = 'notice err';
      return;
    }
    if (!success && timeValue != null && (!isFinite(timeValue) || timeValue < 0)) {
      note.textContent = '失败时通过时间可空或填写 >=0 的运行时间。';
      note.className = 'notice err';
      return;
    }
    let reason = $('cap-manual-reason').value;
    if (!success && !reason) reason = 'other';
    const body = {
      robot_id: $('cap-manual-robot').value.trim(),
      terrain: $('cap-manual-terrain').value,
      speed_mps: Number($('cap-manual-speed').value),
      success: success,
      time_s: timeValue,
      failure_reason: success ? '' : reason,
      source: 'manual',
    };
    try {
      const payload = await fetchJson(agentBase() + '/api/capability/trials', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      note.textContent = '已记录 1 条（总保存 ' + (payload.saved || 1) + '）。';
      note.className = 'notice ok';
      await refreshCapability();
    } catch (error) {
      note.textContent = '录入失败：' + error.message;
      note.className = 'notice err';
    }
  }
  function bindCapability() {
    if (!$('capability-card')) return;
    $('cap-refresh').addEventListener('click', refreshCapability);
    $('cap-filter-robot').addEventListener('change', renderCapabilityTable);
    $('cap-manual-save').addEventListener('click', saveManualTrial);
    $('cap-run').addEventListener('click', startCapabilityBench);
    $('cap-runs-refresh').addEventListener('click', () => refreshCapabilityRuns(true));
    $('agent-url').addEventListener('change', () => {
      refreshCapability();
      refreshCapabilityAssets();
      refreshCapabilityRuns(true);
    });
    refreshCapabilityAssets();
    refreshCapability().then(() => refreshCapabilityRuns(true));
  }

  function fillRouteNodes(network, keepStart, keepGoal) {
    const ids = [];
    if (Array.isArray(network.nodes)) {
      network.nodes.forEach((node) => {
        const id = typeof node === 'string' ? node : (node && node.id);
        if (id != null && String(id) && !ids.includes(String(id))) ids.push(String(id));
      });
    } else if (network.nodes && typeof network.nodes === 'object') {
      Object.keys(network.nodes).forEach((id) => { if (id) ids.push(id); });
    }
    const startSelect = $('route-start');
    const goalSelect = $('route-goal');
    const start = keepStart && ids.includes(startSelect.value) ? startSelect.value : (ids[0] || '');
    let goal = keepGoal && ids.includes(goalSelect.value) ? goalSelect.value :
      (ids.length > 1 ? ids[ids.length - 1] : (ids[0] || ''));
    const options = ids.map((id) => {
      let label = id;
      if (!Array.isArray(network.nodes) && network.nodes && network.nodes[id] &&
          network.nodes[id].label) {
        label += ' · ' + network.nodes[id].label;
      } else if (Array.isArray(network.nodes)) {
        const item = network.nodes.find((node) => node && node.id === id);
        if (item && item.label) label += ' · ' + item.label;
      }
      return '<option value="' + escapeHtml(id) + '">' + escapeHtml(label) + '</option>';
    }).join('');
    startSelect.innerHTML = options;
    goalSelect.innerHTML = options;
    startSelect.value = start;
    goalSelect.value = goal;
    return ids;
  }
  function applyRouteNetwork(silent) {
    const state = $('route-state');
    let network = null;
    try {
      network = JSON.parse($('route-network').value);
    } catch (error) {
      routeApplied = null;
      if (!silent && state) { state.textContent = 'JSON 解析失败'; state.className = 'pill err'; }
      return null;
    }
    if (!network || typeof network !== 'object' || Array.isArray(network)) {
      routeApplied = null;
      if (!silent && state) { state.textContent = '路网必须是对象'; state.className = 'pill err'; }
      return null;
    }
    const ids = fillRouteNodes(network, true, true);
    if (!ids.length) {
      routeApplied = null;
      if (!silent && state) { state.textContent = 'nodes 为空'; state.className = 'pill err'; }
      return null;
    }
    routeApplied = network;
    if (state) {
      state.textContent = '已应用 · ' + ids.length + ' 节点 / ' +
        ((network.edges && network.edges.length) || 0) + ' 边';
      state.className = 'pill on';
    }
    return network;
  }
  async function loadRouteSample() {
    try {
      const response = await fetch('assets/console/route_sample.json', { cache: 'no-store' });
      if (!response.ok) throw new Error('HTTP ' + response.status);
      const sample = await response.json();
      $('route-network').value = JSON.stringify(sample, null, 2);
      applyRouteNetwork(false);
    } catch (error) {
      const state = $('route-state');
      if (state) { state.textContent = '示例加载失败：' + error.message; state.className = 'pill err'; }
    }
  }
  function renderRouteResult(result) {
    const hint = $('route-summary-hint');
    const verdict = $('route-verdict');
    const tbody = $('route-steps').querySelector('tbody');
    const detail = $('route-detail');
    if (hint) {
      hint.textContent = '网络 ' + (result.network_id || '—') + ' · 机器人 ' + (result.robot_id || '—') +
        ' · λ=' + fmt(result.lambda, 2) + ' · ' + (result.start || '?') + ' → ' + (result.goal || '?');
    }
    if (result.verdict === 'ROUTE') {
      verdict.textContent = 'ROUTE · 有路';
      $('route-cost').textContent = fmt(result.total_cost, 3);
      $('route-time').textContent = fmt(result.time_s, 2);
      $('route-risk').textContent = fmt(result.risk, 4);
      $('route-success').textContent = capPct(result.success_probability) +
        ' (' + fmt(result.success_probability, 4) + ')';
      tbody.innerHTML = (result.steps || []).map((step, index) =>
        '<tr title="' + escapeHtml(step.time_basis || '') + '">' +
        '<td>' + (index + 1) + '</td>' +
        '<td>' + escapeHtml(step.edge_id) + ' · ' + escapeHtml(step.from) + '→' + escapeHtml(step.to) +
        (step.direction === 'reverse' ? ' <span class="hint">反向</span>' : '') + '</td>' +
        '<td>' + escapeHtml(step.terrain) + '</td>' +
        '<td>' + fmt(step.speed_mps, 2) + '</td>' +
        '<td>' + fmt(step.time_s, 2) + '</td>' +
        '<td>' + capPct(step.probability) + '</td>' +
        '<td>' + fmt(step.risk, 3) + '</td>' +
        '<td>' + fmt(step.cost, 3) + '</td></tr>').join('');
      detail.textContent = JSON.stringify({
        cost_formula: result.cost_formula,
        conservative_p_formula: result.conservative_p_formula,
        route_success_formula: result.route_success_formula,
        explored: result.explored,
        skipped: result.skipped,
        capability_trials: result.capability_trials,
        capability_invalid_lines: result.capability_invalid_lines,
      }, null, 2);
    } else {
      verdict.textContent = 'NO_ROUTE · 无路（' + (result.reason || '—') + '）';
      $('route-cost').textContent = '—';
      $('route-time').textContent = '—';
      $('route-risk').textContent = '—';
      $('route-success').textContent = '—';
      tbody.innerHTML = '';
      const reasons = {
        E_ROUTE_NO_CAPABILITY: '能力表里没有与任何边地形/速度匹配的机器人记录；先去运行或录入能力表。',
        E_ROUTE_NO_PATH: '已有能力数据但不存在从起点到终点的可用路径（起终点不连通或保守成功率 p=0）。',
      };
      detail.textContent = JSON.stringify({
        reason: result.reason,
        reason_zh: reasons[result.reason] || '',
        skipped: result.skipped,
        explored: result.explored,
        capability_trials: result.capability_trials,
        capability_invalid_lines: result.capability_invalid_lines,
      }, null, 2);
    }
    setPill('route-state', result.verdict === 'ROUTE' ? '规划完成' : '无路', result.verdict === 'ROUTE' ? 'on' : 'err');
  }
  async function planRoute() {
    const network = applyRouteNetwork(true);
    const state = $('route-state');
    if (!network) {
      state.textContent = '路网无效：请检查 JSON 与 nodes';
      state.className = 'pill err';
      return;
    }
    const robot = $('route-robot').value;
    const start = $('route-start').value;
    const goal = $('route-goal').value;
    const lambda = Number($('route-lambda').value);
    if (!robot) { state.textContent = '缺少机器人'; state.className = 'pill err'; return; }
    if (!start || !goal) { state.textContent = '请选择起点和终点'; state.className = 'pill err'; return; }
    if (!isFinite(lambda) || lambda < 0) {
      state.textContent = 'λ 需为 >=0 的有限数'; state.className = 'pill err'; return;
    }
    $('route-plan').disabled = true;
    state.textContent = '规划中…';
    state.className = 'pill';
    try {
      const result = await fetchJson(agentBase() + '/api/route/plan', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ network: network, robot_id: robot, start: start, goal: goal, lambda: lambda }),
      });
      renderRouteResult(result);
    } catch (error) {
      state.textContent = '规划失败';
      state.className = 'pill err';
      $('route-verdict').textContent = '错误：' + error.message;
      $('route-detail').textContent = error.message;
    } finally {
      $('route-plan').disabled = false;
    }
  }
  function bindRoute() {
    if (!$('route-card')) return;
    $('route-apply').addEventListener('click', () => applyRouteNetwork(false));
    $('route-sample-load').addEventListener('click', loadRouteSample);
    $('route-plan').addEventListener('click', planRoute);
    $('agent-url').addEventListener('change', () => { /* robot select follows capability summary */ });
    if (!routeSampleRequested) {
      routeSampleRequested = true;
      loadRouteSample();
    }
  }

  // ---------------------------------------------------------------- wiring
  function escapeHtml(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, (char) => (
      { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));
  }
  const TAB_KEY = 'lite3-console-tab';
  const TAB_NAMES = ['task', 'free', 'gazebo', 'mujoco', 'stacks', 'monitor', 'route'];

  function showTab(name) {
    if (!TAB_NAMES.includes(name)) return;
    document.querySelectorAll('.tab-panel').forEach((panel) => {
      const on = panel.dataset.panel === name;
      panel.hidden = !on;
      panel.classList.toggle('active', on);
    });
    document.querySelectorAll('#console-tabs [data-tab]').forEach((button) => {
      button.classList.toggle('on', button.dataset.tab === name);
    });
    try { localStorage.setItem(TAB_KEY, name); } catch (error) { /* optional */ }
    if (name === 'gazebo' && el.cloudWrap && el.cloudWrap.open && typeof drawCloud === 'function') {
      drawCloud();
    }
  }

  function bindTabs() {
    document.querySelectorAll('#console-tabs [data-tab]').forEach((button) => {
      button.addEventListener('click', () => showTab(button.dataset.tab));
    });
    window.addEventListener('hashchange', () => {
      const name = (location.hash || '').slice(1);
      if (TAB_NAMES.includes(name)) showTab(name);
    });
    let saved = '';
    try { saved = localStorage.getItem(TAB_KEY) || ''; } catch (error) { /* optional */ }
    const fromHash = (location.hash || '').slice(1);
    showTab(TAB_NAMES.includes(fromHash) ? fromHash : (TAB_NAMES.includes(saved) ? saved : 'task'));
  }

  function bind() {
    bindTabs();
    el.bridgeUrl.value = 'ws://' + (location.hostname || '127.0.0.1') + ':9090';
    el.connect.addEventListener('click', connect);
    el.mapSelect.addEventListener('change', () => selectMap(el.mapSelect.value));
    el.surface.addEventListener('change', () => {
      if (el.surface.value !== 'custom') {
        const surface = (current && current.surfaces || []).find((s) => s.id === el.surface.value);
        if (surface) el.goalZ.value = Number(surface.z).toFixed(2);
      }
    });
    el.modeGoal.addEventListener('click', () => {
      clickMode = 'goal'; el.modeGoal.classList.add('on'); el.modeStart.classList.remove('on');
    });
    el.modeStart.addEventListener('click', () => {
      clickMode = 'start'; el.modeStart.classList.add('on'); el.modeGoal.classList.remove('on');
    });
    el.canvas.addEventListener('click', (event) => {
      const point = canvasPoint(event);
      if (!point) return;
      if (clickMode === 'start') setStart(point); else addGoal(point);
    });
    el.send.addEventListener('click', sendSelected);
    el.sendAll.addEventListener('click', sendAll);
    el.btSend.addEventListener('click', () => {
      if (isReferenceMap()) { log('参考预览只读（非规划底图），请选支撑图后再交行为树', 'err'); return; }
      if (selected < 0 || !goals[selected]) { log('先在地图上选一个目标', 'err'); return; }
      if (!el.mapGuard.checked) { log(guardHint('交给行为树'), 'err'); return; }
      const goal = goals[selected];
      if (publishGoal(goal)) {
        renderGoals();
        log('已交给行为树（等待到点/超时）', 'ok');
      }
    });
    if (el.btCancel) el.btCancel.addEventListener('click', () => {
      const seq = Math.floor(Date.now() / 1000);
      if (pub('/nav/bt/cancel', 'std_msgs/String', { data: seq + ':all:ui' })) {
        log('已发 BT 取消（seq ' + seq + '），等待执行端 ack', 'ok');
      }
    });
    el.clear.addEventListener('click', () => {
      stopMission('清空目标');
      goals = []; start = null; selected = -1; renderGoals(); paintGoals(); updateMissionState();
    });
    el.goals.addEventListener('click', (event) => {
      const row = event.target.closest('tr[data-index]');
      if (!row) return;
      selected = parseInt(row.dataset.index, 10);
      renderGoals(); paintGoals();
    });
    el.refresh.addEventListener('click', refreshRosapi);
    el.overlayToggle.addEventListener('click', () => {
      overlay.enabled = !overlay.enabled;
      el.overlayToggle.classList.toggle('on', overlay.enabled);
      draw();
    });
    el.missionExportJson.addEventListener('click', exportMissionJson);
    el.missionExportCsv.addEventListener('click', exportMissionCsv);
    el.mapRefresh.addEventListener('click', refreshMapLibrary);
    el.mapGuard.addEventListener('change', () => {
      if (isReferenceMap()) { checkMapGuard(); return; }
      if (!el.mapGuard.checked) { el.mapGuardState.textContent = '未确认'; el.mapGuardState.className = 'pill err'; }
      else { el.mapGuardState.textContent = '已人工确认'; el.mapGuardState.className = 'pill on'; }
    });
    setInterval(missionTick, 200);
    el.estop.disabled = false;
    bindTeleop();
    bindCloud();
    bindStacks();
    bindScenarios();
    bindP4Suite();
    bindR5();
    bindFixedTask();
    bindFreeScenario();
    bindBtTree();
    bindCapability();
    bindRoute();
    setInterval(updateRates, 1000);
    loadConfig().finally(() => {
      loadClientRole();
      window.setTimeout(() => connect(), 250);
    });
  }
  async function loadConfig() {
    try {
      const response = await fetch('assets/console/config.json', { cache: 'no-store' });
      if (!response.ok) return;
      const config = await response.json();
      if (config.rosbridge) el.bridgeUrl.value = config.rosbridge;
      if (config.agent) el.agentUrl.value = config.agent;
      applyVizMode(vizMode, false);
      if (config.expected_rates) {
        TOPIC_SPECS.forEach((spec) => {
          if (config.expected_rates[spec.topic] != null) {
            spec.expect = Number(config.expected_rates[spec.topic]);
          }
        });
        renderRates();
      }
    } catch (error) { /* config is optional */ }
  }

  bind();
  applyVizMode(localStorage.getItem('lite3-viz-mode') || 'web', false);
  renderRates();
  renderGoals();
  updateMissionState();
  loadWorldIndex().finally(() => loadMaps());
})();
