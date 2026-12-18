# T-20261219-03 · L1 独立复核报告（第二轮）

- 复核时间：2026-12-19（CST）｜复核人：独立只读 L1 复核（第二轮）
- 被审提交：`25c0c7555440d688b54e9cb1bb20df6005d3c77e`（完整 40 位；`fix(T-20261219-03): 按 L1 首轮订正 3D 路径、旧前端与任务测试`）
- 父提交：`8f84cfb6214d027fb9aa4b1ed16c7859eb8b6269`（第一轮被审提交）
- 基线：`65f94dde1621b387ae80bceae7015ad7c599d817`｜复核时 `HEAD == 25c0c7555440d688b54e9cb1bb20df6005d3c77e`，工作树干净
- 分支/远端：`origin/main = 65f94dde…`，本地 `main` 领先 3 提交（`7f47c8fc`、`8f84cfb6`、`25c0c755`），`git merge-base --is-ancestor HEAD origin/main` rc=1、`git branch -r --contains HEAD` 为空 → **未 push**
- 第一轮报告：`note/进度/00_专题/00_v9.1_CONSOLE_TASKS_2026-12-19/L1_独立复核报告.md`（被审 `8f84cfb6`，FAIL：3 medium + 4 low）
- 结论：**PASS**（blocker 0 / medium 0 / low 3 / info 5；第一轮 3 medium + 4 low 全部闭合）

---

## 1. 结论摘要

1. 修复提交 `25c0c755`（相对 `8f84cfb6`）仅改 13 文件（+630 / −689）：`console.js`（新增 3D 路径绘制、删除旧 scenario/P4/R5 UI 死代码、free-meta/场景默认）、`test_tasks_api.py`（恢复基线 10 项 `/api/tasks` 测试）、新增 `test_console_tasks_api.py`（8 项新目录/任务测试）、`test_console_ui_features.py`（无旧绑定断言）、`test_tasks.py`（blocked 场景可达点与场景默认）、`two_floor_nav.py`（输入目录创建移到预检后）、`console/README.md`、任务 `README.md`、`note/04_配置改动diff.md`、3 个 `t03_*.txt` 证据与第一轮报告入仓；全部在任务卡作用域内。
2. 第一轮 3 项 medium **全部闭合**：3D/Gazebo `drawCloud` 已用 `draw3DPath` 绘制 `overlay.global/local`，`showPath` 判据与文档表述一致；旧 `bindScenarios`/P4/R5 前端逻辑与 `el.scenario*`/`p4Suite*`/`r5*` 引用已删且 UI 测试断言无残留；旧 `/api/tasks` 10 项测试字节级恢复、新测试独立成文件、`test_voxel_stream.py` 纳入，15 模块 101 tests 与 `test_scene.py` 17 tests 独立复跑一致。
3. 第一轮 4 项 low **全部闭合**：blocked 默认/随机点改为同层可达点（9 组组合均 `has_route=True`）且测试覆盖；`free-meta` 由 `renderFreeMeta` 填充并接入场景/算法/BT 变更；custom 输入目录创建移到 preflight 之后且拒窗测试通过；README/note04 基线红订正为 T-07（`08f33fcc` 为 `T-20261218-07`）。
4. 全量 diff `65f94dde..25c0c755`（42 文件，+2243 / −901）未见新 blocker/medium、未见假绿/越界/判据改动/旧证据改动/note 代码副本；本轮新增 3 项非阻断 low（docs_gates 计数滞后 1、`live_telemetry.py` 缺 ACL、`v_py_static` "8 个改动 Python 文件"措辞不精确）与 5 项 info。
5. 边界：真机/ARM **NOT_RUN**；未 push；未改冻结判据/阈值、预检/ISO/launch 与旧证据目录；报告仅落盘本文件。

---

## 2. 作用域、提交边界与冻结面

