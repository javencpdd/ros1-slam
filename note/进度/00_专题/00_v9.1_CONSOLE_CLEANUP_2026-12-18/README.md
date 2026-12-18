# T-20261218-09 · Console 低项收口、FAR 旧失败作废与手动待办登记

> 最新更新时间：2026-12-18；负责人：qoder；边界：仅本地 x86 仿真/Console/文档；真机/ARM **NOT_RUN**；只 commit 不 push；旧失败原件仅按主理人本轮授权作废的 FAR 旧官方案例文件已物理删除，其它旧证据不改；未改冻结判据/阈值与 `scan_planner` 上游。

## 1. Console FAR+SCAN 低项

- `navigation/algorithms/planning/local/spatial/scan/verify/v_scan_far.sh`：`FAR_SCAN_INSTALL_PREFIX`/`NAV_INSTALL_PREFIX` 非空但缺少 `setup.bash` 时直接 `FATAL` 退出 rc=2（不再把无效前缀静默导出给子进程）；负控输出见 `t09_prefix_bad.txt`。
- `subprojects/console/console/scenarios.py`：`far_scan` 场景计划输出 `install_prefix`（环境变量值，未设时为 `container-default`）；`agent.py` 场景状态新增 `install_prefix` 字段；`console.js` 场景日志头部回显 `install=<prefix>`；README 与 `test_scenarios_api.py`/`test_console_ui_features.py` 同步断言。
- 生产 `127.0.0.1:8780` Console agent 已用当前代码 + 新代际前缀重启，`/api/scenarios`、`/api/capability/summary` 由旧进程 404 -> 200（`console_restart.txt`，PID 850891）。
- 测试：`test_scenarios_api` + `test_console_ui_features` **11 tests OK**（`t09_targeted_tests.txt`）；Console 宿主 11 模块 **61 tests OK**、`node test_mission_events.js` **ALL PASS**（`t09_console_unittest.txt`、`t09_node_mission.txt`）；`bash -n v_scan_far.sh` rc=0。

## 2. FAR 旧官方案例失败作废与重新评测

- 按主理人 2026-12-18 授权，物理删除并作废 `note/进度/00_专题/00_v9.1_MCL3DL_接入_2026-12-17/` 下旧 FAR 失败原件：
  `far_mcl_probe_fixture.json`、`far_mcl_goal_fixture.json`（FAR+mcl_3dl+local_native 官方 goal 单格空洞 FAIL）、
  `far_mcl_probe_alt.json`、`far_mcl_goal_alt.json`（同轮默认超时失败）与旧 `far_launch.log`。
- 保留同轮补充直线任务 PASS 原件 `far_mcl_probe_alt_pass.json` / `far_mcl_goal_alt_pass.json` 及 PCT+MCL PASS 原件；
  MCL 证据 README 追加 §6 作废记录；旧失败不再作为验收未闭项或 R5 依据。
- 重新评测采用现行 FAR+SCAN（mcl_3dl + FAR 全局 + SCAN 局部，M1 官方 goal=(-0.85,-1.25)）口径：
  T-20261218-08 两次 Console 下发均 PASS；本卡在 f252 新代际上再做一次独立实跑复评，结果见 §2.1。

### 2.1 新代际 FAR+SCAN 复评（x86 仿真）

- 代际 f252（容器 `ros1-slam-sim`，隔离 ROS 11323 / Gazebo 11355，goal=(-0.85,-1.25,0)，70 s，直跑 `v_scan_far.sh`）：
  `probe.json` **verdict=PASS**，`bt_outcome=reached`、`bt_arrived=true`、`/robot/scan/arrived=True`，
  `gt_dist_to_goal_m=0.1062`（≤0.15）、`est_dist_to_goal_m=0.1476`（≤0.50）、`gt_travel_m=1.4192`、`est_travel_m=1.4655`、
  `max_speed_mps=0.3`、`speed_frames=102`、`cmd_frames=614`、`max_cmd_gap_s=0.209`，checks 全 true。
- `/nav/3d/global/status`：`rejected_results=0`、`stale_waypoints=0`、`bad_results=0`、`unassociated_waypoints=0`、
  `invalidations=1`、`unnamed_results=15`；`waypoint_timeout_s: 10.0`；默认 10 s 下到点后 stale 触发一次，
  末帧 `E_FAR_CANCEL_UNACKED`/`points=0`、BT `path_state=failed` 但 `outcome=reached`；全程无 `E_FAR_TERRAIN` /
  `E_FAR_REFERENCE_RESULT`。输出归档 `far_reeval/`（`probe.json`、`status.txt`、`harness.log`、`stack.log.gz` 等）。

## 3. 手动待办与口径登记

- **two_floor**：按主理人 2026-12-18 指示，后续由用户通过 Console 任务台手动测试；从自动待办移出，记为“人工手动测试待回填”，不排自动测试卡，结果回填前不写 PASS。
- **SCAN 残余**（obstacle INVALID / cancel legacy INVALID / locloss FAIL）：同 two_floor 口径，从自动待办移出，记为“用户通过 Console 任务台手动测试待回填”，不再排自动测试卡；现有历史读数保留，不因移出自动待办改写为 PASS。
- **OPN-03 在线切片**：按用户口径也由用户手动测试；不排自动测试卡；在线消费者当前仍为 NOT_RUN（未实现/未验收），不写 PASS。
- **P4 HDL 修复链**：按建议处理方向为“保持生产阈值不变，沿用已登记 `arrival005` 评测夹具（local `goal_tolerance_m=0.005`，与 BT `WaitArrival=0.05` 对齐）在最新代际做最终复评并入 R5”；本卡仅登记口径，未冒充已复评，后续单独执行。
- **机器人能力表**：用户确认延后填写；当前口头默认基线为可爬 **≤13 cm 楼梯**、**≤30° 坡**。该口径不写入 `data/console/capability/trials.jsonl`，不作为 `tested` 能力证据，也不改变 `test_bt_config` 既有基线红。
- **Console / R4 本机项**：本轮完成 Console 重启与 FAR+SCAN 低项；R4-03 F/G/H 等本地残余与 Console 多角色算法组合另排后续切片，不冒充已完成。

## 4. 测试、门禁与边界

- 目标/回归测试与文档门禁见证据清单；独立 L1 复核后归档报告。
- 真机/ARM **NOT_RUN**；R5-01 正式出口仍「未达」；只 commit 不 push；未改 `scan_planner` 上游、冻结阈值/判据或 Safety/OPN-03 边界。

## 5. 证据清单

`README.md`、`t09_targeted_tests.txt`、`t09_prefix_bad.txt`、`t09_bash_n.txt`、`t09_console_unittest.txt`、
`t09_node_mission.txt`、`console_restart.txt`、`far_reeval/`（独立复评输出）、`docs_gates.txt`、L1 复核报告（后置归档）。
