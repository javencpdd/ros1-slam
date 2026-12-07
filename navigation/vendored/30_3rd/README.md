# 30_3rd · SCAN 上游规划族（第三方原件）

> R4-07I-3 自 `ws/src/30_3rd/` 同字节迁入，保持原布局与基线。

| 包 | 版本 | 许可 | 导入 | 说明 |
| --- | --- | --- | --- | --- |
| `bspline_opt` `path_searching` `plan_env` `traj_utils` | 0.0.0 | TODO（随原件） | `39ebbd85` | SCAN 五包原样拷入（50 文件对基线全等） |
| `plan_manage`（ROS 包名 `scan_planner`） | 0.0.0 | TODO（随原件） | `39ebbd85` | 含 `launch/lio_relay.launch`（外参单源允许项） |
| `elevation_mapping` | 0.7.25 | BSD | `0fb03fa9` | ANYbotics 高程节点（可选接入） |
| `message_logger` | 0.2.25 | BSD | `0fb03fa9` | 高程节点依赖 |

- 基线：`note/进度/v7/S1/SCAN集成/证据/scan_src_baseline_49.sha256` 只覆盖 SCAN 五包 49 件；
  迁移后仍从本目录校验（`LC_ALL=C sha256sum -c` 49/49）。
- 未入基线包 `elevation_mapping`、`message_logger` 仍登记于 `scripts/verify/third_party_unbaselined.tsv`。
- 上游源码零改动；本目录 README 与各包 `PROVENANCE.md` 为新增登记件。
