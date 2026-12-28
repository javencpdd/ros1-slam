/* Drafts never publish ROS goals. Only /api/tasks/dispatch can start a patrol. */
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const MAX = 16;
  function pose(text) {
    const parts = text.split(',').map(p => p.trim());
    return parts.length === 4 && parts.every(p => p && Number.isFinite(Number(p)))
      ? parts.map(Number) : null;
  }
  function create(options) {
    const mode = $('free-nav-mode'), laps = $('patrol-laps'), dwell = $('patrol-dwell');
    const error = $('patrol-error'), guide = $('patrol-guide'), list = $('patrol-points');
    const visual = $('free-visualize'), start = $('free-initial-pose');
    const waypoints = [];
    let scene, savedVisual, pickingStart = false;
    const enabled = () => mode.value === 'patrol';
    function validDwell(s) {
      return s >= 1 && s <= 30 && Math.round(s * 1000) / 1000 === s;
    }
    function update() {
      const total = waypoints.length * laps.valueAsNumber;
      $('patrol-count').textContent = waypoints.length + ' 点 × ' + (laps.value || '—') +
        ' 轮 · 共 ' + (Number.isInteger(total) ? total : '—') + ' / 16 个目标';
      $('patrol-clear').disabled = !waypoints.length;
      $('patrol-example').hidden = !scene || scene.id !== 'two_floor_open';
      $('patrol-pick-start').textContent = pickingStart ? '取消选起点' : '地图选起点';
      guide.textContent = pickingStart ? '请点击起点，随后自动切回添加航点' :
        (total >= MAX ? '已达队列上限' : '点击添加第 ' + (waypoints.length + 1) + ' 点') +
        ' · S 为起点 · 虚线仅表示巡航顺序';
      error.textContent = !laps.validity.valid || !laps.value || total > MAX
        ? '请调整轮数，展开后最多 16 个目标。' : '';
      options.draw();
    }
    function render() {
      // Row markup contains only generated indices. User coordinates go through .value.
      list.innerHTML = waypoints.length ? '' :
        '<div class="patrol-empty">在地图上选至少 2 个点，或输入目标坐标后点「添加此点」</div>';
      waypoints.forEach((point, i) => {
        const n = i + 1;
        const row = document.createElement('div');
        row.className = 'patrol-row';
        row.innerHTML = '<span class="number">' + n + '</span>' +
          '<input class="coords" aria-label="航点 ' + n + ' 坐标" title="x,y,z,yaw">' +
          '<label>停留 <input type="number" min="1" max="30" step="0.001" aria-label="航点 ' + n + ' 停留秒数"> 秒</label>' +
          '<div class="patrol-actions"></div>';
        const coords = row.querySelector('.coords'), seconds = row.querySelector('input[type=number]');
        coords.value = point.text;
        seconds.value = point.seconds;
        coords.oninput = () => { point.text = coords.value; update(); };
        seconds.oninput = () => { point.seconds = seconds.value; update(); };
        for (const [label, action, delta] of [['↑', '上移', -1], ['↓', '下移', 1], ['删除', '删除', 0]]) {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.textContent = label;
          btn.title = action + '航点 ' + n;
          btn.setAttribute('aria-label', btn.title);
          btn.disabled = i + delta < 0 || i + delta >= waypoints.length;
          btn.onclick = () => {
            waypoints.splice(i, 1);
            if (delta) waypoints.splice(i + delta, 0, point);
            render();
          };
          row.querySelector('.patrol-actions').appendChild(btn);
        }
        list.appendChild(row);
      });
      update();
    }
    function add(values) {
      if (!values) error.textContent = '请填写目标点的 x,y,z,yaw。';
      else if (!validDwell(dwell.valueAsNumber)) error.textContent = '停留时间须为 1～30 秒。';
      else if (!laps.value || !laps.validity.valid || (waypoints.length + 1) * laps.valueAsNumber > MAX)
        error.textContent = '加入此点将超过队列容量，请先调整轮数或删除航点。';
      else {
        waypoints.push({ text: values.join(','), seconds: dwell.value });
        render();
        return true;
      }
      return false;
    }
    function pick(values) {
      if (!pickingStart) return add(values);
      start.value = values.join(',');
      pickingStart = false;
      update();
      return true;
    }
    function changeScene(next) {
      if (scene && scene.id !== next.id) {
        waypoints.length = 0;
        laps.value = 1;
        pickingStart = false;
      }
      scene = next;
      if (enabled()) options.matchMap(scene.map_id);
      render();
    }
    mode.onchange = () => {
      const on = enabled();
      if (on) { savedVisual = visual.checked; visual.checked = true; }
      else visual.checked = savedVisual;
      visual.disabled = on;
      for (const id of ['patrol-editor', 'patrol-add', 'patrol-guide', 'patrol-tip', 'patrol-pick-start'])
        $(id).hidden = !on;
      $('free-dispatch').textContent = on ? '下发多点巡航' : '下发导航测试';
      pickingStart = false;
      if (scene && on) options.matchMap(scene.map_id);
      render();
    };
    start.addEventListener('input', options.draw);
    laps.oninput = update;
    $('patrol-pick-start').onclick = () => { pickingStart = !pickingStart; update(); };
    $('patrol-clear').onclick = () => { waypoints.length = 0; render(); };
    $('patrol-add').onclick = () => add(pose($('free-goal-pose').value));
    $('patrol-example').onclick = () => {
      if (!scene || scene.id !== 'two_floor_open') return;
      start.value = '-5.1,1.1,1.1,0';
      waypoints.splice(0, waypoints.length, {text: '-7.1,1.1,1.1,0', seconds: '1'},
                      {text: '-5.1,1.1,1.1,0', seconds: '2'});
      laps.value = 2;
      pickingStart = false;
      render();
    };
    function request() {
      if (!enabled()) return null;
      const count = laps.valueAsNumber;
      if (!pose(start.value)) throw new Error('请先设置有效的初始点。');
      if (waypoints.length < 2 || !Number.isInteger(count) || count < 1 || count * waypoints.length > MAX)
        throw new Error('每轮至少 2 个点，轮数为正整数，合计最多 16 个目标。');
      const points = waypoints.map((p, i) => {
        const values = pose(p.text), seconds = Number(p.seconds);
        if (!values || !validDwell(seconds))
          throw new Error('请检查航点 ' + (i + 1) + ' 的坐标和停留秒数。');
        return {pose: values, dwell_s: seconds};
      });
      error.textContent = '';
      return {waypoints: points, laps: count};
    }
    function paint(ctx, map, project) {
      if (!enabled() || !scene || !map || map.id !== scene.map_id) return;
      const coords = [pose(start.value), ...waypoints.map(p => pose(p.text))]
        .map(p => p && project(p[0], p[1]));
      ctx.save();
      ctx.beginPath();
      coords.forEach((p, i) => {
        if (!p) return;
        if (i && coords[i - 1]) ctx.lineTo(p.x, p.y);
        else ctx.moveTo(p.x, p.y);
      });
      if (laps.valueAsNumber > 1 && coords.length > 2 && coords[1])
        ctx.lineTo(coords[1].x, coords[1].y);
      ctx.setLineDash([6, 5]); ctx.strokeStyle = '#34cfff'; ctx.lineWidth = 2.5;
      ctx.stroke(); ctx.setLineDash([]);
      coords.forEach((p, i) => {
        if (!p) return;
        const overlap = coords.slice(0, i).filter(q => q && Math.hypot(q.x-p.x, q.y-p.y) < 18).length;
        const y = p.y + overlap * 22;
        ctx.beginPath(); ctx.arc(p.x, y, 11, 0, Math.PI * 2);
        ctx.fillStyle = i ? '#4cc9f0' : '#7bf1a8'; ctx.fill();
        ctx.strokeStyle = '#04121c'; ctx.lineWidth = 2; ctx.stroke();
        ctx.fillStyle = '#04121c'; ctx.font = 'bold 13px monospace';
        ctx.textBaseline = 'middle'; ctx.textAlign = 'center';
        ctx.fillText(i || 'S', p.x, y);
      });
      ctx.restore();
    }
    return {enabled, pick, request, changeScene, paint};
  }

  // The execution history is a snapshot of the submitted route, independent of draft edits.
  function progress(box, run, bt, receipts) {
    box.hidden = !run || !run.patrol;
    if (box.hidden) return;
    const route = run.patrol, size = route.waypoints.length, total = size * route.laps;
    const ended = !['running', 'starting'].includes(run.status);
    const index = !ended && bt && bt.goals_total === total ? bt.goal_index : 0;
    const confirmed = run.mission_progress || receipts;
    const reached = new Set(confirmed && confirmed.total === total ? confirmed.reached_indices : []);
    const lap = i => Math.ceil(i / size);
    const point = i => (i - 1) % size + 1;
    const label = ended ? ({done: '运行结束', failed: '任务失败', cancelled: '已停止'}[run.status] || '结束')
      : run.stop_requested ? '正在停止'
      : reached.size === total && (!index || bt.leg_active === false) ? '全部到达 · 等待运行结果'
      : index ? '第 ' + lap(index) + ' / ' + route.laps + ' 轮 · 航点 ' + point(index) + ' / ' + size
        : '等待当前目标';
    const title = document.createElement('strong');
    title.textContent = (ended ? '上次巡航 · ' : '') + label + '　已到达 ' + reached.size + ' / ' + total;
    const strip = document.createElement('div');
    strip.className = 'patrol-strip';
    for (let i = 1; i <= total; i++) {
      const chip = document.createElement('span'), p = route.waypoints[point(i)-1];
      const active = index === i;
      const status = active && bt.terminal_stop_latch ? '失败' : reached.has(i) ? '已到达'
        : active ? '执行中' : ended ? '未确认' : '待确认';
      chip.className = status === '失败' ? 'failed' : active ? 'current' : reached.has(i) ? 'reached' : '';
      chip.textContent = lap(i) + '轮·' + point(i) + ' ' + status;
      chip.title = p.pose.join(', ') + ' · 停留 ' + p.dwell_s + ' 秒';
      strip.appendChild(chip);
    }
    box.replaceChildren(title, strip);
  }
  window.Patrol = {create, progress};
})();
