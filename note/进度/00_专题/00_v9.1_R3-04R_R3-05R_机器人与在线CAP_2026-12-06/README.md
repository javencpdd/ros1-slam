# R3-04 完整包验证收口 / R3-05 在线防火墙前置登记（T-20261206-11）

> 基线：`97f41260`（2026-12-06）。性质：验证与前置登记，不改代码/判据/授权面，不启运行窗/在线消费者。
> 依据：用户待办清单第 5 项；施工计划 R3-04/R3-05。

## 1. R3-04 出口逐条结论

| 出口项 | 离线读数 | 结论 |
|---|---|---|
| 机器人档案与能力版本（`tested`/`declared`、只收紧） | capability 6 项 OK（`test_capability.py`：tested 查询、declared 不作值、limits 只收紧、unknown 不许可、非法 profile）；robot profile v1/v2 6 项 OK（`test_robot.py`） | 离线 PASS |
| 候选步态≠许可≠实际模式 / 门值重算 | gait gates 7 项 OK（含 declared 字节基线、空集拒绝、模板回退、契约重算、反向控制）；gait decision 7 项 OK（迟滞、越界拒绝、单次切换）；`safety.gait_pure` catalog 套件 PASS；wiring 10 项 OK | 纯策略/接线离线 PASS |
| 假反馈/错型号/超时/失联负控 | safety 直跑 201 项 OK（此前 R3-02-R 证据，含 watchdog/authorization/guards/stop）；M20 拒绝：`test_app_execute_rejects_before_effects` 1 项 OK（`E_EXEC_BACKEND`/`E_EXEC_ROBOT`） | 离线 PASS |
| 真实模式反馈 | 无运行窗实测；登记入口＝`graph_3d_lite3_bt.yaml`/`mode_localize` 实链，须取读数＝发布/回执的实际 gait mode 与 candidate/permit 对照、hold 与停稳读数（D3） | **未证**，登记运行窗项 |
| 第二型号实证（M20 接入） | `m20` 目标 `supported=false`，execution 明确拒绝；无第二型号适配 | **未销债**：计划原文「未有第二型号实证不销债」保持 |
| 外参/标定与参考点 | 外参 schema v2 施工 `3f29bbaa`（L1 无阻断，代际 `b099dbd1`）；`82af112f` 为其 N1 证据脚本迁出增量（D2 订正）；生产名义值未现场复验 | 引用既有收口，不重复 |
| 仿真专属移动 | 归 R4-01（SIM 侧），不在 R3-04 | 无动作 |

## 2. R3-05 在线防火墙前置登记

- **阻塞**：在线通行评估/防火墙的消费者、部署形态、真实地形源与条件能力来源属 OPN-03/原权限裁决面，
  当前**未获授权**。按计划「在线仍禁止」，本卡不新建在线消费者、不接总线、不改判据。
- **已具备**：离线公共通行评估纯库已由 R3-05A（`199b8b00`，独立 L1 PASS，报告 `e6b073e0`）收口，
  12 项夹具测试；结果恒 `grants_motion:false`，CAP05 完整 Route 门禁不变。
- **退出条件**：OPN-03 裁定签发后另立在线切片，核输入/输出/消费者/部署形态与制动边界。离线套件
  `traversability.public` 已由 R3-05A 激活（12 项夹具，`catalog.py:313`，D1 订正）；在线消费者仍不存在。

## 3. 复跑清单

| 命令（摘要） | 读数 | 日志 |
|---|---|---|
| `PYTHONPATH=navigation/robots/capability python3 test_capability.py` | 6 OK | `r304r_capability.log` |
| `PYTHONPATH=navigation/robots/gait python3 test_gait_gates.py` | 7 OK | `r304r_gait_gates.log` |
| 同上 `test_gait_decision.py` | 7 OK | `r304r_gait_decision.log` |
| `verification run safety --only safety.gait_pure` | 1 套件 PASS | `r304r_gait_pure_catalog.log` |
| `test_robot`（interfaces+nav_platform/src+tests） | 6 OK | `r304r_robot_profile.log` |
| `test_gait_guard_wiring`（+robots/gait） | 10 OK | `r304r_gait_wiring.log` |
| `test_execution.ExecutionTests.test_app_execute_rejects_before_effects`（+nav_maps） | 1 OK（含 M20 拒绝） | `r304r_m20_reject.log` |

## 4. 作用域

- 仅本证据目录；未改产品代码/判据/构建；未启在线消费者或运行窗；R3-05 保持 OPN-03 阻塞。

## 5. 索引

- 本目录 `index.sha256`：自索引（排除自身），干净检出 `sha256sum -c`。

## 6. 独立 L1 复核

- 复核单元 `l1-r304r-r1`，session `cf54234e-72fd-51ac-a71d-872de0d48a4f`；被审提交
  `1698640b57420dc840ed27518655cd2ffec6604e`；报告 `L1_独立复核报告_1698640b.md`（本轮收口提交入库）。
- 总评：PASS（0 阻断，D1–D3）。七项命令 7/7 复算一致（6/7/7/套件 PASS/6/10/1）；R3-04 出口逐条有
  读数或未证/债登记；R3-05 阻塞与离线 CAP 引用实物一致；索引 8/8 干净检出。
- 接受 D1–D3：D1 已订正 `traversability.public` 已激活（非「未建」）；D2 外参收口提交改为
  `3f29bbaa`＋`82af112f` 增量；D3 真实模式反馈运行窗补入口与须取读数。
