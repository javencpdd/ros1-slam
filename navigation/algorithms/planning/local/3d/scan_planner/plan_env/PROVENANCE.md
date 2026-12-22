# plan_env · 来源与补丁

- 上游：SCAN 规划族（Faster Planner 系）；package 版本 0.0.0，许可字段随原件（TODO）。
- 本仓导入：`39ebbd85`（SCAN 五包原样拷入，50 文件对基线全等）。
- 本仓补丁：无。
- 迁移：R4-07I-3 自 `ws/src/30_3rd/plan_env` 同字节迁入；本文件为唯一新增件。
- 内迁：2026-12-17 T-20261217-05 自仓外 `third_party/navigation/vendored/30_3rd/plan_env` 同字节迁入 `navigation/algorithms/planning/local/3d/scan_planner/plan_env`；49 件基线保持全等，本文件新增记录不改基线。

- 政策更新：2026-12-23 主理人取消上游源码冻结；此后上游源码可直接修改，改动按 `note/09_跨工具协作契约.md` 第 2 节第 4 条在对应 `PROVENANCE.md` 登记「提交 SHA + 文件 + 原因」；49 件基线只作历史快照，不再判必须全等。
- 上游改造（2026-12-23，提交 79c30a04）：`grid_map.h` / `grid_map.cpp` 新增可选 `grid_map/ground_filter_*` 参数与 sensor-frame RANSAC 地面平面过滤（默认关闭）；原因：把壳侧 Python 地面过滤能力迁入上游，后续可替换 `scan_cloud_ground_segment.py`。
- 上游改造（2026-12-23，提交 ddb6a46e）：`grid_map.h` / `grid_map.cpp` 增加 `grid_map/ground_filter_passable_height`；大于 0 时把平面带以下低台阶/起伏视为可通行地形，用于上游按机器人台阶能力过滤点云（默认 0 保持旧行为）。
- 上游改造（2026-12-23，提交 ea4ecb46）：`grid_map.h` / `grid_map.cpp` 新增可选 `grid_map/terrain_probe_*` 参数与 `/grid_map/terrain_step` 前方台阶观测（`scan_terrain_step/v1` JSON：type/step_m/distance_m，默认关闭）；同时增加 ground_filter 保留点数的限频诊断日志。
