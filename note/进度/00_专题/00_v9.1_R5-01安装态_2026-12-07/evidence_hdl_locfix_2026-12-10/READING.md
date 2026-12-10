# HDL 仿真定位初值/地图对齐诊断与 /tmp 单变量修复（T-20261210-15，2026-12-10）

> 最新更新时间：2026-12-10。**预锁定门未过 ⇒ 不宣称修复完成**（卡面规则）；按「需改生产即停手」条款，
> 本卡交：根因证据 + 单变量矩阵 + 全链表征 + 生产侧推荐方案，等主理人另裁。
> 不碰生产 launch/yaml/world/map/源码/判据/阈值/gate/代际；未重采 lite3.pcd；GT 只作评估真值。

## 0. 结论

1. **发散根因＝IMU 预测路径**：`use_imu:=true`（生产默认）place 后指数发散（基线探针 20 s 内
   6.7 m → 568 m）；`invert_imu_acc/gyro` 两个符号变体经 **/tmp 显式透传**（param dump 实载 `invert_acc/gyro: True`）后仍发散（597.8/26.6 m，E2b/E3b；首跑 E2/E3 因 mode_sim_hdl 不透传该参数而实为 `use_imu=true` 重复，已按 L1 N1 作废并重跑）；`use_imu:=false`
   可消除指数发散（稳定跟踪）。中继 m2_cmd_relay 只旋转 acc/gyro 向量、不旋转姿态四元数，
   且其 2026-11-27 注释已记录同型单变量（`use_imu=false` PASS / `true` 30 s 337 m）——本轮复现
   **说明该适配不足以修复仿真域 IMU 路径**。
2. **即便 `use_imu:=false`，NDT 配准在「真实 lite3.pcd vs 合成场地」上弱约束/滑动**：place 残差
   不可重复达标——20 s 窗口 0.22 m、6 s 窗口 2.69 m、全链三例 **7.367/7.370/7.367 m**（映射平移
   5.2/2.45 后，仍全 >0.15）；est 可从重置点滑到 (7.06,0.51)。NDT 改细（1.5/1.0）劣化或冻结
   （1.0 完全不修正，偏 0.5 m 注入后原地不动＝配准退化），NDT 2.0（生产值）最优。
3. **工具侧两个独立缺陷已修（默认零行为变化）**：
   ① `p4_nav_hdl.sh` 在 `HDL_INSTALL=1` 时仍按「残留」清 `^/hdl_|^/globalmap`——把**外部持有**的
   安装态 HDL 链 nodelet 卸载（probe_cases 实测 10:53:29–30 两 nodelet 退出，首例后链即死；
   这也是 rerun2/3 中 obstacle/cancel place 恒 9.999 哨兵的原因）。
   ② place 评测缺「世界→map 既定映射」口径：新增 `est_gt_ab_probe --gt-shift-x/y`（默认 0）与
   `p4_regression` 的 `PLACE_GT_SHIFT_X/Y` 透传（默认 0）。
   修复后（probe_cases2）三例 **readiness PASS ×3（window 25/25/24，nodes=9 topics=5）**，链全程存活
   （cancel 探针 `hdl_alive=true`），三工况**全部脱离「定位未收敛」ABORT**：nav **FAIL**（行为：
   est 18.4、无非零运动、BT 未 reached）、obstacle **FAIL**（离线 A/A2/B/C/D 5/5 PASS；在线 FAIL：
   `moving_before_spawn=false`、`max_travel=0`）、cancel **PASS**（ack `1:cancelled`、sim 零速
   11.86 s、5 s 位移 0.017 m、after_v 0、replay PASS）。
4. **预锁定门判定**：place ≤0.15 m ×3 **FAIL**（7.37×3/2.69/0.22 全部超限且不可重复）；
   readiness ≥5 ×3 **PASS**（单次全链）；「不再因定位未收敛 ABORT」**PASS**；`/hdl_odom` 存活
   **PASS**（echo -n1 真位姿、stdbuf hz 10.2–10.3 Hz；旧 `timeout+hz|grep` 假阴性再次旁证）。
   ⇒ 修复未完成，卡面规则不许宣称修复。

