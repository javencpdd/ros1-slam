# L1 独立复核报告 · T-20261221-01（第 2 轮 · 算法角色目录与 SCAN 全场景接入）

> 复核日期：2026-12-21 CST。复核者：独立 L1 reviewer（agent，独立上下文，未沿用施工方结论；第 2 轮复核）。
> 方式：只读复核（git 只读命令、文件读取、公开单测与定向复跑）；除本报告外未改动任何源码/证据，
> 未 add/commit/push，未启动容器/Gazebo/长进程，未触碰真机/ARM。
> 被审提交：round1 `91ffaea69f7f85ce9acabfd1860e969fc3c91ca4`（feat）＋ fix `52c6e929ca0c0ba8013b55ca17d551dd0a39ac35`（HEAD，fix）。
> 任务卡：`.ai/tasks/T-20261221-01.md`；round1 FAIL 报告：`evidence/attempts/L1_round1_FAIL_91ffaea6.md`。

## 0. 结论

- 结论：**FAIL**（blocker 1，非阻断项若干）。
- 阻断项：
  - **B1（新增发现，未修复）** `navigation/platform/nav_platform/framework/tests/test_framework.py:486`
    `FrameworkTests::test_cli_check_and_plan` 仍断言 `payload['launch']['real'] == 44`，实测 `45 != 44`，断言失败。
    原因是本卡新增真实装配组件 `nav.fw.scan_local`（real 44→45），同文件 `test_launch_specs_and_index_counts`（:276-278）
    已同步改为 `(55, 45, 10)`，`test_cli_check_and_plan`（:486）漏改。归档证据 `evidence/tests/platform.txt`
    只跑了 13 项子集（`test_manifest_v3.py` 9 + `test_scan_local_role.py` 3 + `test_launch_specs_and_index_counts` 1），
    未覆盖该失败用例；HEAD 上完整跑 `test_framework.py` 为 **1 failed, 42 passed**，仓库测试在提交处为红。
    修复：同步 :486 断言为 45 并补注记，重跑整个 `test_framework.py`（应 43 passed），更新 `evidence/tests/platform.txt`。
- round1 两项阻断均已确认修复：
  - **round1 B1（取消锁存）→ 已修复 PASS**（见 §2-2）。
  - **round1 B2（validation 判据 P8 登记与 README 矛盾）→ 已修复 PASS**（见 §2-3）。

## 1. 复核范围（读过的文件/差异）

- 任务卡 `.ai/tasks/T-20261221-01.md`（含 P8 补充与作用域）、round1 FAIL 报告、证据 README、P8 补丁稿
  `note/计划书v9.1/26_T-20261221-01_楼梯snap场景校验补丁稿.md`、`note/00_README.md` 尾部 P8 登记段。
- 提交差异：`git show --stat 91ffaea6`、`git show --stat 52c6e929`、`git diff 91ffaea6 52c6e929 -- note/`、
  `git diff 6ae901bd HEAD -- …/test_framework.py`；52c6e929 非 note 改动仅 4 个文件（均在作用域内）：
  `scan_local_bridge.py`、`bt_scan_probe.py`、`test_scan_local_bridge.py`、`v_scan_bt.sh`；console/nav_platform 在 52c6e929 未改。
- 关键代码：`scan_local_bridge.py`（全文）、`test_scan_local_bridge.py`、`manifest_scan_local.json`、
  `scan_local_graph.launch`、`test_scan_local_role.py`、`two_floor_nav/graphs/navigation_bt.yaml`、
  对照 `local_native/path_goal_node.py`（取消/末点刷新语义）、`test_framework.py`（含 :486 失败点）。
- 证据：`evidence/matrix/{r1,r2}/{support,pct}_{local_native,scan_planner}/{result.json,result.app.json,result.preflight.log,rc.txt}`、
  `matrix/matrix.log`、`matrix/r1_rerun.log`、`matrix/post_b1_rerun.log`、`attempts/r{1,2}_*_pre_b1/`、
  `scan_nav/{flat,ramp}/run/{probe.json,harness.log,stack.log,fsm_transitions.log}`、
  `far_scan/run/probe.json`、`evidence/build_x86_sim.log`、`evidence/tests/*.txt`。
