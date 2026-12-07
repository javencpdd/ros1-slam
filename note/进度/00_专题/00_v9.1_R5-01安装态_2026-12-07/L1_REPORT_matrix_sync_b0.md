# L1 独立复核 · R5-01 矩阵/出口评估同步 T-20/B0/T-07

- 被审提交：`799f274f`（docs(R5-01): 同步 T-20/B0/T-07 判读与阻塞，2026-12-08 05:36:43 +0800）
- 任务卡：`.ai/tasks/T-20261208-22.md`，作用域仅两份文档；基线 `0272a6b1`
- 复核面：git show/diff、两份文档全文、`evidence_lio_turn/`、`evidence_lio_capture/`、
  `evidence_scan_obs/`、faster_lio 源码、probe 脚本、`dev.py docs/lint`
- 只读复核；复核开始时工作区干净，除本报告外未写任何文件

## 逐项核对

1. 变更面 — PASS。`git show --name-status 799f274f` 仅两件 M：
   `R5-01_RESULT_MATRIX.md`、`R5-01_EXIT_ASSESSMENT.md`；无生产代码、判据/阈值、bridge、
   TASKS/HANDOFF/state 改动。diff 内容均为文字判读与证据引用。

2. 矩阵 Stage A/LIO 与 SCAN 障碍行 — PASS。
   - Stage A 行（矩阵:110）已无“(c) LIO 内部”，改为“FAIL（安装接线 PASS；结论降级）”、
     “锚点校正后发散从 turn 起”；“机制未定”见出口评估:28 与 `LIO_CAUSE.md:10`（裁定 §7.1）。
   - T-20/B0 读数齐全（矩阵:124-128、:110）：raw `0/1,782,894`、陀螺差 `1.186°/0.645°`、
     turn 帧 `time` 全 0、C16 `curvature=0`、B0-4 A④ 0.0021 但 `lio_loop=15.8 m`/末端 24.5 m、
     “A④ 单独不足”结论。逐值与证据一致（见第 4 项）。
   - SCAN 障碍行（矩阵:115）：run6/run7 `raw=cloud=map=0`、同窗 LIO 公里级发散、blocked、
     退出要求三层 ≥20；与 `SCAN_OBSTACLE_INSTALL.md:25-39` 及 p4.json 一致（小注见 O1/O2）。
   - §7（矩阵:120-133）绑定 `4f123140`、`0272a6b1`、`946b7e7a`(+`a53d2be9`) 与证据根
     （头注:17-18 已加 `evidence_lio_cause/capture/turn`）；:133 明记 57/2/2=61 不变。

3. 出口评估 — PASS。:28/:32 同步 LIO 与 SCAN 障碍；:5“未达正式出口…不接续 R5-02”；
   :21-22 B0-4 补记（PASS≠LIO 稳定）；:44-51 三批提交与证据、明示不改判据/阈值/生产件、
   “不改变本评估‘未达正式出口’”。全文无“已解决/正式出口已达”，无 R5-02 接续表述。

4. 证据交叉 — PASS。
   - `evidence_lio_turn/B0_READINGS.md:17-18`（1.186°/0.645°）、`:37`（15.800 m/24.547 m）、
     `run1_default/analysis/turn_contract.json`（abs_diff_world 1.186、all_zero true、
     error_end 24.525/24.547）、`run2_slow/analysis/turn_contract.json`（0.645、all_zero true、
     618.103）。
   - `evidence_lio_capture/run1/READING.md` §2（RPY 0.096/-0.076/0.030）、§3-4
     （0/1,782,894 点；+15° 后首达 25.863 s vs turn 相位 25.068 s）。
   - `SCAN_OBSTACLE_INSTALL.md:25-39`；`run6_diag/p4.json`（occ/cloud/map=0、INVALID、
     goal_delivered=True、traj_pts=120、restore_delta_m=0.0）；`run7_diag/p4.json`
     （raw/cloud/occ=0、INVALID）。
   - `navigation/vendored/10_slam/faster_lio/src/pointcloud_preprocess.cc:219`
     `added_pt.curvature = 0.0f`（注释：C16 no per-point time, keep zero）。
   - `scripts/verify/lio_turn_rate_probe.sh` 与 `run2_slow/turn_probe.diff` 仅两处改动：
     `SIM_PKG` 固定路径、`phase('turn180',0.0,0.6→0.3)`；生产 `m2_smoke.sh` 未改。

5. B0-3 描述诚实性 — PASS。矩阵:127 写“turn 指令 0.6→0.3 后仍发散（618.1 m）”；
   出口评估仅“B0-3 慢转仍发散”。两文均未声称 1.0→0.3 或 sim_adapter `turn_omega` 实验。

6. docs/lint — PASS（既有基准）。`dev.py docs --check` rc=9，唯一失败“04 段数 548≠537”（既有）；
   `dev.py lint` rc=5，36 断链/360 孤儿/24 戳失真（既有），过滤输出无任何指向两份被审文档的
   新增失败；两文未声称 docs/lint 通过。

7. 不过判 — PASS。§1 表仍 57 PASS / 2 FAIL / 2 NOT_RUN = 61（矩阵:39）；
   Stage A=FAIL、SCAN 障碍=INVALID，矩阵:133 明示不计入 PASS；出口评估:5 仍未达正式出口。

## 非阻塞观察

- O1. `run6_diag/p4.json` 无 `raw_near` 字段（raw 层 run7 才加，`SCAN_OBSTACLE_INSTALL.md:28`
  已注明）；矩阵:74-78/:115 的“run6/run7 raw=cloud=map=0”是两跑合并表述，run6 实为
  cloud/map/occ=0。判读方向保守（INVALID/blocked），不构成过判。
- O2. `(-784.05,-1039.15,-1685.93)` 仅见 `SCAN_OBSTACLE_INSTALL.md:31-32`；run6/run7 归档
  证据（p4.json、harness/mapping 日志）不含 `/Odometry` 位姿，无法从原件独立复核；
  run5 的 `-19956.87/-2812.83` 有 `run5_diag/RUN5_NOTE.md:5-6` 佐证。
- O3. 矩阵 Stage A 行只写“结论降级”，未写“机制未定”（仅出口评估/`LIO_CAUSE.md:10` 有）；
  建议后续补齐措辞，非事实错误。
- O4. 退出条件“raw→cloud→map 三层≥20”比 `SCAN_OBSTACLE_INSTALL.md:38-39` 的
  “raw>0 → cloud>0 → occ≥20”更严，口径略不一致但不构成过判。另 `READING.md:66`
  “转向前约 0.8 s”与数字（25.863 晚于 25.068）方向相反；被审文档写“从 turn 起”与数字
  一致，未传播该笔误。
- O5. 两文档未写 B0/T-20 证据代际 `2d8b2700`、P4 run6/7 代际 `ee805c11`（仅绑提交+证据根）；
  出口评估头仍标原任务 `T-20261208-13`。均为可追溯性小注。

## 结论

L1 判定：PASS