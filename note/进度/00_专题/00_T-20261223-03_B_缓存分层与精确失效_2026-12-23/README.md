# T-20261223-03 B：缓存分层与精确失效

> 边界：仅 x86 受控测试；真机与 ARM **NOT_RUN**；不 push。

## 1. 实现

- `navigation/algorithms/planning/local/3d/scan_planner/plan_manage/scripts/scan_local_bridge.py`：
  - 缓存分层：静态视图索引 `view_index`、实时评价 `live_evaluation/live_runtime`、完整 Route 缓存 `route_live_cache`、局部活动 slice 缓存 `slice_check_cache`、B 样条缓存 `bspline_check_cache`。
  - 几何摘要：`_geometry_digest_payload`、`_route_geometry_digest`（路线点 + view_id/content_sha/capability_version）、`_slice_geometry_digest`（完整活动 slice 几何 + 视图/能力身份）、`_live_eval_key`（含实时几何摘要、发布者代次、快照版本）。
  - `slice_check_cache` 不再依赖 `bspline_at`/`bspline_traj_id`/`require_actual` 或 0.5 m 位姿桶，改用 route identity/revision、精确 slice 几何摘要、实时评价键、分辨率与扫掠半径；0.5 m 桶内跨格使 slice 摘要变化必复验。
  - `route_live_cache` 以完整 Route 几何摘要、revision/goal_seq、实时评价键、分辨率/扫掠半径失效，不再使用 `id(route)`。
  - `bspline_check_cache` 以采样点几何摘要、开始/时长、路线身份、实时评价键、分辨率/扫掠半径失效，不再使用接收时刻 `bspline_at`、`id(points)` 或 traj_id；时间/存在性检查仍在缓存前逐帧执行。

## 2. 验证

- 新增桥契约测试（容器 traversability 全量 96 tests OK）：
  - `test_bspline_update_does_not_rescan_route_or_slice`：仅更新 B 样条后 track，路线/slice 复扫 0，B 样条自身 view/live 路径检查各 1 次。
  - `test_same_half_meter_bucket_grid_cross_rechecks_slice`：位姿 `.45→.51`（同 0.5 m 桶跨 0.1 m 格）触发活动 slice 复验。
  - `test_cache_digests_use_geometry_not_object_identity`：同几何不同对象摘要相同、几何变化摘要不同。
- 日志见 `evidence/tests/`；复现命令 `python3 scripts/dev/dev.py test navigation/algorithms/common/traversability/tests` 与 `... local_native/tests/test_local_native.py`。

## 3. 边界

- 真机与 ARM **NOT_RUN**；本轮仅缓存/失效逻辑受控测试，不新增 Gazebo 运行。