- 门禁/环境：`scripts/ops/verify_design_baseline.py`、`docker/.env` 的 `NAV_INSTALL_PREFIX`、`git status --porcelain`。

## 2. 逐项复核

| # | 检查项 | 结论 | 读数与说明 |
|---|---|---|---|
| 1 | 统一角色目录 / 适配器 fail-closed / 无假选项 / 全角色可选 | PASS（承 round1，含 O-1） | 52c6e929 未改 console/nav_platform 角色目录与适配矩阵代码；`test_tasks.py` / `test_console_tasks_api.py` / `test_scenarios_api.py` 独立复跑 **19 passed**（与 `evidence/tests/console.txt` 一致）；场景不支持组合仍由 preflight 明确拒绝，p4_hdl/p4_hdl_suite 不伪造 scan_planner |
| 2 | round1 B1：`scan_local_bridge` 取消锁存与 lifecycle | PASS | `command_velocity(..., cancelled=False)` 在 `arrived/cancelled/not localization_ok` 任一成立时返回 (0,0)；`state['cancelled']` 仅在 `on_cancel` 置 True、仅在 `on_goal`（新目标）复位；`on_cancel` 立即发布零速 `TwistStamped`/`Twist` + `cancel_ack` + status(`stop/reason=cancel`)；`on_scan_cmd` 在 cancelled 态逐拍零速并输出 `stop=true, reason=cancel`；`on_arrived` 保持到达零速。桥与 launch 均无 `/cmd_vel` 发布（仍只写 `/nav/local/cmd_vel_3d` 与 `/cmd_vel_raw`）。取消后控制器持续发 `scan_local/cmd_vel` 只会被逐拍归零；真机图 `/nav/local/goal` 唯一写者 `path_goal3d` 的 `on_cancel`（`path_goal_node.py:123-141,419`）在取消后停止重发目标，不会以旧末点清锁存。单测 `test_command_velocity_fails_closed_without_localization_or_after_arrival` 增补 `cancelled=True → (0,0)` 断言，`test_scan_local_bridge.py` 独立复跑 **5 passed**。未发现仍可在取消后恢复运动命令的桥内路径（其余残余见 O-2/O-3） |
| 3 | round1 B2：P8 补丁稿 / 登记 / README §5 / 基线 | PASS | `note/计划书v9.1/26_T-20261221-01_楼梯snap场景校验补丁稿.md` 已新增，含级别（场景级观察校验，非正式门禁）、变更（水平门 `.8dt+.08` 不动，垂直/配对 `0.8dt+STEP_RISE+0.02`，Z 积分上限 `.35→1.15`）、v9.1 落点、实证原因、笔权（未落册，主理人裁定）；`note/00_README.md` 末尾已追加「P8 计划书补丁登记（2026-12-21，T-20261221-01）」一行并回链补丁稿与证据；README §5 已改正为「属 P8 触发面②」并明确列出改动门值，不再出现「未改门禁值/阈值」矛盾表述；任务卡作用域含 `note/计划书v9.1` 与 `note/00_README.md`；`scripts/ops/verify_design_baseline.py` 复跑 `通过（15 页全文与链接 … / Git 基线摘要）RC=0`；`git diff 91ffaea6 52c6e929 -- note/计划书v9.1/` 仅为新增 1 个补丁稿（无 15 页正文/版本映射改动） |
| 4 | two_floor 8 格 matrix 与 README 表一致性 | PASS（含 O-1/O-4） | 独立解析 8 格：`rc.txt=0`、`result.json ok=true`、`app_rc=0`、`validation_error=null`、`checks` 六项全 true、`local_trajectory.reason=arrived`。README 表头 11 列、8 行数据均 11 格（含到达原因列），逐列对齐；数值与 JSON 逐项吻合（距离 0.127/0.069/0.182/0.052/0.166/0.058/0.169/0.050；终态坐标、max_xy 0.020/0.060/0.021/0.060/0.025/0.074/0.059/0.064、max_z 1.026/1.1/1.029/1.1/1.015/1.1/1.040/1.1）。scan_planner 4 格系 B1 后复跑（`post_b1_rerun.log` 17:59–18:03，preflight `canonical_src_files=3144`，旧结果移入 `attempts/r{1,2}_*_pre_b1` 且为 3143）；local_native 4 格沿用前跑（17:26–17:32，3134–3143），未受 B1 改动面影响。证据日志清单遗漏见 O-1 |
| 5 | scan_nav flat/ramp、far_scan、构建与残余披露 | PASS（含 O-5/O-6） | flat `probe.json` verdict=PASS/outcome=reached/goal(-0.474,3.598)/reached_s=40.56/dist 0.037/arrived=true，rc=0；ramp PASS/goal(1.5,0)/14.97/0.042/true，rc=0；两者 `harness.log`/`stack.log` 均指向代际 `69aedc65…`，FSM 有 `WAIT_TARGET→GEN_NEW_TRAJ→EXEC_TRAJ` 真实迁移。far_scan `probe.json` verdict=FAIL/reason `未通过: bt_reached`、rc=1，README §3 明确不宣称 PASS，与实物一致。`evidence/build_x86_sim.log` 尾部 `build_rc=0`，安装清单含 `manifest_scan_local.json`（:6236）、`scan_local_graph.launch`（:4568）、`scan_local_bridge.py`（:6520/6534）；`docker/.env` 的 `NAV_INSTALL_PREFIX` 指向 `69aedc65…/install`。README §6 已如实披露该构建快照对应 `91ffaea6`、早于 B1 锁存修复，matrix 使用最终源码 overlay（环境侧容器重建无法由 git 复核，非提交物） |
| 6 | 任务卡验收标准与真机边界 | PASS（含 O-3） | 角色目录/适配器 fail-closed、SCAN local 接入 two_floor(`--local scan_planner`)/scan_nav flat+ramp/far_scan 适配（far_scan 实跑 FAIL 如实保留）、全角色可选、真机仅离线装配选择（`test_scan_local_role.py` 只做 `load_graph`+`apply_graph_overrides`+`graph_mod.check(real_robot)`，无硬件/`--execute --real`）、P8 已登记（补丁稿+登记行，未落册属主理人笔权） |
| 7 | 自动化测试与门禁复跑 | **FAIL（B1）** | 独立复跑：console 三文件 **19 passed**；`test_scan_local_bridge.py` **5 passed**；`two_floor_nav/test_scene.py` **18 passed**；platform 13 项子集（`test_manifest_v3.py`+`test_scan_local_role.py`+`test_launch_specs_and_index_counts`）**13 passed**（与 `evidence/tests/platform.txt` 一致）。但完整 `navigation/platform/nav_platform/framework/tests/test_framework.py` 为 **1 failed, 42 passed**：`FrameworkTests::test_cli_check_and_plan` 断言 `payload['launch']['real'] == 44`，实测 45（见 §3 B1）。`scripts/ops/verify_design_baseline.py` RC=0 |
| 8 | 作用域、证据规范、工作区 | PASS | 52c6e929 改动 85 文件：非 note 仅 4 个 scan 文件，全部在任务卡作用域；其余为 `note/00_README.md`、`note/计划书v9.1` 新增稿、`note/进度/00_专题/00_T-20261221-01_算法角色与SCAN接入` 下证据/报告；`.ai/` 改动 0（gitignore）；`note/` 无新增可执行代码副本；`git status --porcelain` 干净；HEAD=`52c6e929…` |

