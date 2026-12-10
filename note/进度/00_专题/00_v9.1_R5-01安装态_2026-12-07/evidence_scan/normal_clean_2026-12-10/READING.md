# SCAN 正常工况 · 最终干净代际复跑（2026-12-10）

> 最新更新时间：2026-12-10。任务 `T-20261210-08`。只跑证据：不改阈值/判据/场景/world/生产配置；
> 旧 FAIL 原件（`../normal/`）保留不改。

## 0. 结论

**SCAN 正常工况 PASS**（原判据）：BT 编排经 SCAN 规划/跟踪完成到达。
旧 FAIL（`dist_end_m=3872.659`、重规划段漂移）**不再成立**——本轮差异见 §3。

## 1. 代际与入口

- 代际：`8139fc4786570d10d4efddb5f9503113b844ad903e1ef8b68efd0cc72e52eb3b`
  （identity `39cb9f21…`，`identity.sha256`；含 launch 外参修复与节点侧外参校验）。
- 入口：现行 `v_scan_bt.sh` 安装态路径 `SCAN_WS_SETUP=<gen>/install/setup.bash`
  （默认 spawn/world，未传任何额外参数；BT 目标同旧轮 `(-0.474, 3.598)`）。
- 环境：本轮显式 `export NAV_INSTALL_PREFIX=<gen>/install`（`m2_gazebo.launch` 用
  `$(optenv NAV_INSTALL_PREFIX)/lib` 覆写 `GAZEBO_PLUGIN_PATH`，容器基础值指旧代际）；
  实测 `gazebo.log` 的 livox csv 来自 `…/8139fc47…/install/share/…`、`c2e0fac6` 命中 **0**；
  `mapping.log` 有 `[extrinsic] T(3)=[0, 0, 0] R(9)=[1, 0, 0, 0, 1, 0, 0, 0, 1]`。
- 链：roscore → m2_gazebo → m2_mapping → 60_safety → 70_scan → scan_bt_nav → bt_scan_probe；
  节点 7/7。

## 2. 原判据读数（本轮）

| 项 | 读数 |
| --- | --- |
| 判定 | `probe.json`：`verdict=PASS`、`reason=outcome=reached`；harness `SCAN-BT 结论 = PASS` |
| 规划输出 | `path_points=120`、`planner_mode=signal`、`ready_s=0.16`；`scan.log` replan 规划块 5 段（index 0–4；index 0 为首次规划，FSM 实际重规划 4 次），`final_plan_success=1` 5/5 成立 |
| 到达 | `arrived=true`、`outcome=reached`、`outcome_seq=1`；SCAN 到达监视器 `arrived: dist=0.089 m held <= 0.20 m for 1.12 s` |
| 漂移/侧偏 | `dist_end_m=0.072 m`（旧 3872.659）；replan 起点 5 段沿走廊单调推进：`(-0.001,0.000)` → `(-0.086,0.683)` → `(-0.277,1.37)` → `(-0.465,2.01)` → `(-0.505,2.66)`，z 由 -0.002 小幅下行至 -0.129 m；index 1 段局部目标 `(-0.915,4.06)` 为 `planning_horizon=3.5` 视界截断（距该段起点约 3.48 m），index 2–4 段目标均为 `(-0.474,3.6)`——**无旧轮式重规划段漂移** |
| 完成状态 | `reached_s=31.29`；events：`arrival_reset` → `arrival_start` → `path_ready` → `dwell(reached)` |
| 诊断 | `fsm_transitions.log`（32 行，诊断不入判定）、`scan.log`/`bt.log`/`mapping.log`/`gazebo.log`/`mux.log` 原始日志已归档 |
| 退净 | `残留进程: (空=净)`、`11313 监听: 0`（`harness.log` 尾部） |

## 3. 与旧 FAIL 的差别（旧 = `../normal/`，代际 `10644a56…`）

| 项 | 旧（12-07，FAIL） | 本轮（12-10，PASS） |
| --- | --- | --- |
| verdict / outcome | FAIL / `failed` | **PASS / `reached`** |
| `dist_end_m` | 3872.659 | **0.072** |
| `arrived` | false | **true** |
| `reached_s` | 176.4 | **31.29** |
| replan 段起点 | 漂移：`(1.43,-2.64,-0.531)` 等 | 沿走廊推进：`(0,0)→(-0.086,0.683)→(-0.277,1.37)` |
| 旧结论 | “既有 SCAN 执行/里程计发散缺口，与 I-3 正常工况 odom 发散同类” | 该缺口在最终干净代际上**未复现** |

差异来源（证据面，不作因果外推）：**旧轮**（代际 `10644a56…`）的位姿源 LIO 处于**未定义外参**（矩阵 §0）；
**本轮**代际已实载列表外参并有 `[extrinsic] T(3)/R(9)` 回执（含 launch 外参修复与节点侧校验，§27 / note/04 第十例外）。本轮只陈述读数变化，不宣称
「因 LIO 修复所以 SCAN 必然通过」——按卡面要求，PASS 即写 PASS 与差别，FAIL 亦按原文落 FAIL。

## 4. 边界

- 未改阈值/判据/场景/world/生产配置；`v_scan_bt.sh`/`bt_scan_probe.py` 未改；
  仅运行期环境变量（`SCAN_WS_SETUP`/`NAV_INSTALL_PREFIX`/`GAZEBO_PLUGIN_PATH`/`SCAN_BT_RUN`）。
- 旧 `evidence_scan/normal/`（FAIL）原件保留，历史读数不改。
- 仿真结果不构成真机许可；本轮为安装态单次复跑。

## 5. 文件

`probe.json`、`harness.log`、`stdout.log`、`scan.log`、`bt.log`、`mapping.log`、`gazebo.log`、
`mux.log`、`speed_cap.log`、`roscore.log`、`fsm_transitions.log`、`probe.err`、`identity.sha256`、
`L1_独立复核报告.md`。
