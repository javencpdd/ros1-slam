# T-20261223-05 D：增量地形评价

> 边界：仅 x86 受控测试；真机与 ARM **NOT_RUN**；不 push。

## 1. 实现

- `navigation/algorithms/common/traversability/navigation_traversability/live.py` 新增 `IncrementalLiveEvaluator`：
  - 维护静态视图索引/边表、上次观测格行、变化格集合、3×3 邻域、关联有向边重算、路径/轨迹扫掠依赖注册表 `register_dependency` / `dependency_valid`（含邻域失效）。
  - 仅重算变化格及触及的变化端点有向边；格丢失/删除/`unknown`/几何变化均进入变化集合并同步影响边与扫掠依赖。
  - 版本不连续（`version != prev+1`）、首次更新或新鲜度失败时拒绝沿用增量结果并调用全量 `evaluate_live` 重建，同时清空旧依赖（依赖不明/断档 fail-closed）。
  - 输出字段/通行语义与全量 `evaluate_live` 保持同构：cells/edges/summary/transitions/limits/status/observation 元数据逐项一致。

## 2. 验证（容器 101 tests OK）

- 新增 `tests/test_live_incremental.py`：
  - 单格变化/丢失/删除/unknown/多层台阶有向边结果与全量逐项相等；
  - 远端无关变动保持路径依赖有效，扫掠邻域变化使依赖失效；版本断档（4→6）触发全量重建并清空依赖；
  - 随机 20 步序列逐帧与全量相等；计数读数：`incremental_cells calls_full=400 calls_incremental=9 full_rebuilds=1 incremental_updates=20`，增量重算显著少于全量。
- 日志见 `evidence/tests/traversability.txt`；复现命令 `python3 scripts/dev/dev.py test navigation/algorithms/common/traversability/tests`。

## 3. 边界

- 真机与 ARM **NOT_RUN**；静态夹具边界与非目标路径同前卡；本轮不新增 Gazebo 运行。