- 任务卡 `.ai/tasks/T-20261219-03.md` 作用域：`subprojects/console`、`subprojects/simulation`、`scripts/sim`、`scripts/verify`、`note/进度/00_专题`、`note/04_配置改动diff.md`、`note/索引`、`note/编译`、`scripts/ops`、`navigation/platform/nav_platform`。
- `git diff --name-only 65f94dde..25c0c755` 共 42 文件，逐件全部落在白名单内（越界检查输出为空）。`note/进度` 下仅本任务目录；无任何旧任务证据目录被改。
- `git diff --name-status` 中无 `scripts/dev/dev.py`、`scripts/verify/v3_isolation.sh`、`nav_window_preflight*.sh`、`nav_isolation.*`、`navigation/**`、`scan_far_sim.launch`；`scripts/ops/compile_notes.py` 仅 `EXPECT['sec04']` 586→587 一行，与 `grep -c '^## ' note/04_配置改动diff.md` = 587 一致；`scripts/verify/_window_receipt.tsv` 仅追加 4 行 `T20261219-BT-*`（round1 已验证 `validate_window` 通过、`windows/` 目录存在）。
- `git diff 65f94dde..25c0c755 --check` rc=0；`git status --short`（报告落盘前）为空。
- 未改冻结判据阈值、未改旧证据；`validation.py` 本轮 0 改动（round1 已核其 custom 分支未放宽既定判据）。

---

## 3. 第一轮问题逐项闭合核对

### 3.1 Medium 1（3D/Gazebo 路径可视化）— 闭合

| 核对点 | 结果 | 依据 |
| --- | --- | --- |
| `drawCloud` 绘制 `overlay.global/local` | **闭合** | `subprojects/console/console/ui/assets/console/console.js:852-871` 新增 `draw3DPath(message, colour, width)`，取 `poses[].pose.position`（兼容 `item.position`），用同一相机 `project([x,y,z])` 逐个投影，`ctx.stroke()` 折线；`:890-891` 以 `#4cc9f0`(2.2px) 绘 `overlay.global`、以 `#ffb703`(1.8px) 绘 `overlay.local`，绘制在实体/点云之后、机器人符号之前。 |
| 无内容判据更新 | **闭合** | `console.js:699-700` `showPath = !!(overlay.global || overlay.local)`，并纳入空状态提示判据（`!showSolid && !showCloud && !showRobot && !showPath`），不再误显示“未加载/无点云”提示。 |
| live 链路确实驱动 3D | **闭合** | `applyLiveTelemetry`（`:2106-2127`）把 `live.global_path`/`local_trajectory` 的 `points` 经 `toPath` 转为 `{poses:[…]}` 写 `overlay.global/local`，末尾调用 `drawCloud()`；`live_telemetry.py:64-91` 输出 `points:[[x,y,z],…]` 与 `toPath` 结构匹配。 |
| README/note04 不再夸大 | **闭合** | 任务 `README.md:35-36`「注入现有 3D/Gazebo canvas 与 BT 树状态渲染」、`subprojects/console/console/README.md:35-36`「页面 3D/Gazebo 视图按 400ms 轮询更新载体/路径与 BT 树节点状态」（轮询间隔 `console.js:2139` `setInterval(poll, 400)`）、`note/04_配置改动diff.md:10326-10327`（「Console JS 轮询 `.../live` 更新 3D/Gazebo 载体/路径与 BT 树状态」「`drawCloud` 已加 `draw3DPath`」）均与实际行为一致。2D map-canvas（`paintPath`，`:371-372`）保留，②/③ 均可看到路径。 |

### 3.2 Medium 2（旧前端残件）— 闭合

| 核对点 | 结果 | 依据 |
| --- | --- | --- |
| 删除旧 scenario dispatch/P4 suite/R5 panel 逻辑 | **闭合** | `git diff 8f84cfb6..25c0c755 -- console.js` 删除 `scenarioState/refreshScenarios/dispatchScenario/bindScenarios`、`p4SuiteState/refreshP4Suite/dispatchP4Suite/bindP4Suite`、`r5State/refreshR5*/dispatchR5Task/bindR5` 整段（约 400 行），并删除 `bindScenarios()/bindP4Suite()/bindR5()` 初始化调用。 |
| 删除 `el.scenario*`/`p4Suite*`/`r5*` refs | **闭合** | `console.js:33-55` 的 20+ 个旧 `el.*` 键已删除；`grep -n "scenarioState|bindScenarios|dispatchScenario|p4Suite|el\.scenario|el\.p4Suite|el\.r5|/api/scenarios|/api/r5|scenario-orchestrator"` 在 `console.js` 与 `ui/` 目录均 0 命中（rc=1）。 |
| HTML 无旧卡片/旧 DOM | **闭合** | `ui/console.html` 已无 `scenario-*`、`p4-suite-*`、`r5-*`、`panel-r5`；存在 `fixed-task-card`/`free-task-card`/`free-meta`/`bt-tree-card` 等新 ID。 |
| UI 测试断言无旧绑定/DOM | **闭合** | `test_console_ui_features.py:59-60` 断言 `scenario-card/p4-suite-card/r5-card/panel-r5` 不存在；`:72-74` 断言 JS 不含 `bindScenarios`/`scenario-orchestrator`/`p4-suite-run`；`:81` 断言 `draw3DPath(overlay.global`、`renderFreeMeta`；`:80-87` 断言新入口控件/逻辑片段。 |
| 后端兼容保留不越界 | 符合 | `agent.py` 旧 `/api/scenarios*`、`/api/r5/*` 路由仍保留（未要求删除），`scenarios.py` 拒绝 direct 不变。 |

