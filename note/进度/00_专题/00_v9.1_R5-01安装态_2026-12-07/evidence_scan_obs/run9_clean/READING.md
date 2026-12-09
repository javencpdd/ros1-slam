# SCAN P4 障碍输入有效性 · 干净代际复跑（run9，2026-12-10）

> 最新更新时间：2026-12-10。任务 `T-20261208-07`（解阻复跑）。只跑证据、不改判据/阈值/世界件。
> 本跑为**安装态**链：`SCAN_WS_SETUP=<代际>/install/setup.bash`，默认 devel 行为未动。

## 0. 解阻依据与代际

- 原阻塞「同窗 LIO 公里级发散」已解除：干净代际 3+3（`evidence_baseline_clean/`，`lio_gt_delta`
  0.049–0.120 m、飞点 0.01%）与最终代际 3/3（`evidence_final_baseline_guard/`）。
- 本跑代际：`8139fc4786570d10d4efddb5f9503113b844ad903e1ef8b68efd0cc72e52eb3b`
  （identity `39cb9f21…`；含 launch 外参修复与节点侧外参校验，矩阵 §27）。
  选最终代际而非中间代际 05314210…，因它是 T-20261210-03 指定的 SCAN P4 前置基线（§27）。
- 链内 LIO 回执：`mapping.log` 有 `[extrinsic] T(3)=[0, 0, 0] R(9)=[1, 0, 0, 0, 1, 0, 0, 0, 1]`、
  `Using C16 Lidar`——本窗的位姿源是新代码 + 列表外参。
- 旧失败轮 run3–run8 原件保留（`evidence_scan_obs/run3_diag…run8_diag/`），未改动。

## 1. 三层读数（同一点位，注入 `obs_5 → (-1.745, 1.006)`，z=0.4）

| 层 | 读数 | 说明 |
| --- | --- | --- |
| **raw**（`/rslidar_points`，按 odom 变换到世界） | **50** | >0，传感器当帧看见注入箱 |
| **cloud**（`/cloud_registered`，诊断层） | **0** | 见 §2 说明；代码注明「分层诊断（不改判定）」 |
| **occ**（`/grid_map/occupancy`，判据层） | **134**（≥20） | 「障碍被看见」判据成立 |
| 注入回读 | `landed_pose=(-1.745, 1.006, 0.4)`、`land_dev=0.0` | 注入确已落地（不是「箱子没挪」） |

## 2. cloud=0 的成因（诊断层，非判据）

- `p4_replan.py` 的 cloud 层把 `/cloud_registered` 的原始 `x,y` 与注入点直接比距离（`SEE_RADIUS=0.55`），
  并要求 `z∈[-0.05,0.95]`；该云是 faster_lio **降采样后**的注册云（每帧数百点，`camera_init` 系），
  单帧内落在 0.55 m 半径内的点常为 0–1 个。该层是**诊断**（源码注「分层诊断（不改判定）」），
  raw（全分辨率 50 点）与 occ（累积图 134 点）已从两端证明注入链路成立。
- 本跑**不以 cloud=0 判失败**（不改判定），但如实记录：若按「raw>0→cloud>0→occ≥20」逐字要求，
  cloud 层未过；是否把该诊断层计入解阻门槛由主理人裁定。

## 3. 判定（原判据，未改阈值）

`P4 重规划结论 = PASS`：障碍被看见（134 点）⇒ 扰动后轨迹离箱心最近 **0.76 m ≥ 0.40 m**（避让在位）
⇒ 未撞（物理最近 0.75 m）⇒ **到达偏差 0.129 m ≤ 0.35 m**；两列并报 avoid@0.40=0.76／breach@0.10=0.00；
还原 `restored=True`（`delta_m=0.0`、`tol_m=0.02`、`qdelta=0.0`）。
FSM：transitions=290，replan_by_source={FSM 245, SAFETY 2, TRIG 2}，emergency_stops=2（SAFETY）。

> 口径注记（L1 N2）：判据行「breach@0.10=0.00」打印的是 **2D** 最近距（`min_dist_to_any_occ_2d=0.002`），
> 而 breach 门判用 **3D** 距（`min_dist_to_any_occ_3d=0.176≥0.10`）；2D/3D 差异为既有设计（`e60f9121`，2026-11-12），
> 本窗未改阈值。另 L1 N1：到达偏差 `dist_end=0.133`（p4.json）与判据行 0.129 为同一循环两次现取，均 ≤0.35。

- 世界件 `m1_world.world` sha 起前＝退后：**是**；样张 `lite3.pcd` sha 起前＝退后：**是**。
- 红线见证（六 unit 快照）：`INVALID-覆盖面快照不符(12 行)`——容器内 systemd 六 unit 面不成立，
  按 harness 规则「本窗不作零触碰声称、不作达成声称」；与 run8 同型，属环境面限制，不影响 P4 判据行。
- 退净：`残留进程: (空=净)`、11313/11312 监听 0。

## 4. 文件

`stdout.log`（harness 全量 stdout）、`harness.log`、`p4.json`/`p4.err`（结论行+机读字段，0 字节 err）、
`scan.log`（含 FSM 迁移）、`fsm_transitions.log`、`mapping.log`（含 `[extrinsic]` 回执）、
`gazebo.log`、`mux.log`、`roscore.log`、`pcd_{before,after}.sha`、`world_{before,after}.sha`、
`wit_{start,end}.txt`、`foxy_{start,end}.txt`、`L1_独立复核报告.md`（独立复核）。

## 5. 边界

- 只跑本窗口；不改 `v_scan_p4.sh`/`p4_replan.py` 判据与阈值（本跑前工作树对这些件无改动）。
- 不复活 T-07 的旧失败结论、不借本跑改写其它 SCAN 面；locloss（T-20261208-12 属）不混算。
- 未改世界件/样张/launch/yaml/代际；只 commit 不 push。