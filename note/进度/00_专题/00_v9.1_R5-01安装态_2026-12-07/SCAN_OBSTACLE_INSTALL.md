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