### 3.3 Medium 3（测试口径）— 闭合

| 核对点 | 结果 | 依据 |
| --- | --- | --- |
| `test_tasks_api.py` 恢复基线 10 项 `/api/tasks` 测试 | **闭合** | `git diff 65f94dde..25c0c755 -- subprojects/console/console/test_tasks_api.py` 输出为空（与基线逐字相同）；当前 10 个 `def test_`（`:33/49/58/71/85/103/115/121/128/138`），覆盖幂等/冲突、非法任务、取消队列、审计 JSONL 字段+0600、executor dry-run、跨源拒绝/无通配、Content-Type、XFF 忽略、teleop 直写禁止、远程分类仅信息。 |
| 新固定/自由任务测试独立在 `test_console_tasks_api.py` | **闭合** | 新文件（255 行）含 8 个 `def test_`：目录清单/固定参数/自由场景/负控/HTTP 派发负控+run detail+live/命令 builder/委托 dispatch；相对原 `8f84cfb6` 的 `test_tasks_api.py` 仅新增 `:60-62` blocked 可达点与默认目标断言，原 8 项无删减（`diff` 仅 3 行新增）。 |
| `test_voxel_stream.py` 纳入 | **闭合** | `subprojects/console/console/README.md:180-182` 验证命令已追加 `test_console_tasks_api test_voxel_stream`；证据 `t03_console_all.txt` 首部含 `[voxel]` 行。 |
| 复跑 15 模块 101 tests | **通过** | 独立在 `subprojects/console/console` 跑 15 模块（`test_bt_tree test_capability test_capability_runner test_route_planner test_console_features_api test_console_ui_features test_scenarios_api test_r5_api test_tasks_api test_console_tasks_api test_agent_contract test_maps_guard test_runs_api test_deploy_guard test_voxel_stream`）→ `Ran 101 tests in 8.758s OK`，rc=0，与 `t03_console_all.txt`（101 tests OK、`UNITTEST_RC=0`）一致。算术自洽：round1 13 模块 86 + 恢复旧 2 项（10−8）+ 新文件 8 项 + voxel 5 项 = 101。 |
| 复跑 `test_scene.py` 17 tests | **通过** | `python3 -B …/two_floor_nav/test_scene.py` → `Ran 17 tests in 27.476s OK`，rc=0，与 `t03_scene_tests.txt`（17 tests、`SCENE_RC=0`）一致；含 `test_preflight_refusal_never_calls_engine`、`test_bt_only_and_custom_pose_plan`、回执 `orchestrator=bt` 负例。 |
| README/note04/证据口径一致 | **闭合** | 任务 `README.md:39-42` 与 `note/04_配置改动diff.md:10327` 均写「Console 15 模块 101 tests OK（旧 10 项保留 / 新测试独立 / 含 voxel）」+「`test_scene.py` 17 tests OK」；`t03_console_all.txt`/`t03_scene_tests.txt` 数字一致。 |

### 3.4 第一轮 Low 4 项 — 全部闭合

