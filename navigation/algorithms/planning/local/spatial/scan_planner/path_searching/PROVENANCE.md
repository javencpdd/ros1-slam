# path_searching · 来源与补丁

- 上游：SCAN 规划族（Faster Planner 系）；package 版本 0.0.0，许可字段随原件（TODO）。
- 本仓导入：`39ebbd85`（SCAN 五包原样拷入，50 文件对基线全等）。
- 本仓补丁：无。
- 迁移：R4-07I-3 自 `ws/src/30_3rd/path_searching` 同字节迁入；本文件为唯一新增件。
- 内迁：2026-12-17 T-20261217-05 自仓外 `third_party/navigation/vendored/30_3rd/path_searching` 同字节迁入 `navigation/algorithms/planning/local/spatial/scan_planner/path_searching`；49 件基线保持全等，本文件新增记录不改基线。

- 政策更新：2026-12-23 主理人取消上游源码冻结；此后上游源码可直接修改，改动按 `note/09_跨工具协作契约.md` 第 2 节第 4 条在对应 `PROVENANCE.md` 登记「提交 SHA + 文件 + 原因」；49 件基线只作历史快照，不再判必须全等。
