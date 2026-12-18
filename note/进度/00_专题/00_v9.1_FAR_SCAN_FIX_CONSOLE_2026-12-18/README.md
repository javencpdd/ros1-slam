# T-20261218-08 · FAR+SCAN 接入 Console/验收与 far_node 根因修复

> 最新更新时间：2026-12-18；负责人：qoder；边界：仅 x86 仿真与仓内代码/证据；真机 / ARM **NOT_RUN**；只 commit 不 push；未改上游 `scan_planner` 源码、未改判据阈值与旧失败证据。

## 1. far_node 根因修复

- **stale 支路覆盖世界系名**：`navigation/algorithms/planning/global/spatial/far/far_node.py` main 循环原写法
  `_seq, frame = state.request_cancel(now, 'far_waypoint_stale')` 把闭包里的 `frame`（`map`）覆盖成取消报文，
  后续结果被误判 `E_FAR_TERRAIN`。改为独立变量 `_cancel_seq, cancel_payload` 后发布取消，不再写 `frame`；
  `tests/test_far_node.py` 新增 AST 回归 `test_stale_cancel_does_not_rebind_world_frame`（main 内 `frame` 不得出现 Store）。
- **身份瞬时拒绝根因**：FAR(C++) 与适配器(Python) 各自缓存 `/clock`，同一结果 `produced_at` 可带几十毫秒正偏差；
  原合同要求 `created_at <= produced_at <= now` 导致正常结果偶发 `E_FAR_REFERENCE_RESULT`。
  最小修复：`RESULT_CLOCK_SKEW_S=0.05` 仅用于身份窗口边界（`created_at-skew <= produced_at <= now+skew`）并给出
  `detail`（`produced_before_created`/`produced_after_receive` 等）/时间读数；消费者要求 `created_at <= valid_from <= now`，
  故 `waypoint_reference` 把起始时刻钳到 `max(produced, created_at)` 且不超过接收时刻；**时钟回滚仍严格永久拒绝**
  （`clock_invalid`，既有回滚合同单测未放宽，新增 `test_clock_rollback_rejects_with_diagnostic_even_with_skew`）。
  其余新增边界单测：`test_reference_result_timestamp_skew_is_bounded_and_diagnosable`、
  `test_reference_result_past_skew_is_admitted_and_clamped`。FAR 套件：`82 passed, 1 skipped`。

## 2. far_scan_bridge 与 FAR+SCAN 入口

- `navigation/algorithms/planning/local/spatial/scan/scripts/far_scan_bridge.py`：
  - `~frame` 默认空=继承输入 `header.frame_id`（空则回落 `map`），显式非空可覆盖；日志记录 `frame=auto(inherit)` / 解析结果；
  - 新增 `resolve_frame` 与 `copy_header`：输出 `/initial_path`、`/scan_planner/goal` 用全新 `Header`（复制 seq/stamp），**不修改 incoming header**。
- `verify/test_far_scan_bridge.py` 新增帧语义/新 header/非变更断言，共 16 项 ALL PASS；`verify/v_scan_far.sh` 不再强制 `_frame:=world`，
  日志重置、按 PID 组清理、端口/运行目录/安装前缀可控。
- `navigation/robots/bringup/launch/scan_far_sim.launch`：移除 `waypoint_timeout_s=300` 规避项，恢复 far_stack 默认 `10.0 s`。
- 新安装代际 `f2521ea2bef977239213ab80e79f96796b688dd17f2e7ac457956daa6ed17308`（x86_sim）构建 `BUILD_RC=0`，
  容器内 `verify_install.py` rc=0；安装的 `far_node.py` / `far_scan_bridge.py` / `scan_far_sim.launch` 与源码 sha256 逐件一致
  （`generation_build_and_verify.txt`、`generation_identity.json`、`generation_ready.json`）。

## 3. M1 仿真复跑（x86，PASS）

