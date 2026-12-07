# R5-01 SCAN 障碍安装态（2026-12-08）

- 任务：`T-20261208-07`；安装代际 `ee805c11…`。
- 变更：`v_scan_p4.sh` 增加 `SCAN_WS_SETUP` / `SCAN_REPO` 安装入口；默认 devel 行为不变；
  p4_replan 通过 `$REPO` 解析。未改判据/阈值。
- 两跑（`run1_console.out`、`run2_console.out`）：

| 跑 | 注入分数 | 注入点 | 0.55 m 内占据点 | 结论 |
| --- | --- | --- | --- | --- |
| run1 | 0.60 | (-1.85, 0.96) | 1 | INVALID |
| run2 | 0.40 | (-1.13, 0.41) | 0 | INVALID |

- 两次首规均 120 点、goal 已发、obs_5 还原成功（delta 0.0）、世界件/PCD 未变；
  链上 m2_gazebo/m2_mapping/60_safety/70_scan 均起。
- **障碍输入未证**：注入箱未进入 `/grid_map/occupancy`（<20 点），因此不能判
  PASS/FAIL；按原判据记 INVALID。与 I-3 的 `0<20` 同型。
- 阻塞：SCAN 局部占据图对运行时搬箱的可见性/刷新链；责任 SCAN 感知/栅格链；
  退出条件：同一注入点回读 ≥20 点后，再按原判据判重规划/避让/到达。
- 本卡证据落盘，未改生产代码、LIO 参数或阈值；不写 PASS。

## 3. 2026-12-08 复跑：P4 输入仍不可证，阻塞上移到 LIO

- 任务 `T-20261208-07` 第 2 代；新增 `p4_replan.py` 分层诊断（只加 `/rslidar_points`、`/cloud_registered`
  近点计数和注入回读，不改判据/阈值）。世界件/样张起前=退后。
- `run6_diag`（代际 `ee805c11…`）：`goal_delivered=True`、首规 120 点、
  `obs_5→(-1.93,1.00)`、`restore_delta_m=0.0`；
  判据行 `INVALID|occ_pts_near=0, cloud_near=0, layer=lio_cloud_missing`。
- `run7_diag`（同代际，补 raw 层）：同构注入、`raw_near=0`、`cloud_near=0`、
  `occ_pts_near=0`，判据行 `INVALID|layer=sensor_or_world_missing`；
  说明该窗内连 `/rslidar_points` 在注入点 0.55 m/±0.95 m z 带内也无点。
- 同窗根因旁证：P4 链跑到 45 s 时 `/Odometry` 已到
  `(-784.05, -1039.15, -1685.93)`，SCAN 栅格坐标随之漂到远窗；
  `run5_diag` 在 `2d8b2700` 代际更早出现 `(-19956.87, -2812.83, …)`。
  这是 LIO 发散的同一族，不是障碍 harness 自身可修的接线。
- 结论：**P4 障碍输入有效性仍不可证，阻塞上移到 LIO 转向输入契约（B0）**；
  `run5/run6/run7` 为失败原件，`run8` 为加注入回读后被 LIO 拖停的原件；
  不写 PASS/FAIL，不改阈值，待 B0 结论后另窗复跑。
- 复跑条件：同安装代际、同场景，LIO 在 P4 注入窗内未发散；先过
  `raw_near>0 → cloud_near>0 → occ_pts_near≥20` 三层，再按原判据判行为。