| 低项 | 结果 | 依据 |
| --- | --- | --- |
| L1 `free_blocked` 默认/随机目标不可规划 | **闭合** | `test_tasks.py:171-179` 为 `two_floor_blocked` 单独定义 `initial_points`/`goal_points`/`default_initial_pose=[5,1,0,0]`/`default_goal_pose=[-2,-2,0,0]`；`:331-334` `_prepare_free` 按场景默认取值（实测 `flow=free,scene=two_floor_blocked` 默认请求为 `case=blocked initial=[5,1,0.0,0] goal=[-2,-2,0,0] window=T20261219-BT-blocked`）；`console.js:2232-2241` `setFreePose` 改用 `currentFreeScene()` 的场景点池，`:2063-2071` 切场景强制覆盖默认点。独立用 `two_floor_nav.plan_case('blocked', initial, goal)` 复算 9 组 blocked 点组合全部 `ok=True`、`has_route=True`（open 9 组亦全部有路径）；`test_console_tasks_api.py:60-62` 断言 blocked `goal_points` 含 `[-2,-2,0,0]` 且 `default_goal_pose` 为 `[-2,-2,0,0]`。 |
| L2 `free-meta` 永远「加载中…」 | **闭合** | `console.js:2051-2061` 新增 `renderFreeMeta()` 写入场景标签/map_id/初始与目标点数/四角色算法值/BT 值；由 `applyFreeSceneDefaults`（`:2063-2071`，`fillFreeCatalog` 末尾 `:2084` 调用）、`setFreePose`（`:2240`）及 `bindFreeScenario`（`:2294-2298`，场景/算法/BT change 事件）触发；`test_console_ui_features.py:81` 断言 `renderFreeMeta` 存在。 |
| L3 custom 输入目录在 fail-closed 检查前创建 | **闭合** | `scripts/sim/two_floor_nav.py:246-267`：`validate_window`→`ports_idle`→工具检查→preflight（写 log，rc≠0 抛错）→二次 `ports_idle`→才创建 `input_dir`/写 `_custom_inputs`→`plan_case`；`test_scene.py:197-212` `test_preflight_refusal_never_calls_engine` 复跑通过（引擎未调用、仅 `.preflight.log` 存在、无 `output`）。 |
| L4 README 基线红时点笔误 | **闭合** | 任务 `README.md:50-51` 与 `note/04:10327` 均改为「T-07 引入的基线红」；`git show -s 08f33fcc` = `feat(T-20261218-07)…`，即 `/cmd_vel` 注释行由 T-07 引入、基线 `65f94dde` 已含；本卡对 launch/预检/ISO 0 改动。 |

### 3.5 旧 JS 残留 / 新增测试文件 / ACL / 文档

- 旧 JS：`scenario-orchestrator`、`bindScenarios`、P4/R5 残留 0 命中（见 3.2）；`console.js`/`mission_events.js` `node --check` rc=0，`test_mission_events.js` `ALL PASS (0 failures)` rc=0（与 `t03_node_check.txt`/`t03_node.txt` 一致）。
- 新增提交与文档：`test_tasks.py`（round1 新增）与 `test_console_tasks_api.py`（本轮新增）均已在被审提交树内；`test_tasks.py` 在 `check_console.sh:54` 列入 py_compile；两者及 `live_telemetry.py` 均在 `t03_static_changed.txt` 的 `v_py_static` 8 件清单；`console/README.md:180-182` 与任务 README/note04 均已列入测试口径。
- ACL：本轮/本卡新增文件 14 个中 13 个含 `user:ros1-slam:rwx`；**`subprojects/console/console/live_telemetry.py` 缺失 ACL**（详见 4.2）。

---

## 4. 本轮问题清单（按严重级别）

### 4.1 blocker / medium
- 无。

### 4.2 low

**R2-L-01（第一轮 L4/证据类残留，非阻断）`docs_gates.txt` 的 md 份数/孤儿计数滞后 1**
- 位置：`note/进度/00_专题/00_v9.1_CONSOLE_TASKS_2026-12-19/docs_gates.txt:12,14,35`
- 证据：该件（生成于 `7f47c8fc`，`git log -- docs_gates.txt` 无 `25c0c755` 改动）记「范围 792 份 md / 孤儿 634 / `L1_独立复核报告.md` × 82」；在 `25c0c755` 提交树（写本报告前、工作树干净）只读复跑 `python3 -B scripts/dev/dev.py lint` 实测「范围 793 份 md / 孤儿 635 / `L1_独立复核报告.md` × 83」，断链 0、戳失真 28、空件 0、同名 14 组一致，`RC=0`。差 1 = 第一轮报告 `L1_独立复核报告.md` 在 `25c0c755` 入库后计入 `git ls-files`，而 `docs_gates.txt` 生成于其入库前。
- 影响：仅计数滞后 1，不改变任何门禁 RC=0 与实质结论，非假绿；与 `T-20261219-01` round2 先例同类。建议下次门禁重采即可。

