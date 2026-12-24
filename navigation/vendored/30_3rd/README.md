# 30_3rd · 第三方剩余可选依赖

> R4-07I-3 自 `ws/src/30_3rd/` 迁入。2026-12-17（T-20261217-05）SCAN 五包整体迁入
> `navigation/algorithms/planning/local/3d/scan_planner/`；历史 49 件基线作为迁移快照保留，本目录仅保留可选依赖。

| 包 | 版本 | 许可 | 导入 | 说明 |
| --- | --- | --- | --- | --- |
| `elevation_mapping` | 0.7.25 | BSD | `0fb03fa9` | ANYbotics 高程节点（可选接入） |
| `message_logger` | 0.2.25 | BSD | `0fb03fa9` | 高程节点依赖 |

- SCAN 五包（`bspline_opt` `path_searching` `plan_env` `traj_utils` 与 `plan_manage`/ROS 包名 `scan_planner`）
  的历史快照位于 `note/进度/v7/S1/SCAN集成/证据/scan_src_baseline_49.sha256`，当前源码在仓内算法目录维护。
- 本目录剩余未入基线包 `elevation_mapping`、`message_logger` 仍登记于 `scripts/verify/third_party_unbaselined.tsv`。
- 如对本目录包做项目适配，在对应包 `PROVENANCE.md` 记录提交 SHA、文件路径和原因。