- 经 Console 场景下发在容器 `ros1-slam-sim` 隔离端口（ROS 11323 / Gazebo 11355）运行 `v_scan_far.sh`，M1 官方案例
  `goal=(-0.85,-1.25,0)`，探针 70 s；共两次独立实跑均 PASS（首轮 API 直发 `run-20261218-152154-44dd0f`，次轮 Console UI
  按钮下发 `run-20261218-152629-269bbc`；归档次轮全量证据，首轮 `console_api_*` + `probe_api_run.json` 一并留存）。
- 次轮结果（`probe.json`）：`verdict=PASS`，`bt_outcome=reached`、`bt_arrived=true`、`/robot/scan/arrived=True`，
  `gt_dist_to_goal_m=0.0897`（≤0.15 m）、`est_dist_to_goal_m=0.1008`（≤0.50 m）、`est_travel_m=1.3962`、`gt_travel_m=1.4332`、
  `max_speed_mps=0.3`、`speed_frames=108`、`cmd_frames=640`、`max_cmd_gap_s=0.138`；checks 全 true。
- `/nav/3d/global/status`（`status.txt`）：`rejected_results=0`、`stale_waypoints=0`、`bad_results=0`、`unnamed_results=16`、
  `legacy_identity_ignored=2`、`legacy_goal_ignored=1`、`unassociated_waypoints=0`、`assoc_diagnostic_fail=16`；
  `waypoint_timeout_s: 10.0`（`stack.log.gz` 参数表）；`far_scan_bridge` 日志 `frame=auto(inherit)`、`FAR->SCAN frame resolved: map`。
- 默认 10 s 超时下的如实观测：FAR+SCAN 是单次两点滚动路径，到点后 FAR 结果不再刷新，故在到点（约 20 s）后 stale 支路触发一次
  （`invalidations=1`），末帧状态为 `ok=false, reason=E_FAR_CANCEL_UNACKED, points=0`，BT 的 `path_state=failed` 但
  `outcome=reached`；全程 **无 `E_FAR_TERRAIN` / 无 `E_FAR_REFERENCE_RESULT`**，探针全判据仍 PASS，`rejected_results=0`。
  这与 T-07 用 `waypoint_timeout_s=300` 规避时 `invalidations=0/points=16` 的差异已如实保留，不掩盖状态帧末态。
- Console 端到端：`scenario=far_scan, case=m1_official, orchestrator=bt, algorithm=far_scan, bt_tree=navigate_with_planner.xml, mode=execute`；
  `console_run.json` `status=done, success=true, returncode=0, output_ready=true`；`console_run.log` 含 `FAR+SCAN 结论 = PASS`；
  `console_ui_check.txt` 记录浏览器选项/字段禁用逻辑与 UI 点击下发日志。
- 生成代际选择：`far_scan` 命令由白名单模板构建，安装代际取容器默认 `NAV_INSTALL_PREFIX` 或 Console 进程环境
  `V8_FAR_SCAN_INSTALL_PREFIX`（容器内路径，本卡 E2E 使用 f252 安装）；不修改 `docker/.env`/canonical 容器镜像。

## 4. Console 场景目录/API/UI 与测试

- `subprojects/console/console/scenarios.json` 新增 `far_scan` 场景（`m1_official`、`bt`、`far_scan`、`navigate_with_planner.xml`、仅 `execute`）；
  `scenarios.py` 新增白名单命令构建（`docker exec ros1-slam-sim bash -lc ... v_scan_far.sh`，隔离 11323/11355、goal、70 s、可选安装前缀）；
  `console.js`/`console.html`/`README.md` 同步字段禁用逻辑（窗口/端口/超时仅 `two_floor execute` 生效）与 FAR+SCAN 提示；
  `test_scenarios_api.py`/`test_console_ui_features.py` 补正负控、幂等、单活跃运行冲突与命令构建断言。