**R2-L-02（新，卫生项）新源码 `live_telemetry.py` 缺项目 ACL**
- 位置：`subprojects/console/console/live_telemetry.py`（文件级；`getfacl` 仅 `user::rw-/group::rw-/other::r--`，无 `user:ros1-slam:rwx`）
- 证据：同批新增文件 `test_tasks.py`、`test_console_tasks_api.py`、任务 README/docs_gates/`t03_*`/`windows/README.md` 均含 `user:ros1-slam:rwx`（14 个 added 文件中仅此件为 0）；本卡 `agent.py` 等基线文件均带该 ACL，符合项目坑 17 / 新源码 ACL 约定。
- 影响：纯权限卫生，不影响功能/测试；补一条 `setfacl -m u:ros1-slam:rwx subprojects/console/console/live_telemetry.py` 即可。

**R2-L-03（新，文档精度）`v_py_static` "改动 8 个 Python 文件" 与实际 12 个改动 Python 文件口径不完全一致**
- 位置：`note/进度/00_专题/00_v9.1_CONSOLE_TASKS_2026-12-19/README.md:41`、`note/04_配置改动diff.md:10327`、`t03_static_changed.txt`（被检件数=8）
- 证据：`git diff --name-only 65f94dde..25c0c755 -- '*.py'` 共 12 个：`compile_notes.py`、`two_floor_nav.py`、`agent.py`、`live_telemetry.py`、`scenarios.py`、`test_console_tasks_api.py`、`test_console_ui_features.py`、`test_scenarios_api.py`、`test_tasks.py`、`scene.py`、`test_scene.py`、`validation.py`；`t03_static_changed.txt` 仅覆 8 个（缺 `compile_notes.py`、`test_console_ui_features.py`、`test_scenarios_api.py`、`test_scene.py`）。缺检 4 件分别被 `compile_notes.py --check`、15 模块单测、`test_scene.py` 17 tests 实际导入/运行覆盖，未漏跑失败用例。
- 影响：仅表述范围易被读成「全部改动 Python 文件」；不影响测试通过结论，非假绿。建议后续措辞改为「8 个关键/核心 Python 文件 `v_py_static.sh` rc=0，其余由单测/文档门禁覆盖」。

### 4.3 info

- **I-01** `t03_console_all.txt` 仅保存点号输出与 `Ran 101 tests … OK / UNITTEST_RC=0`，未记 15 模块名单/命令；本轮独立用 15 模块组合复现 101（`subprojects/console/console/README.md:177-182` 的验证命令为 `pytest test_agent_contract.py test_maps_guard.py` + 11 模块 unittest = 68+21=89 tests，另 12 tests 来自既有 `test_runs_api.py(5)+test_deploy_guard.py(7)`，该两模块在基线 README 也未列入验证段，属既有文档口径，不影响本卡 15 模块 101 tests 证据）。
- **I-02** `two_floor_nav.execute_case` 现在 preflight 通过后创建 inputs 并调用 `plan_case`；若 `plan_case`（如非法 bt_tree/算法/位姿）失败，输出目录会留下 `.preflight.log`（原本即如此）与已创建的 `*.inputs/{task.json,app.yaml}`（新增副作用顺序变化，无进程启动）。属拒窗零副作用目标之外的极端错误路径，记录不阻断。
- **I-03** `console.js` `fitView()`（`:528-550`）只在实体/点云/机器人有界时自动取景；若 3D 面板未加载世界/点云而仅有实时路径+机器人，初视角按机器人 1m 跨度取景，路径可能需手动缩放/拖拽查看。路径线条确已绘制，不影响 medium 1 闭合；实际运行通常已按地图加载世界实体（`selectWorldForMap`）。
- **I-04** 既有项未变：`scenarios.py` 仍兼容 `orchestrator='bt'`（拒绝 `direct`/其它）；`agent.py` `_scenario_watch(..., relay=None)` 形参未用；任务卡仍 `in_progress`/验收未勾（提交不含 `.ai/`，属接力层收口）；忽略目录 install 副本可能保留旧 direct 件（round1 info 3）。
- **I-05** `subprojects/console/console/README.md:55,62,66,70` 保留历史变更记录「页面新增 P4 四工况一键卡片 / 场景测试任务下发 / ⑦ R5 页签」，与同文件新段「旧卡片已移除、R5 合并到固定任务」为前后历史沿革；不是当前 UI 状态宣称，未构成新回归（如需可加「历史」标注）。