## 1. 基线复现（生产链，8139fc47…/identity 39cb9f21…）

- `/hdl_odom` 存活：`rostopic echo -n1` 4 s 内成功；`stdbuf -oL rostopic hz` 10.32/10.23 Hz。
- `/initialpose`（5.2,2.45）已收（链日志 `initial pose received!!`）。
- 探针（20 s 窗）时间线：sim 7–13 s 约 4–12 m，sim 14 s 起 12.8→23→35→52→75→105→141→186→237
  →295→361→435→516→569 m（指数发散）；官方 place 读数 21.158 m（限 0.15）。
- 文件：`baseline_*.log/json/stdout`、`ev_nav/`。

## 2. 单变量矩阵（每次只改一个变量，全部 /tmp 或 launch 参数注入）

| # | 变量 | place/探针读数（映射平移 5.2/2.45 后） | 判定 |
| --- | --- | --- | --- |
| E0 | 生产默认（use_imu=true） | 指数发散至 568 m（20 s 窗） | 发散 |
| E1 | use_imu=false（20 s 窗） | 稳定，est≈(4.98,2.49)、残差 **0.22 m**（首见值） | 稳定但残差>0.15 |
| E2（首跑，**作废**） | invert_imu_acc=true 经 mode_sim_hdl 命令行 | 参数未透传（实为 use_imu=true 重复） | L1 N1：无效实验 |
| E2b | invert_imu_acc=true（/tmp 副本显式透传，实载 True） | init 8.6 → 598 m 发散 | 无效 |
| E3（首跑，**作废**） | invert_imu_gyro=true 经 mode_sim_hdl 命令行 | 参数未透传（实为重复） | L1 N1：无效实验 |
| E3b | invert_imu_gyro=true（/tmp 副本显式透传，实载 True） | 短暂回落 1.7 m 后发散至 26.6 m 平台 | 无效 |
| E4 | NDT 1.0 **+ noimu**（init=5.2/2.45；双变量：NDT 与 IMU 相对生产基线，结论限定在 noimu 背景） | 恒 0.0（est 冻结在初值） | 配准退化 |
| E5 | NDT 1.0 **+ noimu** 偏置正控（init=4.7/2.0） | 恒 0.6727（原地不动，不回真值） | **冻结实锤** |
| E6 | 生产 NDT2 **+ noimu** 偏置正控（init=4.7/2.0） | 滑到 (6.02,−0.01)，误差 2.59 | 初值敏感/多盆地 |
| E7 | NDT 1.5 **+ noimu** | 收敛 (3.96,4.24)，误差 2.36 | 劣化 |
| E8 | noimu + **6 s 窗复现**（同 place 窗） | est 滑到 (7.06,0.51)，中位 **2.69 m** | 不可重复达标 |

文件：`exp_*_driver.log / *_ab.json / *_hdlchain.log`（各跑链日志同目录）。

## 2a. L1 首轮订正（2026-12-10）

- **N1（blocking，已闭合）**：E2/E3 首跑把 `invert_imu_acc/gyro` 传给 `mode_sim_hdl.launch`，而该 launch
  **不透传**这两个 arg（只透传 use_imu），两跑实为 `use_imu=true` 重复。改用 /tmp 副本在 include 块显式
  传参并 param dump 实载 True 后重跑（E2b/E3b，仍发散）；首跑读数保留但标作废。
- **N2（非阻断，已标注）**：E4/E5/E6/E7 是在 `use_imu=false` 背景上改 NDT（相对生产基线为双变量），
  结论已限定为「noimu 背景下 NDT 改细劣化/冻结」，不外推为 NDT 单变量结论。

## 3. 全链表征（P4 三工况）

- `probe_cases/`（修复前）：nav place 7.39 后，`p4_nav_hdl` 清理把外部 HDL nodelet 卸载
  （roslaunch 日志 10:53:29–30 `process has finished cleanly`），obstacle/cancel 无 `/hdl_odom`
  ⇒ place 9.999 哨兵、readiness 必红。