- 测试（host，`console_unittest.txt`）：11 模块 **61 tests OK**（含 scenarios 6、ui 5、tasks/runs/features/bt_tree/capability/route/deploy/voxel 等）；
  `pytest` 契约+地图 **21 passed**；ops `pytest` **7 passed**；`node test_mission_events.js` **ALL PASS**；
  `check_console.sh` 仅 `BT config profile keys` FAIL（`test_bt_config.py` 2 FAIL 与 HEAD 既有基线
  `00_v9.1_CONSOLE_USABLE_2026-12-15/test_bt_config_baseline_HEAD.txt` 逐行一致，`navigation/platform/nav_bt` 不在本卡作用域、未改动），
  其余 PASS/SKIP（含 `/api/health|stacks|whoami`）。
- 临时 Console agent 使用 `127.0.0.2:8780` + 仓内临时数据目录完成 API 与浏览器 UI 两次下发；测试后已停临时进程并清理临时数据目录，
  未改动生产 8780 进程。生产 Console 重启需带 `V8_FAR_SCAN_INSTALL_PREFIX=<f252 容器内 install 路径>` 才能默认选用本代际（或由容器默认代际更新）。

## 5. 文档与边界

- 已追加 `R5-01_RESULT_MATRIX.md` §48、`R5-01_EXIT_ASSESSMENT.md` §2b.24 与 `note/04_配置改动diff.md` 本卡段（`EXPECT['sec04']` 579→580 并重生成主题速查/编译索引）；
  旧失败证据/T-07 原件不改；**R5-01 正式出口仍「未达」**；真机/ARM **NOT_RUN**；
  `scan_planner` 上游源码、冻结阈值与判据、Safety/OPN-03 边界未改；只 commit 不 push。
- 文档门禁：`compile_notes.py --check`、`dev.py docs --check`、`dev.py lint`、`verify_design_baseline.py`、
  `docker/lint.sh`、`git diff --check` 均 rc=0（`docs_gates.txt`）。
- 证据文件：`probe.json`、`goal.json`、`status.txt`、`bridge.log`、`nodes.txt`、`harness.log`、`stack.log.gz`、
  `console_run.json`、`console_run.log`、`console_ui_check.txt`、`console_api_*`、`probe_api_run.json`、
  `far_unit_tests.txt`、`far_scan_bridge_tests.txt`、`scan_bt_bridge_tests.txt`、`console_unittest.txt`、
  `console_pytest_contract_maps.txt`、`console_ops_pytest.txt`、`console_mission_events.txt`、`check_console.txt`、
  `test_bt_config.txt`、`generation_identity.json`、`generation_ready.json`、`generation_build_and_verify.txt`、
  `docs_gates.txt`。

## 6. 复跑命令

```bash
# FAR / bridge 单测（host）
PYTHONPATH=navigation/interfaces python3 -B -m pytest navigation/algorithms/planning/global/spatial/far/tests -q
python3 -B navigation/algorithms/planning/local/spatial/scan/verify/test_far_scan_bridge.py
# scan_bt_bridge（容器内，使用目标安装代际）
docker exec ros1-slam-sim bash -lc 'source /opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/f2521ea2bef977239213ab80e79f96796b688dd17f2e7ac457956daa6ed17308/install/setup.bash && python3 -B /opt/ros1-slam/navigation/algorithms/planning/local/spatial/scan/verify/test_scan_bt_bridge.py'
# Console FAR+SCAN 下发（临时 agent 或重启后 agent）
V8_FAR_SCAN_INSTALL_PREFIX=/opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/f2521ea2bef977239213ab80e79f96796b688dd17f2e7ac457956daa6ed17308/install \
  bash subprojects/console/console/start_agent.sh --start
# POST /api/scenarios/dispatch: {"idempotency_key":"...","scenario":"far_scan","case":"m1_official","orchestrator":"bt","algorithm":"far_scan","bt_tree":"navigate_with_planner.xml","mode":"execute"}
```