## 3. 阻断项（blocker）

### B1 · 平台框架测试在 HEAD 失败：真实组件/launch 计数断言漏改

- 位置：`navigation/platform/nav_platform/framework/tests/test_framework.py:486`（`FrameworkTests::test_cli_check_and_plan`）。
- 事实：本卡新增真实组件 `nav.fw.scan_local`（`package_index.json` +1、`expected_components.txt` +1、新 launch
  `navigation/robots/bringup/launch/scan_local_graph.launch`），真实组件数由 44 变为 45。`91ffaea6` 只同步了
  `test_launch_specs_and_index_counts`（:276-278 → `(55, 45, 10)`），未同步同文件 :486 的
  `self.assertEqual(payload['launch']['real'], 44)`。
- 复跑读数：
  - `PYTHONPATH=navigation/interfaces:navigation/platform/nav_platform/src:navigation/maps/nav_maps python3 -m pytest -q navigation/platform/nav_platform/framework/tests/test_framework.py`
    → `1 failed, 42 passed`；失败行：`AssertionError: 45 != 44`（`test_framework.py:486`）。
  - 归档 `evidence/tests/platform.txt` 仅 13 项子集（未包含 `test_cli_check_and_plan`），因此「13 passed」虽真实，
    但未反映该文件全量在 HEAD 为红。