---

## 5. 全量 diff 复核与边界确认

- 全量 `git diff 65f94dde..25c0c755` 42 文件（含第一轮报告入仓）：除上述 13 个 round2 文件外，其余为 round1 已审实现与证据（two_floor 全 BT/scene/validation/receipt、`test_tasks.py`、Console `agent.py`/`scenarios.py`/`live_telemetry.py`/HTML/CSS、证据与 docs 索引），本轮抽查未发现新 blocker/medium。
- 安全/边界：新增 `/api/tasks/*` 负控（同源、JSON、64KB、run_id 正则、404 不泄路径）由 `test_console_tasks_api.py` 保留；旧 `/api/tasks` 安全/幂等/审计/teleop 直写测试已恢复（10 项）。无新网络暴露、无新密钥、无命令拼接面变化。
- 假绿检查：101/17 测试真实复跑通过；证据数字与复跑一致；`docs_gates` 仅计数滞后 1（R2-L-01），`compile_notes.py --check`/`dev.py docs --check` 独立复跑 rc=0；无伪造 PASS、无规避门禁。
- 越界/冻结面：全文件在白名单；未动冻结判据/阈值/预检/ISO/launch/旧证据；未运行仿真/容器写/8780 写操作。
- `note/` 证据目录（11 文件：`docs_gates.txt`、`L1_独立复核报告.md`、`README.md`、`t03_bt_live_summary.json`、`t03_check_console.txt`、`t03_console_all.txt`、`t03_node_check.txt`、`t03_node.txt`、`t03_scene_tests.txt`、`t03_static_changed.txt`、`windows/README.md`；md×3、json×1、txt×7）中 `.py/.sh/.js/.launch` 计数 0，符合 P-302 无代码副本。
- 真机/ARM：**NOT_RUN**；只 commit 不 push（3 提交领先；`git branch -r --contains` 空）；`git status --short`（报告落盘后）仅 `?? note/进度/00_专题/00_v9.1_CONSOLE_TASKS_2026-12-19/L1_独立复核报告_round2.md`。

---

## 6. 独立运行命令与读数（全部只读；报告落盘前于提交树执行）