- `probe_cases2/`（修复后）：链全程存活；三例 readiness **PASS**（`/v8/local/pose` window
  25/25/24 ≥5）；place 7.367/7.370/7.367；机器判定 nav **FAIL**、obstacle **FAIL**
  （离线 5/5 PASS、在线 FAIL）、cancel **PASS**——**无定位前置 INVALID/ABORT**。
- 退净：`four ports: none`、`no ros/gazebo procs`（两轮 `teardown.txt`）。

## 4. 工具侧改动（scripts/verify，默认零行为变化）

| 文件 | 改动 | 默认行为 |
| --- | --- | --- |
| `est_gt_ab_probe.py` | 新增 `--gt-shift-x/--gt-shift-y`（GT 平移进 map 系，仅评估）；输出加 `gt_shift` | 0/0，旧读数不变 |
| `p4_regression.sh` | place 调探针透传 `PLACE_GT_SHIFT_X/Y` | 未设=0，旧行为不变 |
| `p4_nav_hdl.sh` | `HDL_INSTALL=1` 时**跳过** HDL 栈「残留」清理（外部链） | 非 install 路径不变 |

## 5. 推荐（需主理人另裁；本卡不施工生产）

1. **A1（生产，二选一）**：a) 修复仿真 IMU 语义链（中继只旋向量未旋姿态；需按 Gazebo IMU 帧约定
   重定名/重投影，或让 HDL 侧显式忽略姿态）；b) 若短期不修 IMU，则把仿真域 HDL 链的
   `use_imu:=false` 固化为生产默认（改 launch，属生产，需另卡授权）。单就发散而言 b) 可立即消除
   指数发散（本轮 E1 证据）。
2. **A2（生产，地图/对齐）**：即使无 IMU，place 残差 0.22–7.37 m 且滑动——真实 `lite3.pcd` 对
   合成场地弱约束。选项：生成仿真域地图（本轮禁止重采/改图）、或校准 pcd↔世界对齐并在评测
   口径固化映射（本卡已提供 `--gt-shift` 工具，默认 0）、或对 HDL 仿真域的 place 判据另立口径
   （判据变更需裁定）。
3. **工具（建议直接采用）**：`HDL_INSTALL=1` 不清外部 HDL 链；place 评测映射参数保留默认 0。
4. **B 卡（T-20261210-16）**：继续 blocked_by 本卡、待令施工；本轮已证 readiness/行为链在链存活时
   可跑通（cancel PASS），B 的 locloss 接线可直接受益。

## 6. 边界

- 未改生产 launch/yaml/world/map/源码/判据/阈值/gate/代际；未重采 lite3.pcd；GT 仅评估、不注入定位。
- 预锁定门未过，不写「修复完成」；本卡不改变 R5-01 出口判定（仍「未达」）。
- 驱动/实验工件在容器 /tmp（`hdlfix_baseline.sh`/`hdlfix_exp.sh`/`hdlfix_gate.sh`），命令见各
  `*_driver.log` 首行；`note/` 只存日志与读数。

## 7. 目录

```
baseline_*                    基线（链/探针/nav 用例/退净）
exp_useimu_false_*            单变量 E1
exp_inv_acc_* / exp_inv_gyro_*   E2/E3 首跑（作废：参数未透传）
exp2_inv_acc_* / exp2_inv_gyro_*  E2b/E3b（/tmp 显式透传，实载确认）
exp_ndt1_* / exp_ndt1_off_*    E4/E5（NDT1.0 冻结与偏置正控）
exp_prod_off_*                 E6（NDT2 偏置正控）
exp_ndt15_*                    E7
exp_place6_*                   E8（6 s 窗复现）
probe_cases/                   修复前三工况（暴露外部链被清缺陷）
probe_cases2/                  修复后三工况（readiness PASS ×3；nav FAIL/obstacle FAIL/cancel PASS）
L1_独立复核报告_round1_FAIL.md  首轮 L1（N1 blocking；本文件已按 N1 订正）
```