- 影响：任务卡验收「补测试、证据与 L1 复核」中自动化测试门禁失真；`platform.txt` 与仓库实际测试状态不一致。
- 要求：将 :486 断言改为 45 并补充「T-20261221-01 新增 nav.fw.scan_local」注记；重跑完整 `test_framework.py`
  （预期 43 passed）并更新 `evidence/tests/platform.txt` 后重新提交 L1 复核。属 1 行断言修正，不涉及功能设计。

## 4. 非阻断项（O）

- **O-1** 证据 README §2「证据目录」只列 `matrix.log`（首轮）与 `matrix/r1_rerun.log`（r1 SCAN 两格定位门控后重跑），
  未提及最终 scan_planner 4 格实际来自 `matrix/post_b1_rerun.log`（17:59–18:03，`canonical_src_files=3144`）；表内 r1/r2
  scan_planner 数值与 `post_b1_rerun.log` 及当前文件一致，而 `r1_rerun.log` 对应的是已移入 `attempts/*_pre_b1` 的旧值。
  建议补一句日志清单与「scan_planner 4 格 B1 后复跑、local_native 4 格沿用前跑」说明。
- **O-2** 单测只验证 `command_velocity(..., cancelled=True)` 归零门，未对 `on_cancel→state['cancelled']` 锁存与
  `on_goal→复位` 的桥状态机做自动化测试（`main()` 依赖 rospy，成本考虑可接受）；锁存正确性本次以代码审读确认。
- **O-3** round1 非阻断项 O-5/O-7/O-8/O-9/O-10 仍适用且未扩大：真机图 `path_goal3d` 末点刷新与到达窗对齐风险、
  manifest 声明的 `map`/`obstacles` 输入桥未订阅、`scan_local_graph.launch` 固定 `is_real_world=false`、
  `on_localization(False)` 不即时发零、桥丢弃 `angular.z/linear.z`。真机执行 NOT_RUN 下维持非阻断，但复工联调前需处理。
- **O-4** `evidence/tests/platform.txt` 为 13 项子集而非 `test_framework.py` 全量；修复 B1 后建议全量留档。
- **O-5** README §6 称 `docker/verify_install.py` rc=0，但 `evidence/build_x86_sim.log` 中未见该验证输出行；
  建议补充留档或删去该读数。
- **O-6** 构建代际 `69aedc65…` 早于 B1 修复（README §6 已披露），安装树内 `scan_local_bridge.py` 尚无取消锁存；
  scan_nav flat/ramp 使用该代际且不经过 `scan_local_bridge`，不受影响；后续需重建/增量构建使安装树与最终提交一致。
- **O-7** 环境侧「更新 `docker/.env` 并重建 slam/sim/sim-viz/rosbridge 四容器」非 git 提交物，仅能确认当前
  `docker/.env` 的 `NAV_INSTALL_PREFIX` 指向 `69aedc65…/install`，容器重建过程未留档。

## 5. 复核读数原件摘要

- HEAD=`52c6e929ca0c0ba8013b55ca17d551dd0a39ac35`；`git status --porcelain` 为空。
- 独立测试：console 19 passed；`test_scan_local_bridge.py` 5 passed；`two_floor_nav/test_scene.py` 18 passed；
  platform 13 项子集 13 passed；`test_framework.py` 全量 **1 failed / 42 passed**（`test_cli_check_and_plan`: 45 != 44）。
- `python3 scripts/ops/verify_design_baseline.py` → 通过，RC=0。
- matrix 8 格：rc=0、ok=true、app_rc=0、validation_error=null、reason=arrived，README 表 11 列逐行对齐且数值与 JSON 一致。
- scan_nav：flat PASS（40.56 s / 0.037 m）、ramp PASS（14.97 s / 0.042 m），代际 `69aedc65…`；far_scan FAIL（bt_reached）如实归档。
- build log：`build_rc=0`，安装树含 `manifest_scan_local.json`、`scan_local_graph.launch`、`scan_local_bridge.py`。
- P8：补丁稿存在且含级别/变更/落点/实证/笔权，`note/00_README.md` 已追加登记行，15 页正式基线未改。