| 命令/检查 | 读数 |
| --- | --- |
| `git rev-parse HEAD` / `git show -s --format='%H %s' HEAD` | `25c0c7555440d688b54e9cb1bb20df6005d3c77e` / `fix(T-20261219-03): 按 L1 首轮订正 3D 路径、旧前端与任务测试` |
| `git rev-parse origin/main`、`git rev-list --count origin/main..HEAD`、`git merge-base --is-ancestor HEAD origin/main` | `65f94dde1621b387ae80bceae7015ad7c599d817`、`3`、rc=1；`git branch -r --contains HEAD` 为空 → 未 push |
| `git diff 8f84cfb6..25c0c755 --stat` / `git diff 65f94dde..25c0c755 --stat` | 13 文件 +630/−689 / 42 文件 +2243/−901 |
| `git diff --name-only 65f94dde..25c0c755` 白名单过滤 | 无越界文件（输出空） |
| `git diff 65f94dde..25c0c755 --check` | rc=0 |
| `git diff 65f94dde..25c0c755 -- subprojects/console/console/test_tasks_api.py` | 空（与基线逐字一致，10 个 `def test_`） |
| `cd subprojects/console/console && python3 -B -m unittest test_bt_tree test_capability test_capability_runner test_route_planner test_console_features_api test_console_ui_features test_scenarios_api test_r5_api test_tasks_api test_console_tasks_api test_agent_contract test_maps_guard test_runs_api test_deploy_guard test_voxel_stream` | `Ran 101 tests in 8.758s OK`，rc=0（与 `t03_console_all.txt` 一致） |
| 同上但仅 README 段列出的 11 模块 unittest | `Ran 68 tests in 5.599s OK`，rc=0（另 33 = agent_contract 19 + maps_guard 2 + runs_api 5 + deploy_guard 7） |
| `python3 -B subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/test_scene.py` | `Ran 17 tests in 27.476s OK`，rc=0（与 `t03_scene_tests.txt` 一致） |
| `node --check subprojects/console/console/ui/assets/console/console.js` / `mission_events.js` / `node subprojects/console/console/test_mission_events.js` | rc=0 / rc=0 / `ALL PASS (0 failures)` rc=0（与 `t03_node_check.txt`/`t03_node.txt` 一致） |
| `bash scripts/verify/v_py_static.sh <t03_static_changed.txt 8 件>` | `PY STATIC OK（被检件数=8）`，rc=0（与证据一致） |
| `bash -n subprojects/console/console/check_console.sh` | rc=0 |
| `python3 -B scripts/ops/compile_notes.py --check` / `scripts/dev/dev.py docs --check` | 均 `应有页 43｜缺失/过期 0｜多余 0｜断链 0｜一致`、`[v7] 现场未跟踪文件 27 个`，rc=0 |
| `python3 -B scripts/dev/dev.py lint` | 范围 **793** 份 md / 断链 0 / 孤儿 **635** / 戳失真 28 / 空件 0 / 同名 14 组，rc=0（`docs_gates.txt` 记 792/634，见 R2-L-01） |
| `python3 -B scripts/ops/verify_design_baseline.py` | 通过：15 页全文与链接 / 32 原包及 AND 前置 / AR 11、X 14、OPN 9 / Git 基线摘要，rc=0 |
| `bash docker/lint.sh` | 19 RUN + compose + 12 脚本全 `[OK]`，`lint 全部通过 —— 可以构建了`，rc=0 |
| `grep -c '^## ' note/04_配置改动diff.md` | 587 = `EXPECT['sec04']` = 主题速查/编译索引声明 587 |
| 离线 `two_floor_nav.plan_case` 自由场景点矩阵 | open 3×3 全 `ok=True` 有路径；blocked 3×3 全 `ok=True`、`has_route=True`、`expected_refusal=None` |
| 离线 `test_tasks.prepare_dispatch` 自由默认 | `scene=two_floor_blocked` → `case=blocked initial=[5.0,1.0,0.0,0.0] goal=[-2.0,-2.0,0.0,0.0] window=T20261219-BT-blocked`；默认 open → `initial=[5,1,0,0] goal=[-5.9,1.1,1.6,0]` |
| `grep -n "scenarioState|bindScenarios|dispatchScenario|p4Suite|el\.scenario|el\.p4Suite|el\.r5|/api/scenarios|/api/r5|scenario-orchestrator" console.js` 及 `ui/` 全目录 | 0 命中（rc=1） |
| `git diff --diff-filter=A --name-only 65f94dde..25c0c755` + `getfacl` | 14 个新增文件；13 个含 `user:ros1-slam:rwx`，仅 `live_telemetry.py` 缺失（R2-L-02） |
| 证据目录 `find`（含子目录） | 11 文件（md×3 / json×1 / txt×7），`.py/.sh/.js/.launch` 0 个 |
| `git status --short`（报告落盘前 / 落盘后） | 空 / 仅 `?? …/L1_独立复核报告_round2.md` |

---

## 7. 边界确认

- 本复核只读：唯一写入 `note/进度/00_专题/00_v9.1_CONSOLE_TASKS_2026-12-19/L1_独立复核报告_round2.md`；未修改任何代码/证据/文档，未 `git add/commit/push`，未启动仿真或写入容器，未触碰 8780 生产 Console。
- 真机/ARM：**NOT_RUN**；未改冻结判据阈值/预检/ISO/launch；旧证据目录未被改动；未新增 note 代码副本（P-302）。
- 结论：**PASS** — 第一轮 3 medium + 4 low 全部闭合，无新 blocker/medium，3 项非阻断 low（R2-L-01 docs_gates 计数滞后 1、R2-L-02 `live_telemetry.py` 缺 ACL、R2-L-03 `v_py_static` 8/12 表述）+ 5 info 不影响验收。
