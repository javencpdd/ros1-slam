/* Lite3 3D console: x86 simulation test tasks + map mission + monitor.
 * P2/P3 interaction layer only; formal/EVT/real-robot launch stays in CLI work orders. */
(function () {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const el = {
    bridgeUrl: $('bridge-url'), connect: $('connect'), bridgeStatus: $('bridge-status'),
    clientRole: $('client-role'), localRoleHint: $('local-role-hint'), localNote: $('local-note'),
    mapSelect: $('map-select'), surface: $('surface'), goalZ: $('goal-z'),
    cloudWrap: $('scene3d-wrap'), cloudSummary: $('scene3d-summary'),
    cloudCanvas: $('scene3d-canvas'), worldScene: $('world-scene'),
    cloudReset: $('scene3d-reset'), cloudHint: $('scene3d-hint'),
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
    teleopStatus: $('teleop-status'),
    fixedTaskSelect: $('fixed-task-select'), fixedTaskParams: $('fixed-task-params'),
    fixedTaskDispatch: $('fixed-task-dispatch'), fixedTaskStop: $('fixed-task-stop'),
    fixedTaskRefresh: $('fixed-task-refresh'),
    fixedTaskState: $('fixed-task-state'), fixedTaskMeta: $('fixed-task-meta'),
    fixedTaskRunMeta: $('fixed-task-run-meta'), fixedTaskLog: $('fixed-task-log'),
    freeScene: $('free-scene-select'), freeBtTree: $('free-bt-tree'),
    freeVisualize: $('free-visualize'),
    freeAlgGlobal: $('free-alg-global'),
    freeAlgLocal: $('free-alg-local'), freeInitialPose: $('free-initial-pose'),
    freeGoalPose: $('free-goal-pose'), freeRandomInitial: $('free-random-initial'),
    freeRandomGoal: $('free-random-goal'), freeDispatch: $('free-dispatch'),
    freeRefresh: $('free-refresh'), freeStop: $('free-stop'),
    freeState: $('free-state'), freeMeta: $('free-meta'),
    freePriorHint: $('free-prior-hint'),
    freeRunMeta: $('free-run-meta'), freeLog: $('free-log'),
    freeMappingType: $('free-mapping-type'), freeMappingWorld: $('free-mapping-world'),
    freeMappingBag: $('free-mapping-bag'),
    freeMappingDispatch: $('free-mapping-dispatch'), freeMappingStop: $('free-mapping-stop'),
    freeMappingRefresh: $('free-mapping-refresh'),
    freeMappingState: $('free-mapping-state'), freeMappingMeta: $('free-mapping-meta'),
    freeMappingRunMeta: $('free-mapping-run-meta'), freeMappingLog: $('free-mapping-log'),
    freeMapPcd: $('free-map-pcd'), freeMapPcdRefresh: $('free-map-pcd-refresh'),
    freeMapConvert: $('free-map-convert'), freeMapConvertState: $('free-map-convert-state'),
    freeMapConvertMeta: $('free-map-convert-meta'),
    freePcdCatalog: $('free-pcd-catalog'), freePcdCatalogRefresh: $('free-pcd-catalog-refresh'),
    freePcdCatalogState: $('free-pcd-catalog-state'),
    freeLocalizationAlg: $('free-localization-alg'),
    freeLocalizationDuration: $('free-localization-duration'),
    freeLocalizationDispatch: $('free-localization-dispatch'),
    freeLocalizationState: $('free-localization-state'),
    freeLocalizationMeta: $('free-localization-meta'),
    vizBackend: $('viz-backend'), foxgloveGuide: $('foxglove-guide'),
    foxgloveWs: $('foxglove-ws'),
  };

  const BT_STAGES = [
    ['wait_goal', '等目标'], ['request_path', '请求全局规划'], ['wait_path', '全局规划'],
    ['follow_path', '下发路径'], ['wait_arrival', '局部跟踪 / 到点确认'], ['dwell_at_goal', '到点停留'],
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
  ];

  let bridge = null;
  let online = false;
  let maps = [];
  let configuredAgent = '';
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
  let view3d = { yaw: -0.9, pitch: 0.55, dist: 10, center: [0, 0, 0], fitPending: true };
  let scene = { id: '', boxes: [], meshes: [], bounds: null, triCount: 0,
                cache: Object.create(null) };
  let worldIndex = [];
  let clientIdentity = { local: null, checked: false, reason: '' };
  let clientRoleTimer = null;
  let robotSceneLast = 0;
  let overlay = { enabled: true, global: null, local: null, tf: Object.create(null), robot: null };
  let mission = { active: false, queue: [], index: -1, goal: null, sentAt: 0, sentSecs: 0,
                  pathM: 0, lastPose: null, error: null,
                  timeoutS: 60, continueOnFail: false,
                  btSentSeq: 0, btHandledSeq: null };
  const btStatus = { parsed: null };
  // Keep the selected simulation's display separate from rosbridge mission receipts.
  const btView = { run: null, parsed: null, local: null, expires: 0, localExpires: 0,
                   message: '等待 BT 状态', globalExpires: 0, replies: '' };

  // ---------------------------------------------------------------- utilities
  function formatAge(seconds) {
    if (seconds == null || !Number.isFinite(seconds)) return '—';
    const s = Math.max(0, Number(seconds));
    if (s < 60) return s.toFixed(1) + ' s';
    if (s < 3600) return (s / 60).toFixed(1) + ' min';
    if (s < 86400) return (s / 3600).toFixed(1) + ' h';
    return (s / 86400).toFixed(1) + ' 天';
  }
  function formatStamp(epoch) {
    if (!epoch) return '';
    const d = new Date(Number(epoch) * 1000);
    if (Number.isNaN(d.getTime())) return '';
    return d.toLocaleString('zh-CN', { hour12: false });
  }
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
        ? '（agent 不可达，检查 ' + agentBase() + ' 与 CONSOLE_AGENT_BIND）' : '';
      log('地图库刷新失败：' + error.message + hint, 'err');
    }
  }
  function selectMap(id) {
    if (mission.active) stopMission('切换地图');
    current = maps.find((m) => m.id === id) || null;
    mapImage = null;
    view = null;
    goals = []; start = null; selected = -1;
    el.mapGuard.checked = false;
    checkMapGuard();
    if (!current) return;
    selectWorldForMap(current);
    paintGoals();
    const img = new Image();
    img.onload = () => {
      if (!current || current.id !== id) return;
      mapImage = img; draw(); updateMeta(); updateSurfaces(); updateMissionState();
    };
    img.onerror = () => {
      if (current && current.id === id) el.mapMeta.textContent = '预览图加载失败：' + current.preview;
    };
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
    paintObstacles(ctx);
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
    if (!patrolEditor || !patrolEditor.enabled() || (patrolRun && patrolRun.run_id === btView.run))
      paintOverlay(ctx);
    paintGoals(ctx);
    if (patrolEditor) patrolEditor.paint(ctx, current, mapToPixel);
  }
  function paintObstacles(ctx) {
    if (!current || !current.obstacles || !view || !mapImage) return;
    ctx.save();
    ctx.strokeStyle = 'rgba(255,130,80,.9)';
    ctx.fillStyle = 'rgba(255,130,80,.16)';
    ctx.lineWidth = 1.2;
    current.obstacles.forEach((obstacle) => {
      const min = obstacle && obstacle.min;
      const max = obstacle && obstacle.max;
      if (!Array.isArray(min) || !Array.isArray(max)) return;
      const a = mapToPixel(Number(min[0]), Number(max[1]));
      const b = mapToPixel(Number(max[0]), Number(min[1]));
      if (!a || !b) return;
      const x = Math.min(a.x, b.x), y = Math.min(a.y, b.y);
      const w = Math.abs(b.x - a.x), h = Math.abs(b.y - a.y);
      if (w < 1 || h < 1) return;
      ctx.fillRect(x, y, w, h);
      ctx.strokeRect(x, y, w, h);
    });
    ctx.restore();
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
    if (!chain) { overlay.robot = null; requestRobotSceneDraw(); return; }
    let p = [0, 0, 0];
    let q = { x: 0, y: 0, z: 0, w: 1 };
    for (let i = chain.length - 1; i >= 0; i--) {
      p = applyTF(chain[i], p);
      q = quatMul(chain[i].rotation || { x: 0, y: 0, z: 0, w: 1 }, q);
    }
    overlay.robot = { x: p[0], y: p[1], z: p[2], yaw: quatYaw(q) };
    requestRobotSceneDraw();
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

  // ---------------------------------------------------------------- 3D entity scene
  function scenePrimitiveCount() { return scene.boxes.length + scene.meshes.length; }
  function updateSceneSummary() {
    const parts = [];
    if (scenePrimitiveCount()) {
      parts.push('实体 ' + scene.boxes.length + ' box' +
        (scene.triCount ? ' / ' + scene.triCount + ' 面' : ''));
    } else {
      parts.push('未加载实体世界');
    }
    parts.push('拖拽旋转 / 滚轮缩放');
    el.cloudSummary.textContent = '3D 场景 · ' + parts.join(' · ');
  }
  function fitView(force) {
    if (!force && !view3d.fitPending) return;
    let bounds = scenePrimitiveCount() ? scene.bounds : null;
    if (overlay.robot && !bounds) {
      const robot = overlay.robot;
      const z = Number.isFinite(robot.z) ? robot.z : 0.15;
      bounds = [robot.x, robot.y, z - 0.1, robot.x, robot.y, z + 0.6];
    }
    if (!bounds) return;
    view3d.center = [(bounds[0] + bounds[3]) / 2, (bounds[1] + bounds[4]) / 2,
                     (bounds[2] + bounds[5]) / 2];
    const span = Math.max(bounds[3] - bounds[0], bounds[4] - bounds[1],
                          bounds[5] - bounds[2], 1.0);
    view3d.dist = span * 1.5;
    view3d.fitPending = false;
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
    view3d.fitPending = true;
    updateSceneSummary();
    drawScene3d();
    const skipped = payload.stats && payload.stats.skipped ? payload.stats.skipped.length : 0;
    log('实体世界 ' + id + '：' + scene.boxes.length + ' box / ' + scene.triCount + ' 面' +
        (skipped ? '（跳过 ' + skipped + ' 项）' : ''), 'ok');
  }
  async function loadWorldScene(id) {
    if (!id) {
      scene.id = ''; scene.boxes = []; scene.meshes = []; scene.bounds = null;
      scene.triCount = 0; view3d.fitPending = true;
      updateSceneSummary(); drawScene3d();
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
    if (text.includes('stair_lab') || text.includes('stairstudy') || text.includes('test_yard')) return 'test_yard';
    return '';
  }
  function selectWorldForMap(map) {
    const id = worldForMap(map);
    el.worldScene.value = id;
    loadWorldScene(id);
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
  function drawScene3d() {
    const canvas = el.cloudCanvas;
    const ctx = canvas.getContext('2d');
    const width = canvas.width, height = canvas.height;
    ctx.fillStyle = '#04080d';
    ctx.fillRect(0, 0, width, height);
    const showSolid = scenePrimitiveCount() > 0;
    const showRobot = !!overlay.robot;
    const showPath = !!(overlay.global || overlay.local);
    if (!showSolid && !showRobot && !showPath) {
      ctx.fillStyle = '#8899ab';
      ctx.font = '12px ui-monospace,monospace';
      ctx.fillText('未加载实体世界；在“世界”下拉框选择 m1_world / demo_two_floor / open / test_yard。', 16, 24);
      return;
    }
    fitView(false);
    const [cx, cy, cz] = view3d.center;
    const dist = view3d.dist;
    const cp = [cx + dist * Math.cos(view3d.yaw) * Math.cos(view3d.pitch),
                cy + dist * Math.sin(view3d.yaw) * Math.cos(view3d.pitch),
                cz + dist * Math.sin(view3d.pitch)];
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
    const draw3DPath = (message, colour, width) => {
      const poses = message && Array.isArray(message.poses) ? message.poses : [];
      if (!poses.length) return;
      ctx.save();
      ctx.strokeStyle = colour;
      ctx.lineWidth = width;
      ctx.globalAlpha = 0.9;
      ctx.beginPath();
      let started = false;
      poses.forEach((item) => {
        const position = (item.pose && item.pose.position) || item.position;
        if (!position) return;
        const screen = project([position.x, position.y, position.z == null ? 0 : position.z]);
        if (!screen) { started = false; return; }
        if (!started) { ctx.moveTo(screen.x, screen.y); started = true; }
        else ctx.lineTo(screen.x, screen.y);
      });
      if (started) ctx.stroke();
      ctx.restore();
    };
    items.sort((a, b) => b.depth - a.depth);
    items.forEach((item) => {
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

    draw3DPath(overlay.global, '#4cc9f0', 2.2);
    draw3DPath(overlay.local, '#ffb703', 1.8);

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
    const z0 = scene.bounds ? scene.bounds[2] : 0;
    const z1 = scene.bounds ? scene.bounds[5] : 1;
    const layers = [];
    if (showSolid) layers.push(scene.boxes.length + ' box / ' + scene.triCount + ' 面');
    ctx.fillText('z ' + z0.toFixed(2) + '…' + z1.toFixed(2) + ' m · ' + layers.join(' + '), 10, 18);
    ctx.fillStyle = 'rgba(255,209,102,.9)';
    ctx.fillText(overlay.robot
      ? '载体 x=' + overlay.robot.x.toFixed(2) + ' y=' + overlay.robot.y.toFixed(2) +
        ' z=' + (Number.isFinite(overlay.robot.z) ? overlay.robot.z.toFixed(2) : '—') +
        '（Gazebo 方盒载体，无腿）'
      : '载体位姿：未收到 TF map→base_link', 10, 34);
  }
  function bindScene3d() {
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
      view3d.yaw -= dx * 0.008;
      view3d.pitch = Math.max(0.08, Math.min(1.45, view3d.pitch + dy * 0.006));
      drawScene3d();
    });
    const end = () => { drag = null; canvas.style.cursor = 'grab'; };
    canvas.addEventListener('pointerup', end);
    canvas.addEventListener('pointercancel', end);
    canvas.addEventListener('wheel', (event) => {
      event.preventDefault();
      view3d.dist *= Math.exp(event.deltaY * 0.0015);
      drawScene3d();
    }, { passive: false });
    el.cloudWrap.addEventListener('toggle', () => { if (el.cloudWrap.open) drawScene3d(); });
    el.view3dJump.addEventListener('click', () => {
      showTab('gazebo');
      el.cloudWrap.open = true;
      el.cloudWrap.scrollIntoView({ behavior: 'smooth', block: 'center' });
      drawScene3d();
    });
    el.cloudReset.addEventListener('click', () => {
      fitView(true);
      drawScene3d();
    });
    el.worldScene.addEventListener('change', () => loadWorldScene(el.worldScene.value));
    el.vizBackend.addEventListener('change', () => applyVizMode(el.vizBackend.value, true));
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
      log('当前是参考预览（非规划底图，只读），不可添加目标；请选支撑图（two_floor_nav / selfbuilt_*）', 'err');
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
    el.goals.innerHTML = rows.join('') || '<tr><td colspan="10" style="color:#8899ab">地图卡只读；请在任务卡下发测试</td></tr>';
  }
  function publishStart(fromClick) {
    if (!start) return;
    apiTask({ type: 'start3d', idempotency_key: taskKey(), generation: 1,
              map: taskMap(),
              start: { x: start.x, y: start.y, z: start.z || 0, yaw: start.yaw || 0 } })
      .then((task) => { if (task) log((fromClick ? '设起点并' : '') + '提交 3D 起点到任务 API', 'ok'); });
  }
  function goalOwner() {
    return null;
  }
  function publishGoal(goal) {
    if (isReferenceMap()) {
      goal.state = '失败';
      log('参考预览只读（非规划底图），不支持下发目标', 'err');
      return false;
    }
    if (!goalOwner()) {
      goal.state = '失败';
      log('手动 3D 目标需外部 BT 作业环境；固定/自由测试请在任务卡中下发', 'err');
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
      '（地图 world：' + mapWorld + '；请确认与固定/自由任务使用的 world 一致）';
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
  function requestRobotSceneDraw() {
    if (!el.cloudWrap || !el.cloudWrap.open) return;
    const now = performance.now();
    if (now - robotSceneLast < 200) return;
    robotSceneLast = now;
    drawScene3d();
  }
  function setRobotPose(x, y, yaw, z) {
    overlay.robot = { x: x, y: y, z: z == null ? 0 : z, yaw: yaw == null ? 0 : yaw };
    requestRobotSceneDraw();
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

  // ---------------------------------------------------------------- agent base / client role
  function agentBase() {
    const value = (configuredAgent || '').trim().replace(/\/$/, '');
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
      if (bridge && online) {
        VIZ_HEAVY_TOPICS.forEach((topic) => {
          try { bridge.unsubscribe(topic); } catch (e) {}
        });
      }
      log('已切到 Foxglove：停 3D 实体渲染与 /tf 等监视订阅（保留 /nav/bt/status）；'
          + 'rosbridge 保持给 Foxglove 用', 'ok');
    } else {
      if (bridge && online) setupSubscriptions();
      log('已切回网页内建 3D 实体场景', 'ok');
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
    const parsed = window.MissionEvents.parseStatus(text);
    if (!parsed) return;
    btStatus.parsed = parsed;
    if (!btView.run) {
      btView.replies = '';
      showBtSample(parsed, window.MissionEvents.STALE_MS);
    }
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
  function renderBtStage(status, label) {
    if (!el.btStage) return;
    const nodes = status && Array.isArray(status.nodes) ? status.nodes : [];
    if (!nodes.length) {
      el.btStage.innerHTML = '';
      el.mBtStage.textContent = label;
      if (el.mBtMission) el.mBtMission.textContent = '—';
      return;
    }
    const byName = {};
    nodes.forEach((node) => { if (node && node.name) byName[node.name] = node.status; });
    el.btStage.innerHTML = '';
    BT_STAGES.forEach(([name, label]) => {
      const state = byName[name] || 'IDLE';
      const chip = document.createElement('span');
      chip.className = 'bt-node bt-' + String(state).toLowerCase();
      chip.textContent = label;
      chip.title = name + ' · ' + state;
      el.btStage.appendChild(chip);
    });
    const parts = [label,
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
  // Browser never writes ROS directly: teleop/estop go through the console
  // agent HTTP API, which validates the active manual free-mapping run and
  // publishes to the safety mux app/estop topics via rosbridge.
  // 时间基线序号，页面刷新/多标签重开不会回退到 1 而被后端当旧包忽略。
  let teleopSeq = Date.now() * 1000;
  let teleopLastError = '';
  let teleopLastErrorAt = 0;
  function teleopRunId() {
    return (freeMappingState.manualActive && freeMappingState.activeRun)
      ? freeMappingState.activeRun : '';
  }
  function updateTeleopSession() {
    if (!el.teleopStatus) return;
    if (estopLatched) {
      el.teleopStatus.textContent = '急停锁存';
      el.teleopStatus.className = 'pill err';
    } else if (teleopRunId()) {
      el.teleopStatus.textContent = '手动建图可遥控';
      el.teleopStatus.className = 'pill on';
    } else {
      el.teleopStatus.textContent = '需先开始手动建图';
      el.teleopStatus.className = 'pill';
    }
  }
  function updateEstopUi() {
    el.estop.disabled = estopLatched;
    el.unlock.disabled = !estopLatched;
    el.estopState.textContent = estopLatched ? '急停锁存' : '未急停';
    el.estopState.className = 'pill ' + (estopLatched ? 'err' : '');
  }
  function noteTeleopError(message) {
    const now = performance.now();
    if (message === teleopLastError && now - teleopLastErrorAt < 2000) return;
    teleopLastError = message;
    teleopLastErrorAt = now;
    log('遥控请求失败：' + message, 'err');
  }
  async function postTeleop(path, body) {
    const response = await fetch(agentBase() + path, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    let payload = {};
    try { payload = await response.json(); } catch (error) { payload = {}; }
    if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
    teleopLastError = '';
    return payload;
  }
  function publishApp(v, w) {
    const runId = teleopRunId();
    if (!runId) {
      if (v || w) noteTeleopError('需先开始手动自由建图');
      return Promise.resolve(false);
    }
    teleopSeq += 1;
    return postTeleop('/api/teleop/cmd',
                       { run_id: runId, linear: v, angular: w, seq: teleopSeq })
      .then((payload) => {
        if (payload.ignored) {
          stopTeleop(false);
          if (el.deadman) el.deadman.textContent = '遥控序号过期';
          noteTeleopError('遥控序号过期（页面已刷新或多标签），请重试或刷新页面');
          return false;
        }
        updateTeleopSession();
        return true;
      })
      .catch((error) => { noteTeleopError(error.message); return false; });
  }
  function publishEstop(on) {
    const runId = teleopRunId();
    if (!runId) return Promise.resolve(false);
    return postTeleop('/api/teleop/estop', { run_id: runId, on: !!on });
  }
  function setCommand(v, w, holding) {
    if (estopLatched) return;
    if (!teleopRunId()) {
      if (v || w) noteTeleopError('需先开始手动自由建图');
      if (teleop.active) stopTeleop(false);
      return;
    }
    const wasActive = teleop.active;
    teleop.v = v; teleop.w = w; teleop.holding = !!holding;
    teleop.active = !!(v || w); teleop.last = performance.now();
    el.deadman.textContent = teleop.active ? (teleop.holding ? '按住发送' : '发送中') : '空闲';
    if (!teleop.active && wasActive) publishApp(0, 0);
  }
  function stopTeleop(sendZero) {
    const hadCommand = teleop.active || !!(teleop.v || teleop.w);
    teleop.active = false; teleop.v = 0; teleop.w = 0; teleop.holding = false;
    el.deadman.textContent = '空闲';
    if (sendZero && hadCommand) publishApp(0, 0);
  }
  function teleopTick() {
    if (estopLatched) return;
    if (!teleopRunId()) {
      if (teleop.active) stopTeleop(false);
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
  function resetTeleopForInactiveRun() {
    teleop.active = false; teleop.v = 0; teleop.w = 0; teleop.holding = false;
    if (el.deadman) el.deadman.textContent = '空闲';
    if (estopLatched) {
      estopLatched = false;
      updateEstopUi();
    }
    updateTeleopSession();
  }
  async function setEstop(on) {
    if (!on) {
      const runId = teleopRunId();
      if (!runId) {
        estopLatched = false;
        updateEstopUi();
        updateTeleopSession();
        return;
      }
      try {
        await publishEstop(false);
        estopLatched = false;
        updateEstopUi();
        log('急停解除', 'ok');
      } catch (error) {
        noteTeleopError(error.message);
      }
      updateTeleopSession();
      return;
    }
    const runId = teleopRunId();
    if (!runId) {
      stopMission('急停');
      stopTeleop(false);
      log('急停：当前没有运行中的手动自由建图（安全 mux 未启动）', 'err');
      return;
    }
    estopLatched = true;
    updateEstopUi();
    stopTeleop(false);
    stopMission('急停');
    updateTeleopSession();
    try {
      await publishEstop(true);
      log('急停：后端已向 /robot/safety/estop_cmd_vel 持续发布零速并锁存；解锁前遥控锁定', 'err');
    } catch (error) {
      log('急停请求失败（本地已锁定遥控，不再发非零命令）：' + error.message, 'err');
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
    updateTeleopSession();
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

  // ---------------------------------------------------------------- fixed test tasks + free scenario
  const fixedState = { catalog: null, selected: null, activeRun: null, timer: null, liveTimer: null, liveRun: null };
  const freeState = { catalog: null, activeRun: null, timer: null, liveTimer: null, liveRun: null };
  let patrolEditor;
  let patrolRun = null, patrolReceipts = null;
  function renderPatrolProgress() {
    const sameRun = patrolRun && patrolRun.run_id === btView.run;
    const status = sameRun ? btView.parsed : null;
    window.Patrol.progress($('free-patrol-progress'), patrolRun, status, patrolReceipts);
    const terminal = patrolRun && !btView.run && !btView.parsed &&
      ['failed', 'cancelled', 'done'].includes(patrolRun.status);
    window.Patrol.progress($('bt-patrol-progress'), sameRun || terminal ? patrolRun : null,
                           status, patrolReceipts);
  }
  const freeMappingState = { catalog: null, activeRun: null, manualActive: false, timer: null, liveTimer: null, liveRun: null };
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
      // 单值角色由后端默认值固定发送，不在表单里制造“可选择”的假下拉。
      if (param.type === 'select' && (param.options || []).length <= 1) return;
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
      } else if (param.type === 'number') {
        control = document.createElement('input');
        control.type = 'number';
        control.min = param.min != null ? param.min : '';
        control.max = param.max != null ? param.max : '';
        control.step = param.step != null ? param.step : 1;
        control.style.width = '85px';
        control.dataset.paramId = param.id;
        control.dataset.paramType = 'number';
        control.value = param.default != null ? param.default : '';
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
  function currentFreeScene() {
    const free = freeState.catalog;
    const nav = free && free.navigation;
    if (!nav) return null;
    const id = el.freeScene ? el.freeScene.value : (nav.defaults && nav.defaults.scene);
    return (nav.scenes || []).find((item) => item.id === id) || (nav.scenes || [])[0] || null;
  }
  function renderFreeMeta() {
    const free = freeState.catalog;
    const nav = free && free.navigation;
    const scene = currentFreeScene();
    if (!el.freeMeta || !nav || !scene) return;
    const initial = scene.initial_points || nav.initial_points || [];
    const goals = scene.goal_points || nav.goal_points || [];
    const selfbuiltCount = (nav.scenes || []).filter((item) => item.selfbuilt).length;
    el.freeMeta.textContent = '自由导航测试｜先验地图/场景：' + scene.label +
      '（' + scene.map_id + '，' + (scene.selfbuilt ? '自建 PCD 地图' : '声明支撑图') + '）' +
      '｜ 已登记自建 PCD 地图 ' + selfbuiltCount + ' 个' +
      '｜ 随机点：初始 ' + initial.length + ' 个 / 目标 ' + goals.length + ' 个' +
      ' ｜ 规划：' + [el.freeAlgGlobal, el.freeAlgLocal]
        .map((node) => node ? node.value : '—').join(' / ') +
      ' ｜ 建图/定位固定：prebuilt_map / carrier（Gazebo 绑定）' +
      ' ｜ BT：' + (el.freeBtTree ? el.freeBtTree.value : '—');
    renderFreePriorHint(scene);
  }
  function renderFreePriorHint(scene) {
    if (!el.freePriorHint || !scene) return;
    const world = scene.world || '—';
    const names = Array.isArray(scene.pcd_map_names) ? scene.pcd_map_names : [];
    if (scene.selfbuilt) {
      el.freePriorHint.className = 'map-meta';
      const capture = scene.capture;
      const source = capture ? capture.algorithm + ' / ' + capture.id : '旧版登记，来源待核';
      el.freePriorHint.textContent = '先验地图：自建 PCD 地图 ' + scene.map_id +
        '（来源：' + source + '）';
      return;
    }
    if (!scene.pcd_map_count) {
      el.freePriorHint.className = 'map-meta priori-warn';
      el.freePriorHint.textContent = '提示：当前 Gazebo 仿真地图 ' + world +
        ' 暂无对应 PCD 地图；当前使用声明几何支撑图 ' + (scene.map_id || '—') +
        '。如需自建 PCD 先验地图，请先在「自由建图测试」建图，再在「PCD 地图」卡片转换登记。';
      return;
    }
    el.freePriorHint.className = 'map-meta priori-warn';
    el.freePriorHint.textContent = '提示：Gazebo 仿真地图 ' + world + ' 已有 ' + scene.pcd_map_count +
      ' 张 PCD 地图（' + names.join(', ') + '）；当前场景仍使用声明几何支撑图 ' +
      (scene.map_id || '—') + '，如需自建 PCD 先验请在「场景 / 先验地图」选择对应「自建 PCD 地图」。';
  }
  function applyFreeSceneDefaults(force) {
    const free = freeState.catalog;
    const nav = free && free.navigation;
    const scene = currentFreeScene();
    if (!nav || !scene) return;
    const initial = scene.default_initial_pose || (scene.initial_points || [])[0] || nav.defaults.initial_pose;
    const goal = scene.default_goal_pose || (scene.goal_points || [])[0] || nav.defaults.goal_pose;
    if (el.freeInitialPose && (force || !el.freeInitialPose.value)) el.freeInitialPose.value = (initial || []).join(',');
    if (el.freeGoalPose && (force || !el.freeGoalPose.value)) el.freeGoalPose.value = (goal || []).join(',');
    if (patrolEditor) patrolEditor.changeScene(scene);
    renderFreeMeta();
  }
  function fillFreeCatalog(free) {
    if (!free) return;
    freeState.catalog = free;
    const nav = free.navigation || {};
    fillSelect(el.freeScene, nav.scenes || [], nav.defaults && nav.defaults.scene);
    fillSelect(el.freeBtTree, nav.bt_trees || [], nav.defaults && nav.defaults.bt_tree);
    fillSelect(el.freeAlgGlobal, (nav.algorithms || {}).global || [], nav.defaults && nav.defaults.algorithms.global);
    fillSelect(el.freeAlgLocal, (nav.algorithms || {}).local || [], nav.defaults && nav.defaults.algorithms.local);
    if (el.freeVisualize) el.freeVisualize.checked = (patrolEditor && patrolEditor.enabled()) ||
      !!(nav.defaults && nav.defaults.visualize);
    const mapping = free.mapping || {};
    if (el.freeMappingType) {
      fillSelect(el.freeMappingType, mapping.tools || [], mapping.defaults && mapping.defaults.tool);
      fillSelect(el.freeMappingWorld, mapping.worlds || [], mapping.defaults && mapping.defaults.world);
      if (el.freeMappingBag) el.freeMappingBag.checked = !!(mapping.defaults && mapping.defaults.record_bag);
      applyFreeMappingControls();
    }
    const localization = free.localization || { enabled: false, reason: '暂无自由定位测试适配器' };
    const locEnabled = !!localization.enabled;
    if (el.freeLocalizationDispatch) el.freeLocalizationDispatch.disabled = !locEnabled;
    if (el.freeLocalizationAlg) el.freeLocalizationAlg.disabled = !locEnabled;
    if (el.freeLocalizationDuration) el.freeLocalizationDuration.disabled = !locEnabled;
    if (el.freeLocalizationState) el.freeLocalizationState.textContent = locEnabled ? '未运行' : '未启用';
    if (el.freeLocalizationMeta) {
      el.freeLocalizationMeta.textContent = locEnabled
        ? '自由定位测试已启用'
        : '自由定位测试未启用：' + (localization.reason || '暂无适配器');
    }
    applyFreeSceneDefaults(false);
  }
  function currentFreeMappingTool() {
    const free = freeState.catalog;
    const mapping = free && free.mapping;
    if (!mapping) return null;
    const id = el.freeMappingType ? el.freeMappingType.value : (mapping.defaults && mapping.defaults.tool);
    return (mapping.tools || []).find((item) => item.id === id) || (mapping.tools || [])[0] || null;
  }
  function applyFreeMappingControls() {
    const tool = currentFreeMappingTool();
    if (!tool) return;
    if (el.freeMappingBag) {
      el.freeMappingBag.disabled = !tool.supports_bag;
      if (!tool.supports_bag) el.freeMappingBag.checked = false;
    }
    if (el.freeMappingDispatch) {
      el.freeMappingDispatch.textContent = '开始建图（手动遥控）';
    }
    if (el.freeMappingMeta) {
      el.freeMappingMeta.textContent = '自由建图测试（仅手动遥控）：' + tool.label +
        ' ｜ 世界 ' + (el.freeMappingWorld ? el.freeMappingWorld.value : '—') +
        ' ｜ 开始后用「③ Gazebo 视图与遥控 → 仿真机器人遥控」驾驶，结束点击「结束建图并保存」归档 PCD' +
        (tool.supports_bag ? ' ｜ 支持录制 bag' : ' ｜ 不录制 bag');
    }
    updateTeleopSession();
  }
  function syncFreeMappingRun(run) {
    if (!run || run.scenario !== 'sim_tool' || run.tool !== 'mapping_save') return;
    const active = run.status === 'starting' || run.status === 'running';
    const manualActive = active && !!run.manual && !run.stop_requested;
    if (run.run_id) freeMappingState.activeRun = run.run_id;
    freeMappingState.manualActive = manualActive;
    if (el.freeMappingStop) el.freeMappingStop.disabled = !manualActive;
    if (el.freeMappingDispatch) el.freeMappingDispatch.disabled = active;
    if (el.freeMappingRefresh) el.freeMappingRefresh.disabled = active;
    if (!manualActive) resetTeleopForInactiveRun();
    updateTeleopSession();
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
  function applyLiveTelemetry(live, runId, serverMs) {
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
    if (btView.run === runId && live.projection) {
      const f = live.projection;
      if (f.observation !== 'current' || f.task_session !== runId || f.terminal) {
        clearBtSample(f.terminal ? '正在结束任务' : 'BT 状态已过期');
        return;
      }
      if (patrolRun && patrolRun.run_id === runId) patrolReceipts = live.mission_progress;
      const ttl = f.expires_ms - live.server_ms;
      if (!(ttl > 0)) { clearBtSample('BT 状态已过期'); return; }
      btView.projection = f;
      btView.replies = '';
      showBtSample({ ...f, event: f.reason, tree: f.tree, current_seq: f.current_seq,
                     goal_seq: f.current_seq, root: f.nodes[0].status }, ttl, null, 0);
      return;
    }
    if (btView.run === runId && live.bt_status) {
      if (patrolRun && patrolRun.run_id === runId) patrolReceipts = live.mission_progress;
      const global = live.global_status || {};
      const replies = Array.isArray(global.results) ? global.results.slice(-4) : [];
      btView.replies = replies.filter(Boolean).map(r =>
        r.points ? r.points + ' 点' : '失败 ' + r.error).join(' → ');
      const remaining = window.MissionEvents.remainingMs(global.running_at, serverMs);
      btView.globalExpires = remaining ? performance.now() + remaining : 0;
      const parsed = window.MissionEvents.parseStatus(live.bt_status);
      const ttl = window.MissionEvents.remainingMs(live.bt_received_at, serverMs);
      const localTtl = window.MissionEvents.remainingMs(live.local_received_at, serverMs);
      if (parsed && ttl) showBtSample(parsed, ttl, live.local_status, localTtl);
      else clearBtSample(parsed ? 'BT 状态已过期' : 'BT 状态格式异常');
    }
    try { drawScene3d(); } catch (error) { /* 3D not ready */ }
  }
  function startLivePolling(runId, state) {
    if (!runId) return;
    if (state.liveTimer && state.liveRun === runId) return;
    if (state.liveTimer) clearInterval(state.liveTimer);
    state.liveRun = runId;
    let pending = false;
    const poll = async () => {
      if (pending) return;
      pending = true;
      try {
        const response = await fetch(agentBase() + '/api/tasks/runs/' + encodeURIComponent(runId) + '/live',
                                     { cache: 'no-store' });
        if (!response.ok) return;
        const payload = await response.json();
        if (state.liveRun !== runId || !payload || !payload.ok || !payload.live) return;
        if (btView.run && btView.run !== runId) return;
        const serverMs = Date.parse(response.headers.get('Date')) || Date.now();
        applyLiveTelemetry(payload.live, runId, Math.max(serverMs, payload.live.updated_at * 1000 || 0));
      } catch (error) { /* live not ready yet */ }
      finally { pending = false; }
    };
    poll();
    state.liveTimer = setInterval(poll, 400);
  }
  function taskUi(kind) {
    if (kind === 'fixed') {
      return { state: el.fixedTaskState, runMeta: el.fixedTaskRunMeta, log: el.fixedTaskLog };
    }
    if (kind === 'freeMapping') {
      return { state: el.freeMappingState, runMeta: el.freeMappingRunMeta, log: el.freeMappingLog };
    }
    return { state: el.freeState, runMeta: el.freeRunMeta, log: el.freeLog };
  }
  function runStatusLabel(run) {
    const status = (run && run.status) || '—';
    if (status === 'cancelled') return '已停止';
    if ((status === 'starting' || status === 'running') && run.stop_requested) return '停止中';
    if (status === 'done' && run.acceptance_status === 'not_evaluated') {
      return run.execution_ok === true ? '已到达，未独立验收' : '运行已结束，未独立验收';
    }
    return status;
  }
  function syncRunStop(button, run) {
    if (!button) return;
    const active = !!(run && (run.status === 'starting' || run.status === 'running')
      && !run.stop_requested);
    button.disabled = !active;
  }
  async function stopTaskRun(runId, ui, button, label) {
    if (!runId) return;
    if (button) button.disabled = true;
    if (ui.state) ui.state.textContent = '停止中';
    try {
      const response = await fetch(agentBase() + '/api/tasks/runs/' + encodeURIComponent(runId) + '/stop', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}',
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      log(label + '已请求停止：' + runId, 'ok');
      if (ui.log) {
        ui.log.textContent = '[' + runId + '] ' +
          (payload.already_requested ? '停止请求已存在，等待清理…' : '已请求停止，等待任务收尾…');
      }
    } catch (error) {
      if (button) button.disabled = false;
      if (ui.state) ui.state.textContent = '运行中';
      if (ui.log) ui.log.textContent = '停止失败：' + error.message;
      log(label + '停止失败：' + error.message, 'err');
    }
  }
  async function refreshTaskRun(runId, state, ui) {
    if (!runId) return null;
    try {
      const response = await fetch(agentBase() + '/api/tasks/runs/' + encodeURIComponent(runId),
                                   { cache: 'no-store' });
      const payload = await response.json();
      if (state.activeRun !== runId) return null;
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const run = payload.run || {};
      syncFreeMappingRun(run);
      if (state === fixedState) syncRunStop(el.fixedTaskStop, run);
      if (state === freeState) syncRunStop(el.freeStop, run);
      if (ui.state) {
        ui.state.textContent = runStatusLabel(run);
      }
      if (ui.runMeta) {
        ui.runMeta.textContent = 'run=' + (run.run_id || '—') +
          (run.task_id ? ' ｜ task=' + run.task_id : (run.task ? ' ｜ task=' + run.task : '')) +
          (run.workspace ? ' ｜ ws=' + run.workspace : '') +
          ' ｜ rc=' + (run.returncode == null ? '…' : run.returncode) +
          (run.visualize ? ' ｜ 可视化=on' : '') +
          (run.error ? ' ｜ error=' + run.error : '');
      }
      if (ui.log) {
        ui.log.textContent = '[' + (run.run_id || '') + '] ' +
          (run.task_id || run.task || run.scenario || '') + ' ' + runStatusLabel(run) +
          (run.returncode == null ? '' : ' rc=' + run.returncode) +
          (run.workspace ? ' ws=' + run.workspace : '') +
          (run.error ? ' error=' + run.error : '') + '\n' + (payload.log || '');
      }
      const active = run.status === 'starting' || run.status === 'running';
      if (state === freeState) {
        if (!patrolRun || patrolRun.run_id !== runId) patrolReceipts = null;
        patrolRun = run.patrol ? run : null;
        el.freeDispatch.disabled = active;
        renderPatrolProgress();
      }
      if (active && run.bt_tree && btView.run !== runId) {
        btView.run = runId;
        btView.replies = '';
        clearBtSample(run.visualize ? '等待本次任务的 BT 状态' : '本次任务未启用可视化');
      }
      if (active && run.visualize) startLivePolling(runId, state);
      if (run.status === 'done' || run.status === 'failed' || run.status === 'cancelled') {
        stopTaskTimers(state);
        if (run.task_kind === 'free_mapping') { refreshPcdList(); refreshPcdCatalog(); }
        if (btView.run === runId) {
          btView.run = null;
          if (run.observed) reloadRecordings();
          clearBtSample(run.status === 'failed' ? '任务失败' :
                        run.status === 'cancelled' ? '任务已停止' : '任务已结束');
        }
        if (!btView.run && payload.live) applyLiveTelemetry(payload.live, runId);
      }
      return run;
    } catch (error) {
      if (ui.log) ui.log.textContent = '任务状态读取失败：' + error.message;
      return null;
    }
  }
  async function startTaskPolling(runId, state, ui) {
    stopTaskTimers(state);
    if (btView.run && btView.run === state.activeRun && btView.run !== runId) {
      btView.run = null;
      btView.replies = '';
      clearBtSample('等待新任务状态');
    }
    state.activeRun = runId;
    const run = await refreshTaskRun(runId, state, ui);
    if (run && state.activeRun === runId && (run.status === 'starting' || run.status === 'running')) {
      let pending = false;
      state.timer = setInterval(async () => {
        if (pending) return;
        pending = true;
        try { await refreshTaskRun(runId, state, ui); }
        finally { pending = false; }
      }, 1000);
    }
  }
  async function refreshTaskLatest(state, ui, matcher) {
    try {
      const response = await fetch(agentBase() + '/api/tasks/runs', { cache: 'no-store' });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      listRecordings(payload.runs || []);
      const run = (payload.runs || []).find(matcher);
      if (!run) {
        if (ui.state) ui.state.textContent = '未运行';
        if (ui.runMeta) ui.runMeta.textContent = '暂无任务记录';
        if (state === fixedState) syncRunStop(el.fixedTaskStop, null);
        if (state === freeState) syncRunStop(el.freeStop, null);
        if (state === freeMappingState) {
          freeMappingState.manualActive = false;
          if (el.freeMappingStop) el.freeMappingStop.disabled = true;
          if (el.freeMappingDispatch) el.freeMappingDispatch.disabled = false;
          if (el.freeMappingRefresh) el.freeMappingRefresh.disabled = false;
          applyFreeMappingControls();
          resetTeleopForInactiveRun();
        }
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
    const nav = free && free.navigation;
    const scene = currentFreeScene();
    if (!nav || !scene) return;
    const pool = kind === 'initial'
      ? (scene.initial_points || nav.initial_points || [])
      : (scene.goal_points || nav.goal_points || []);
    if (!pool.length) return;
    const value = pool[Math.floor(Math.random() * pool.length)];
    if (kind === 'initial' && el.freeInitialPose) el.freeInitialPose.value = value.join(',');
    if (kind === 'goal' && el.freeGoalPose) el.freeGoalPose.value = value.join(',');
    renderFreeMeta();
  }
  function freeGoalYaw() {
    const parts = String(el.freeGoalPose ? el.freeGoalPose.value : '').split(',');
    const yaw = parts.length === 4 ? Number(parts[3].trim()) : 0;
    return Number.isFinite(yaw) ? yaw : 0;
  }
  function fillFreeGoalFromMap(event) {
    if (!el.freeGoalPose) return;
    const free = freeState.catalog;
    const scene = currentFreeScene();
    if (!free || !scene) {
      log('自由导航测试目录尚未加载，无法从地图回填目标点', 'err');
      return;
    }
    if (!current || !mapImage || !view) {
      log('地图尚未加载完成，无法从地图回填目标点', 'err');
      return;
    }
    const point = canvasPoint(event);
    if (!point) {
      log('点击位置在地图范围外，未回填目标点', 'err');
      return;
    }
    const picker = window.MapPick;
    if (!picker || typeof picker.pickGoal !== 'function') {
      log('地图选点模块未加载，无法回填目标点', 'err');
      return;
    }
    const result = picker.pickGoal(current, point, scene, freeGoalYaw());
    if (!result || !result.ok) {
      const reason = result && result.reason;
      const messages = {
        reference: '当前预览是参考预览（非规划底图），未回填目标点；请选择匹配的支撑图',
        scene_mismatch: '当前预览地图 ' + (current.id || '—') + ' 与自由场景 ' +
          (scene.label || scene.id) + ' 不匹配（需要支撑图 ' +
          ((result && result.expected) || scene.map_id || '—') + '），未回填目标点',
        outside_map: '点击位置在地图范围外，未回填目标点',
        no_support_surface: '点击处不属于已声明支撑面，未回填目标点',
        obstacle: '点击处落入障碍物包络（' + ((result && result.obstacle) || 'obstacle') +
          '），未回填目标点；请避开障碍物',
        clearance: '点击处与上方支撑面净空不足，未回填目标点',
        bad_map: '地图缺少支撑面或坐标元数据，无法回填目标点',
      };
      const message = messages[reason] || '无法从地图回填目标点';
      if (patrolEditor.enabled()) $('patrol-error').textContent = message;
      log(message, 'err');
      return;
    }
    if (patrolEditor.enabled()) {
      patrolEditor.pick(result.values);
      return;
    }
    el.freeGoalPose.value = result.values.join(',');
    renderFreeMeta();
    log('已从地图回填自由导航目标点（' + (result.surface.id || 'surface') +
        ' z=' + result.values[2] + '）：' + el.freeGoalPose.value, 'ok');
  }
  async function copyText(text) {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch (error) { /* fall through to textarea fallback */ }
    try {
      const input = document.createElement('textarea');
      input.value = text;
      input.style.position = 'fixed';
      input.style.opacity = '0';
      document.body.appendChild(input);
      input.select();
      const ok = document.execCommand('copy');
      input.remove();
      return ok;
    } catch (error) {
      return false;
    }
  }
  function renderPcdCatalog(worlds) {
    if (!el.freePcdCatalog) return;
    if (!Array.isArray(worlds) || !worlds.length) {
      el.freePcdCatalog.textContent = '未发现 PCD 地图（data/gazebo/collections/<世界>/mapYYYYMMDDNN/）';
      return;
    }
    el.freePcdCatalog.innerHTML = worlds.map((group) => {
      const pcds = group.pcds || [];
      const directory = group.directory || (pcds[0] && pcds[0].directory) || '';
      const rows = pcds.map((item) => (
        '<div class="pcd-catalog-row"><span class="pill">' +
        escapeHtml(item.map_name || item.role || 'map') +
        '</span><code class="pcd-catalog-path">' + escapeHtml(item.path) + '</code>' +
        '<button type="button" data-copy-path="' + escapeHtml(item.path) + '">复制 PCD 路径</button>' +
        '<button type="button" data-copy-path="' + escapeHtml(item.directory || '') + '">复制目录</button>' +
        (item.points ? ' <span class="hint">' + escapeHtml(item.points) + ' 点</span>' : '') +
        '</div>')).join('');
      return '<div class="pcd-catalog-group"><div class="map-meta"><b>' +
        escapeHtml(group.world) + '</b> · ' + escapeHtml(group.label || '') +
        ' <span class="hint">目录：' + escapeHtml(directory) + '</span></div>' + rows + '</div>';
    }).join('');
  }
  async function refreshPcdCatalog() {
    if (!el.freePcdCatalog) return;
    if (el.freePcdCatalogState) el.freePcdCatalogState.textContent = '加载中';
    try {
      const response = await fetch(agentBase() + '/api/maps/pcd-catalog', { cache: 'no-store' });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      renderPcdCatalog(payload.worlds || []);
      if (el.freePcdCatalogState) {
        el.freePcdCatalogState.textContent = (payload.worlds || []).length + ' 组地图';
      }
    } catch (error) {
      if (el.freePcdCatalog) el.freePcdCatalog.textContent = '读取 PCD 目录失败：' + error.message;
      if (el.freePcdCatalogState) el.freePcdCatalogState.textContent = '加载失败';
    }
  }
  async function refreshPcdList() {
    if (!el.freeMapPcd) return;
    try {
      const response = await fetch(agentBase() + '/api/maps/pcds', { cache: 'no-store' });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const items = payload.pcds || [];
      const previous = el.freeMapPcd.value;
      el.freeMapPcd.innerHTML = items.map((item) =>
        '<option value="' + escapeHtml(item.id || item.name) + '">' +
        escapeHtml((item.id || item.name) + (item.points ? ' · ' + item.points + ' 点' : '')) +
        '</option>').join('');
      if (previous && items.some((item) => (item.id || item.name) === previous)) {
        el.freeMapPcd.value = previous;
      }
      if (el.freeMapConvertMeta) {
        el.freeMapConvertMeta.textContent = items.length
          ? 'PCD 地图 ' + items.length + ' 个（data/gazebo/collections/<世界>/<mapYYYYMMDDNN>）；' +
            '转换使用 PCD 的 info.json 仿真世界信息并登记为自建地图'
          : '暂无 PCD 地图：先在自由建图测试运行 super_lio，自动保存到 ' +
            'data/gazebo/collections/<世界>/mapYYYYMMDDNN/';
      }
    } catch (error) {
      if (el.freeMapConvertMeta) el.freeMapConvertMeta.textContent = '读取 PCD 地图失败：' + error.message;
    }
  }
  async function convertPcdToMap() {
    const pcd = el.freeMapPcd ? el.freeMapPcd.value : '';
    if (!pcd) { log('没有可转换的 PCD 地图', 'err'); return; }
    if (el.freeMapConvertState) el.freeMapConvertState.textContent = '转换中';
    if (el.freeMapConvertMeta) el.freeMapConvertMeta.textContent = '转换中…… ' + pcd;
    try {
      const response = await fetch(agentBase() + '/api/maps/convert', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pcd: pcd }),
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      if (el.freeMapConvertState) el.freeMapConvertState.textContent = '已登记';
      if (el.freeMapConvertMeta) {
        el.freeMapConvertMeta.textContent = '自建地图 ' + payload.map_id + ' v' + payload.version +
          '：' + payload.surfaces + ' 面 / ' + payload.obstacles + ' 障碍；已登记，可在自由导航场景选择';
      }
      log('已转换为自建地图 ' + payload.map_id + '（' + payload.surfaces + ' 面）', 'ok');
      await refreshMaps();
      await refreshTaskCatalog();
      if (el.freeScene) {
        const sceneId = payload.map_id + '_v' + payload.version;
        if (Array.from(el.freeScene.options).some((opt) => opt.value === sceneId)) {
          el.freeScene.value = sceneId;
          applyFreeSceneDefaults(true);
        }
      }
    } catch (error) {
      if (el.freeMapConvertState) el.freeMapConvertState.textContent = '转换失败';
      if (el.freeMapConvertMeta) el.freeMapConvertMeta.textContent = '转换失败：' + error.message;
      log('PCD 转换失败：' + error.message, 'err');
    }
  }
  async function dispatchFreeScenario() {
    const body = {
      flow: 'free', test_type: 'navigation', idempotency_key: taskKey(),
      scene: el.freeScene ? el.freeScene.value : '',
      initial_pose: el.freeInitialPose ? el.freeInitialPose.value.trim() : '',
      goal_pose: el.freeGoalPose ? el.freeGoalPose.value.trim() : '',
      algorithms: {
        global: el.freeAlgGlobal ? el.freeAlgGlobal.value : '',
        local: el.freeAlgLocal ? el.freeAlgLocal.value : '',
      },
      bt_tree: el.freeBtTree ? el.freeBtTree.value : '',
      visualize: el.freeVisualize ? !!el.freeVisualize.checked : false,
    };
    try {
      const route = patrolEditor.request();
      if (route) {
        delete body.goal_pose;
        body.patrol = route;
      }
    } catch (error) {
      $('patrol-error').textContent = error.message;
      return;
    }
    el.freeDispatch.disabled = true;
    if (el.freeState) el.freeState.textContent = '下发中';
    if (el.freeLog) el.freeLog.textContent = '下发中… 自由导航测试：' + body.scene;
    try {
      const response = await fetch(agentBase() + '/api/tasks/dispatch', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const run = payload.run || {};
      const ui = taskUi('free');
      await startTaskPolling(run.run_id, freeState, ui);
      if (!freeState.timer) el.freeDispatch.disabled = false;
      log('自由导航测试已下发 ' + run.run_id, 'ok');
    } catch (error) {
      if (el.freeLog) el.freeLog.textContent = '下发失败：' + error.message;
      if (body.patrol) $('patrol-error').textContent = error.message;
      el.freeDispatch.disabled = false;
      if (el.freeState) el.freeState.textContent = '失败';
    }
  }
  function stopFixedTask() {
    return stopTaskRun(fixedState.activeRun, taskUi('fixed'), el.fixedTaskStop, '固定任务');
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
    if (el.fixedTaskStop) el.fixedTaskStop.addEventListener('click', stopFixedTask);
    refreshTaskCatalog();
    refreshTaskLatest(fixedState, taskUi('fixed'),
                      (run) => run.task_kind === 'fixed' || run.task === 'gate' || run.task === 'matrix');
  }
  function stopFreeScenario() {
    return stopTaskRun(freeState.activeRun, taskUi('free'), el.freeStop, '自由导航测试');
  }
  function bindFreeScenario() {
    if (!el.freeDispatch) return;
    patrolEditor = window.Patrol.create({ draw, matchMap(id) {
      if ((!current || current.id !== id) && maps.some(item => item.id === id)) {
        el.mapSelect.value = id;
        selectMap(id);
      }
    }});
    if (el.freeScene) el.freeScene.addEventListener('change', () => applyFreeSceneDefaults(true));
    [el.freeBtTree, el.freeAlgGlobal, el.freeAlgLocal]
      .forEach((node) => { if (node) node.addEventListener('change', renderFreeMeta); });
    if (el.freeRandomInitial) el.freeRandomInitial.addEventListener('click', () => setFreePose('initial'));
    if (el.freeRandomGoal) el.freeRandomGoal.addEventListener('click', () => setFreePose('goal'));
    if (el.freeRefresh) el.freeRefresh.addEventListener('click', () => {
      refreshTaskLatest(freeState, taskUi('free'),
                        (run) => run.task_kind === 'free_nav');
    });
    el.freeDispatch.addEventListener('click', dispatchFreeScenario);
    if (el.freeStop) el.freeStop.addEventListener('click', stopFreeScenario);
    refreshTaskLatest(freeState, taskUi('free'),
                      (run) => run.task_kind === 'free_nav');
  }
  async function dispatchFreeMapping() {
    const tool = currentFreeMappingTool();
    if (!tool) { if (el.freeMappingLog) el.freeMappingLog.textContent = '建图配置未加载'; return; }
    const body = {
      flow: 'free', test_type: 'mapping', idempotency_key: taskKey(),
      tool: tool.id,
      world: el.freeMappingWorld ? el.freeMappingWorld.value : '',
      record_bag: el.freeMappingBag ? !!el.freeMappingBag.checked : false,
    };
    if (el.freeMappingState) el.freeMappingState.textContent = '下发中';
    if (el.freeMappingLog) el.freeMappingLog.textContent = '下发中… 自由建图测试（手动遥控）：' + tool.label;
    try {
      const response = await fetch(agentBase() + '/api/tasks/dispatch', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      const run = payload.run || {};
      await startTaskPolling(run.run_id, freeMappingState, taskUi('freeMapping'));
      log('自由建图测试（手动遥控）已下发 ' + run.run_id + '（' + tool.id + '）', 'ok');
    } catch (error) {
      if (el.freeMappingLog) el.freeMappingLog.textContent = '下发失败：' + error.message;
      if (el.freeMappingState) el.freeMappingState.textContent = '失败';
    }
  }
  async function stopFreeMapping() {
    const runId = freeMappingState.activeRun;
    if (!runId) {
      if (el.freeMappingLog) el.freeMappingLog.textContent = '没有正在运行的手动建图任务';
      return;
    }
    stopTeleop(true);
    if (el.freeMappingState) el.freeMappingState.textContent = '停止中';
    try {
      const response = await fetch(agentBase() + '/api/tasks/runs/' + encodeURIComponent(runId) + '/stop', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}',
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || ('HTTP ' + response.status));
      freeMappingState.manualActive = false;
      if (el.freeMappingStop) el.freeMappingStop.disabled = true;
      resetTeleopForInactiveRun();
      log('已请求结束建图并保存：' + runId, 'ok');
      if (el.freeMappingLog) {
        el.freeMappingLog.textContent = '[' + runId + '] 已请求结束建图，正在停止场景并保存 PCD…';
      }
    } catch (error) {
      if (el.freeMappingState) el.freeMappingState.textContent = '运行中';
      if (el.freeMappingLog) el.freeMappingLog.textContent = '结束建图失败：' + error.message;
    }
  }
  function bindFreeMapping() {
    if (!el.freeMappingDispatch) return;
    if (el.freeMappingType) el.freeMappingType.addEventListener('change', applyFreeMappingControls);
    if (el.freeMappingWorld) el.freeMappingWorld.addEventListener('change', applyFreeMappingControls);
    if (el.freeMappingStop) el.freeMappingStop.addEventListener('click', stopFreeMapping);
    if (el.freeMappingRefresh) el.freeMappingRefresh.addEventListener('click', () => {
      refreshTaskLatest(freeMappingState, taskUi('freeMapping'),
                        (run) => run.task_kind === 'free_mapping' && run.scenario === 'sim_tool');
    });
    el.freeMappingDispatch.addEventListener('click', dispatchFreeMapping);
    if (el.freeMapPcdRefresh) el.freeMapPcdRefresh.addEventListener('click', () => {
      refreshPcdList();
      refreshPcdCatalog();
    });
    if (el.freeMapConvert) el.freeMapConvert.addEventListener('click', convertPcdToMap);
    if (el.freePcdCatalogRefresh) el.freePcdCatalogRefresh.addEventListener('click', refreshPcdCatalog);
    if (el.freePcdCatalog) el.freePcdCatalog.addEventListener('click', async (event) => {
      const button = event.target.closest('[data-copy-path]');
      if (!button) return;
      const path = button.getAttribute('data-copy-path') || '';
      if (!path) return;
      const ok = await copyText(path);
      if (el.freePcdCatalogState) el.freePcdCatalogState.textContent = ok ? '已复制路径' : '复制失败';
    });
    refreshTaskLatest(freeMappingState, taskUi('freeMapping'),
                      (run) => run.task_kind === 'free_mapping' && run.scenario === 'sim_tool');
    refreshPcdList();
    refreshPcdCatalog();
  }

  // ---------------------------------------------------------------- BT tree / capability / route
  const BT_NODE_LABELS = {
    mission: '执行巡航', cancel: '处理取消',
    wait_goal: '等目标', check_localization: '检查定位', request_path: '请求全局规划',
    wait_path: '等待全局路径', send_goal: '发导航目标', dispatch_navigation: '派发导航',
    follow_path: '下发路径', wait_arrival: '局部跟踪 / 到点确认', wait_result: '等结果',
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

  function clearBtSample(message) {
    btView.parsed = btView.local = btView.projection = null;
    btView.replies = '';
    btView.globalExpires = 0;
    btView.message = message;
    renderBtTreeStatus();
  }
  function showBtSample(parsed, ttl, local, localTtl) {
    const now = performance.now();
    btView.parsed = parsed;
    btView.expires = now + ttl;
    btView.local = localTtl ? local : null;
    btView.localExpires = now + (localTtl || 0);
    renderBtTreeStatus();
  }
  function expireBtSample() {
    const now = performance.now();
    if (btView.parsed && now >= btView.expires) clearBtSample('BT 状态已过期');
    else if (btView.local && now >= btView.localExpires) {
      btView.local = null;
      renderBtTreeStatus();
    } else if (btView.globalExpires && now >= btView.globalExpires) {
      btView.globalExpires = 0;
      renderBtTreeStatus();
    }
  }
  function btStatusOverlay() {
    const parsed = btView.parsed;
    const tree = btTree.loaded;
    const result = new Map();
    if (!Array.isArray(parsed?.nodes)) return result;
    if (btView.projection && btView.projection.tree_sha256 !== tree.sha256) return result;
    if (parsed.tree && parsed.tree !== tree.main_tree_to_execute) return result;
    // The XML BehaviorTree wrapper has no runtime ID. Match each real
    // child by its parent's instance ID and ordinal, even for repeated names.
    const rows = parsed.nodes;
    if (!btView.projection && rows.every(row => row && row.id == null)) {
      // Old status-only publishers have no topology. Only unambiguous
      // names can be overlaid for these recordings.
      const xml = [];
      function collect(node) { xml.push(node); node.children.forEach(collect); }
      tree.root.children.forEach(collect);
      for (const node of xml) {
        if (!node.name || xml.filter(n => n.name === node.name).length !== 1) continue;
        const matches = rows.filter(n => n.name === node.name);
        if (matches.length === 1) result.set(node, matches[0]);
      }
      return result;
    }
    const positions = new Map();
    const ids = new Set();
    for (const row of rows) {
      if (!row || !Number.isInteger(row.id) || row.id < 1 || ids.has(row.id)
          || !Number.isInteger(row.parent) || !Number.isInteger(row.order)) return new Map();
      ids.add(row.id);
      const position = row.parent + '/' + row.order;
      if (positions.has(position)) return new Map();
      positions.set(position, row);
    }
    function bind(parent, xml) {
      return xml.children.every((node, index) => {
        const row = positions.get(parent + '/' + index);
        if (!row || row.type !== node.tag || (node.name && row.name !== node.name)) return false;
        result.set(node, row);
        return bind(row.id, node);
      });
    }
    return bind(-1, tree.root) && result.size === rows.length ? result : new Map();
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
      const instance = statuses.get(node);
      const state = instance?.status;
      const cls = state ? ' bt-' + String(state).toLowerCase().replace(/[^a-z0-9_-]/g, '') : '';
      const attrs = Object.keys(node.attrs || {}).map((key) =>
        escapeHtml(key) + '="' + escapeHtml(node.attrs[key]) + '"').join(' ');
      let html = '<div class="bt-tree-row' + cls + '"' +
        (instance?.id ? ' data-bt-id="' + instance.id + '"' : '') +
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
    const parsed = btView.parsed;
    if (parsed) {
      if (btView.projection && btView.projection.tree_sha256 !== btTree.loaded.sha256)
        parts.push('运行树文件不同，暂停叠加');
      if (parsed.tree && parsed.tree !== btTree.loaded.main_tree_to_execute)
        parts.push('运行树不同，暂停叠加 · ' + escapeHtml(parsed.tree));
      if (parsed.root) parts.push('root=' + escapeHtml(parsed.root));
      if (parsed.event) parts.push('event=' + escapeHtml(parsed.event));
      parts.push('current_seq=' + parsed.current_seq, 'goal_seq=' + parsed.goal_seq);
    } else {
      parts.push('等待 /nav/bt/status');
    }
    meta.innerHTML = parts.join(' · ');
  }
  const recordings = $('bt-recordings');
  function selectRecording() {
    const link = $('bt-replay');
    link.hidden = !recordings.value;
    if (recordings.value) link.href = agentBase() + '/api/tasks/runs/' +
      encodeURIComponent(recordings.value) + '/replay';
    else link.removeAttribute('href');
  }
  function listRecordings(runs) {
    const selected = recordings.value;
    const rows = runs.filter(r => r.observed && r.stop_reason && !['starting','running'].includes(r.status));
    recordings.replaceChildren(...rows.map(r => new Option(
      (r.updated_at || '').replace('T',' ') + ' · ' + (r.task_label || r.case || r.run_id) +
      ' · ' + runStatusLabel(r), r.run_id)));
    if (!rows.length) recordings.add(new Option('暂无已结束的巡航', ''));
    if (rows.some(r => r.run_id === selected)) recordings.value = selected;
    selectRecording();
  }
  async function reloadRecordings() {
    try {
      const payload = await fetchJson(agentBase() + '/api/tasks/runs', {cache:'no-store'});
      listRecordings(payload.runs || []);
    } catch (error) { listRecordings([]); }
  }
  recordings.addEventListener('change', selectRecording);
  $('bt-reload').addEventListener('click', reloadRecordings);
  function renderObservation(f) {
    const names = { standby:'等待目标', planning:'全局规划中', replanning:'全局重规划中',
      following:'局部跟踪中', waiting_local:'等待局部跟踪', waiting_target_time:'局部轨迹等待通行', dwell:'到点停留', reached:'已到点',
      ready:'已生成路径', failed:'失败', idle:'待命', running:'规划中', unknown:'未知',
      E_LOCAL_NO_TRAJECTORY:'等待局部轨迹', E_LOCAL_CANCELLED:'局部已取消', E_CMD3D_STALE:'速度指令过期',
      track:'跟踪', E_LOCAL_ROUTE_COMPLETE:'本段完成', E_LOCAL_COLLISION:'碰撞风险，已锁停', hold:'保持停车', arrived:'已到达', cancelled:'已取消', blocked:'局部路径受阻',
      stop_pending:'等待停车回执', localization_lost:'定位丢失', segment_complete:'分段完成',
      truth:'Gazebo 真值', lost:'已失锁', stopped:'已确认停车', stop_unconfirmed:'未确认停车' };
    const label = v => names[v] || v || '—';
    $('bt-progress').dataset.phase = ({ planning:'global', replanning:'global', following:'local',
      waiting_local:'hold', waiting_target_time:'hold', dwell:'hold', blocked:'error', failed:'error',
      localization_lost:'error', stop_pending:'hold', reached:'done' })[f.stage] || 'idle';
    $('bt-phase').textContent = label(f.stage);
    $('bt-global').textContent = label(f.global) + (f.global === 'ready' ? ' · ' + f.path_points + ' 点' : '');
    $('bt-local').textContent = label(f.local) + (f.path_version ? ' · 路径 v' + f.path_version : '');
    $('bt-progress-goal').textContent = f.goal_index
      ? '第 ' + f.lap + ' 圈 · 第 ' + f.point + ' 点 · 目标 ' + f.goal_index + ' / ' + f.goals_total
      : '等待任务';
    $('bt-location').textContent = label(f.localization);
    const moving = f.velocity && f.velocity.some(v => Math.abs(v) > .05);
    $('bt-safety').textContent = (f.safety === 'track' ? '指令通过' : label(f.safety))
      + (f.velocity ? (moving ? ' · 运动中' : ' · 低速或静止') : '');
    const active = f.nodes.filter(n => n.status === 'RUNNING');
    $('bt-branch').hidden = false;
    $('bt-branch').textContent = active.map(n => BT_NODE_LABELS[n.name] || n.name).join(' › ')
      || '本次更新没有运行中的节点';
  }
  function renderBtTreeStatus() {
    renderPatrolProgress();
    const bt = btView.parsed;
    const phase = bt ? window.MissionEvents.planningStage(bt, btView.local)
                     : { kind: 'idle', label: btView.message, global: '—', local: '—' };
    if (bt && btView.globalExpires > performance.now()) {
      phase.global = '规划中';
      if (phase.kind === 'local') phase.label += ' · 全局规划中';
    }
    $('bt-replies').hidden = !btView.replies;
    $('bt-replies').textContent = '最近全局回执　' + btView.replies;
    $('bt-progress').dataset.phase = phase.kind;
    $('bt-phase').textContent = phase.label;
    $('bt-global').textContent = phase.global;
    $('bt-local').textContent = phase.local;
    $('bt-progress-goal').textContent = bt && bt.goal_index && bt.goals_total
      ? '目标 ' + bt.goal_index + ' / ' + bt.goals_total
      : bt && bt.current_seq ? '目标序号 ' + bt.current_seq : '目标 —';
    const leaf = bt && bt.nodes.slice().reverse().find(node => node.status === 'RUNNING' &&
      BT_NODE_LABELS[node.name] && node.name !== 'mission_or_cancel_or_recovery' &&
      node.name !== 'navigate_or_cancel_or_stop');
    $('bt-leaf').textContent = leaf ? BT_NODE_LABELS[leaf.name] : '';
    $('bt-source').textContent = btView.run ? '当前任务 · ' + btView.run : bt ? 'rosbridge' : '';
    setPill('bt-tree-state', bt ? '状态在线' : '无实时状态', bt ? 'on' : '');
    if (btView.projection) renderObservation(btView.projection);
    else {
      $('bt-branch').hidden = true;
      $('bt-location').textContent = $('bt-safety').textContent = '—';
    }
    renderBtStage(bt, $('bt-phase').textContent);
    if (!btTree.loaded) return;
    renderBtTree();
    updateBtTreeMeta();
  }
  async function loadBtTree(name) {
    if (!name) return;
    $('bt-tree-meta').textContent = '读取中…';
    try {
      const payload = await fetchJson(agentBase() + '/api/bt/tree?name=' + encodeURIComponent(name));
      if (!payload || !payload.ok) throw new Error((payload && payload.error) || 'bad tree');
      btTree.loaded = payload;
      renderBtTreeStatus();
    } catch (error) {
      btTree.loaded = null;
      $('bt-tree-meta').textContent = '加载失败';
      const box = $('bt-tree-view');
      if (box) box.textContent = 'BT 树加载失败：' + error.message;
    }
  }
  async function refreshBtTreeList() {
    $('bt-tree-meta').textContent = '读取中…';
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
        btTree.loaded = null;
        $('bt-tree-meta').textContent = '无可用树';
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
      btTree.loaded = null;
      $('bt-tree-meta').textContent = 'agent 未连接';
      const box = $('bt-tree-view');
      if (box) box.textContent = 'BT 树读取失败：' + error.message;
    }
  }
  function bindBtTree() {
    const select = $('bt-tree-select');
    if (!select) return;
    select.addEventListener('change', () => loadBtTree(select.value));
    $('bt-tree-refresh').addEventListener('click', refreshBtTreeList);
    setInterval(expireBtSample, 250);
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
  const TAB_NAMES = ['task', 'free', 'gazebo', 'mujoco', 'monitor', 'route'];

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
    if (name === 'gazebo' && el.cloudWrap && el.cloudWrap.open && typeof drawScene3d === 'function') {
      drawScene3d();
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
      fillFreeGoalFromMap(event);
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
    bindScene3d();
    bindFixedTask();
    bindFreeScenario();
    bindFreeMapping();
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
      if (config.agent) configuredAgent = config.agent;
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
