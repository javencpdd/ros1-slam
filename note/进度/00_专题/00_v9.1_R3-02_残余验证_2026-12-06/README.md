# R3-02 残余验证与处置登记（T-20261206-08）

> 基线：`54edb598`（2026-12-06）。性质：**验证与登记**，不改产品代码/判据，不启 Gazebo/真机/运行窗。
> 依据：用户待办清单第 3 项；`note/进度/00_专题/00_v9.1_R3-02_迁移切片_2026-12-05.md` §剩余义务。

## 1. 四项处置结论

| 项 | 离线可证读数 | 处置结论 |
|---|---|---|
| WaypointStream 前向/到达/取消 | `test_reference_consumer` 21 项 OK（类型/同 XY 跨层/seq 单调/stale 拒绝）；`test_far_node` 23 项 OK（含 WaypointStream 发布契约）；`local.dynamic` 35 项 OK；取消策略 `test_path_goal_cancel`+`test_cancel_policy` 含于 21 项 stop 组 OK | **契约与消费面离线 PASS**；「3D 任务实跑中流的前向推进与到达」属运行窗项，登记见 §3 |
| 三条停止路径 | supervisor hold 纯策略：safety 直跑 201 项 OK（watchdog/authorization/guards，含 revoke→hold、不复活）；取消停稳：`test_path_goal_cancel`/`test_cancel_policy` OK；换步态前停稳：`test_gait_switch` 含于 21 项 stop 组 OK（`local.dynamic` 35 OK） | **纯策略/契约离线 PASS**；运行窗的三条停止读数（hold/取消/换步态）登记见 §3 |
| 0.15 m 正式到达 | 离线仅有支撑 z 容差测试（`test_local_native_tolerance`，非到达判据）；无端到端到达证据 | **未证**：正式到达须在 3D 任务运行窗取证；第一层历史终点 0.298/0.326 m 仍超 0.15 m，不宣称达成 |
| FAR 跨层口径 | 行为面：`test_far_node` 同 XY z 差 3.0「不得到达」23 项 OK；`test_obstacles` 上下层不压平 16 项 OK；`test_local_native.test_same_xy_two_layers_remain_distinct` 于 `local.native` PASS | **行为测试 PASS；验收口径仍待裁**（见 R3-02 迁移切片 §剩余义务，原口径不变），未按 PASS 记账 |

## 2. 独立复跑清单

| 命令 | 读数 | 日志 |
|---|---|---|
| `PYTHONPATH=navigation/verification python3 -B -m verification run local_planning` | 4 PASS（local.native/contracts/dynamic/trajectory_validation）＋2 known-red 保留（execution_known_red、pose_mux）；rc=1 为 known-red 口径 | `r302r_local_plan.log` |
| `verification run global_planning` | 5 PASS（route_contract/capability_firewall/offline_capability/far/scene_map）＋support_planner FAIL（见 §4 基础设施债） | `r302r_global_plan.log` |
| `verification run safety` | 12 PASS＋3 FAIL（§4 基础设施债） | `r302r_safety_plan.log` |
| `ws/src/navigation/safety`：`unittest discover -s tests -t .` | 201 项 OK（1 skip） | `r302r_safety_direct.log` |
| `test_far_node`（interfaces+support+far 路径） | 23 项 OK（1 skip） | `r302r_far.log` |
| `test_reference_consumer`（interfaces+geometry+local_native 路径） | 21 项 OK | `r302r_consumer.log` |
| `test_path_goal_cancel`+`test_cancel_policy`+`test_gait_switch`（cwd=local_native；PYTHONPATH 含 interfaces/geometry/local_native、`lite3_tracking` 与其 tests） | 21 项 OK（gait_switch 单跑须带 `lite3_tracking` 包根路径，D1） | `r302r_stop_group.log` |
| `test_obstacles`（interfaces+nav_platform/src+support+trajectory_validation） | 16 项 OK | `r302r_support_obstacles.log` |
| `test_route_contract` | 9 项 OK | `r302r_route_contract.log` |
| `verification run local_planning --only local.dynamic --verbose` | 35 项 OK | `r302r_dynamic.log` |

## 3. 运行窗登记（未证项）

按 STD-05，下列项须在登记运行窗后取证；本卡不启窗、不记 PASS：

| 项 | 入口 | 须取读数 |
|---|---|---|
| WaypointStream 前向推进与到达 | 3D 任务链（`graphs/graph_3d_real.yaml` / `graph_3d_lite3_bt.yaml` 的 FAR 流→local 消费） | 流 seq 推进、实际反馈归属、到达判定与任务终态 |
| 三条停止路径 | supervisor hold（`/lite3/supervisor/hold`）、任务取消、换步态前停稳 | 三路径各自的停止请求/ACK/实际停稳读数（独立分证，不互代） |
| 0.15 m 正式到达 | 正式任务链（BT/runner） | 到达时刻实测距离 ≤0.15 m 与停稳读数 |

## 4. 基础设施债（既有，非本卡引入）

- `verification` catalog 的 `safety.velocity_limit` cwd 仍指 `ws/src/navigation/safety`（测试已在 `tests/` 子目录）；
  `safety.framework` 的 PYTHONPATH 缺 `navigation_interfaces`，`safety.gates` 另需 `nav_platform/src`；
  `global.support_planner` 缺 `trajectory_validation` ⇒ 套件级 FAIL。直跑对应测试均 OK（§2），登记待
  verification 切片修复（D3）。
- `local.pose_mux`/`local.execution_known_red` 为在册 known-red（基线 `b04bb072` 同值），本轮
  `local.execution_known_red` 为 0F/3E（原登记 6F/3E），未新增红（D4）。

## 5. 作用域

- 仅本证据目录；未改代码/判据/构建；未启运行窗。FAR 跨层口径与 0.15 m 结论保持待裁/未证。

## 6. 索引

- 本目录 `index.sha256`：自索引（排除自身），干净检出 `sha256sum -c`。

## 7. 独立 L1 复核

- 复核单元 `l1-r302r-r1`，session `6a14c481-0f08-5eb1-a740-49b8c24e0fb4`；被审提交
  `421295163371db68530c9a72440269932b41cf4e`；报告 `L1_独立复核报告_42129516.md`（本轮收口提交入库）。
- 总评：PASS（0 阻断，D1–D4）。三张计划 JSON 与直跑 201/23/21/21/16/9/35 项独立复算成立；
  四项结论齐备（0.15 m 未证、FAR 行为与口径分栏）；catalog 三债与 known-red 均为基线既有；
  索引 11/11 干净检出。
- 接受 D1–D4：D1 直跑 cwd/PYTHONPATH 已补注（§2 表）；D2 「计划行 E」引用已改为迁移切片
  剩余义务；D3 gates 债根因补 `nav_platform/src`；D4 known-red 措辞订正为 0F/3E vs 原 6F/3E。
