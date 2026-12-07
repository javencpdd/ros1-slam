# L1 独立复核 · R5-01 矩阵/出口评估终稿（T-20/B0/T-07 措辞与代际收紧）

- 被审提交：`76cbe3e08847ed8bfc84a98a512e05cace4e84a7`（docs(R5-01): 收紧 T-20/B0/T-07
  证据措辞与代际绑定，2026-12-08 05:40:34 +0800），即当前 HEAD；父 `799f274f`；任务卡 `T-20261208-22`。
- 复核面：git show/diff、两份文档全文、`evidence_lio_capture/`、`evidence_lio_turn/`、
  `evidence_scan_obs/`、faster_lio 源码、probe 脚本、`dev.py docs/lint`；上轮报告
  `L1_REPORT_matrix_sync_b0.md` 的 O1–O5 逐条回看。
- 只读复核；除本报告外未写任何文件，未提交、未跑仿真。

## 逐项核对

1. 变更面 — PASS。`git show --name-status 76cbe3e0` 仅两件 M：`R5-01_RESULT_MATRIX.md`、
   `R5-01_EXIT_ASSESSMENT.md`；`git diff 799f274f 76cbe3e0` 2 文件 19+/17−，全为判读与
   证据措辞；无生产代码、判据/阈值、bridge、TASKS/HANDOFF/state 改动。

2. 出口状态与计数 — PASS。矩阵:105 “R5-01 未达正式出口”；矩阵:40 合计 **57/2/2=61**；
   矩阵:111 Stage A=FAIL、:116 SCAN 障碍=INVALID、:134 “Stage A/SCAN 障碍仍不计入 PASS”；
   矩阵:119 “不接续 R5-02 技术债终审”；评估:5/:11/:52 同口径。
   `evidence_matrix_final2/matrix_summary.json` 分计划计数（local 4/2、integration 7/0/1、
   map_views 0/0/1 等）求和即 57/2/2=61。

3. T-20/B0 读数 — PASS。
   - raw 0/1,782,894：矩阵:125、评估:46 ↔ `evidence_lio_capture/run1/READING.md:39/:81`、
     `analysis/lio_cause.json:150`。
   - 陀螺差 1.186°/0.645°：矩阵:126/:111、评估:28 ↔ `run1_default`/`run2_slow` 的
     `analysis/turn_contract.json`（abs_diff_world 1.186/0.645；评估“≤1.19°”成立）。
   - turn 帧 `time` 全 0：矩阵:127、评估:28 ↔ 同上 `all_zero=true, nonzero_total=0`。
   - C16 `curvature=0`：矩阵:127 ↔ `navigation/vendored/10_slam/faster_lio/src/
     pointcloud_preprocess.cc:219` 原文 `added_pt.curvature = 0.0f`。
   - B0-4 A④ 0.0021 + `lio_loop=15.800 m` + 末端 24.547 m：矩阵:111/:129、评估:21-22/:28 ↔
     `run1_default/console.out` SMOKE_LIO、`B0_READINGS.md:37/:47`、
     `turn_contract.json` error_end_m_anchor15=24.547；“A④ PASS 不能当 LIO 稳定 / A④ 单独不足”明写。
   - “转向触发、机制未定”：矩阵:111、评估:28 ↔ `LIO_CAUSE.md:10-11` 的 §7.1 降级措辞。

4. T-07 精确度 — PASS。
   - run6 cloud=map=0、run7 raw=cloud=map=0：矩阵:75-78/:116/:130、评估:32/:51 ↔
     `run6_diag/p4.json`（cloud/map/occ=0，无 raw 字段）、`run7_diag/p4.json`（raw=cloud=map=0）。
   - goal/首规/还原：两 `p4.json` 均 `goal_delivered=True`、`traj_pts=120`、`restore_delta_m=0.0`；
     world/pcd 前后 sha 相同。
   - 公里级发散：`SCAN_OBSTACLE_INSTALL.md:31-32`（-784.05/-1039.15/-1685.93）；run5
     -19956.87/-2812.83 见 `run5_diag/RUN5_NOTE.md:6`（见 O1）。
   - blocked 与退出措辞 `raw>0→cloud>0→occ≥20`：矩阵:116、评估:32 ↔
     `SCAN_OBSTACLE_INSTALL.md:38-39` 一致，上轮 O4 已闭合。

5. 代际绑定 — PASS。矩阵:22“T-20/B0 为 `2d8b2700…`；T-07 run5 为 `2d8b2700…`、
   run6/run7 为 `ee805c11…`”；矩阵:111/:130、评估:3/:32/:46-51 同。核对
   `install_identity.txt`：capture run1 与 lio_turn run1/run2 = 2d8b2700（identity 483169f2）；
   run5 = 2d8b2700；run6/run7 = ee805c11（identity fb36267d，与评估:3 相符）。

6. B0-3 诚实性 — PASS。矩阵:128 写“turn 指令 0.6→0.3 后仍发散（618.1 m）”；
   `scripts/verify/lio_turn_rate_probe.sh:9-16` 生成 /tmp 副本、sed 仅改 SIM_PKG 与
   `phase('turn180',0.0,0.6→0.3)`，生产 `m2_smoke.sh` 未改；`run2_slow/turn_probe.diff`
   仅两处 hunk；两文档无 `sim_adapter`/`turn_omega 1.0` 表述。

7. docs/lint — PASS（既有基线）。`dev.py docs --check` rc=9，唯一失败“04 段数 548≠537”（既有）；
   `dev.py lint` rc=5：断链 36、孤儿 360、戳失真 24（既有），输出无任何指向两份被审文档的条目；
   两文档亦未声称 docs/lint 通过。

8. 其余措辞 — PASS。两文档无“(c) LIO 内部”残留；无“A④ PASS 即 LIO 稳定”类表述（反向明写）；
   未发现新增无据断言。上轮 O1（run6 无 raw 层）、O3（矩阵补“机制未定”）、O5（补代际）均已闭合。

## 非阻塞观察

- O1. “同窗 LIO 公里级发散 / -784/-1039/-1685 m”（矩阵:78/:116/:130、评估:32）来源仅为
  `SCAN_OBSTACLE_INSTALL.md:31-32`；run6/7 归档 `p4.json` 与日志不含 `/Odometry` 位姿，
  无法从失败原件独立复读（沿袭上轮 O2）。判读方向保守，不构成过判。
- O2. B0-3 的 618.1 m 是锚点 15° 末端误差（`B0_READINGS.md:38`），run2 的 `lio_loop=175.557 m`；
  矩阵:128 未标“末端”，建议与 B0-4 行（:111）同样写明口径。
- O3. 矩阵:6-7“本文档提交时 HEAD `4573151a`”为 `0d61f617` 引入的溯源注记，相对终稿 HEAD
  已过时，属元数据小注，非证据断言。
- O4. `LIO_CAUSE.md:36` 与 `READING.md:67`“即转向前约 0.8 s”方向仍反（25.863 晚于 25.068）；
  两被审文档写“从 turn 起”与数字一致，未传播该笔误。

## 结论

L1 判定：PASS