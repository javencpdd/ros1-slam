# T-20261223-05 D：增量地形评价

> 边界：仅 x86 受控测试；真机与 ARM **NOT_RUN**；不 push。

## 1. 实现

- `navigation/algorithms/common/traversability/navigation_traversability/live.py` 新增 `IncrementalLiveEvaluator`：
  - 维护静态视图索引/边表、上次观测格行、变化格集合、3×3 邻域、关联有向边重算、路径/轨迹扫掠依赖注册表 `register_dependency` / `dependency_valid`（含邻域失效）。
  - 仅重算变化格及触及的变化端点有向边；格丢失/删除/`unknown`/几何变化均进入变化集合并同步影响边与扫掠依赖。
  - 版本乱序回退（`version <= current`）抛 `E_TRAV_LIVE_ORDER` 拒绝并保持旧状态；版本断档（`version != prev+1`）、首次更新、新鲜度失败或上一帧非 ready 时调用全量 `evaluate_live` 重建并清空旧依赖（fail-closed）。
  - 依赖失效持久化（`invalid_dependencies`），即使下一帧仅远端变化也不恢复；本轮仍按 XY 邻域判断依赖。
  - 输出字段/通行语义与全量 `evaluate_live` 保持同构：cells/edges/summary/transitions/limits/status/observation 元数据逐项一致。

## 2. 验证（容器 103 tests OK）

- 新增 `tests/test_live_incremental.py`：
  - 单格变化/丢失/删除/unknown/多层台阶有向边结果与全量逐项相等；
  - 远端无关变动保持路径依赖有效，扫掠邻域变化使依赖失效；版本断档（4→6）触发全量重建并清空依赖；
  - 随机 20 步序列逐帧与全量相等；过期 hold 后新鲜帧强制全量重建；依赖失效跨远端帧持久；覆盖 `covered=False` 丢边；旧版本乱序拒用。
  - 计数读数：`incremental_cells calls_full=400 calls_incremental=9 full_rebuilds=1 incremental_updates=20`（仅格评价调用计数；增量帧仍扫描边表并重建 summary/transitions，尚未接入消费端，为如实残余）。
- 日志见 `evidence/tests/traversability.txt`；复现命令 `python3 scripts/dev/dev.py test navigation/algorithms/common/traversability/tests`。

## 3. 边界

- 真机与 ARM **NOT_RUN**；静态夹具边界与非目标路径同前卡；本轮不新增 Gazebo 运行。
