# representation · 已迁出（R3-03C2）

> 最新更新时间：2026-12-05 CST。本目录的地图服务族已迁出；验收状态以[项目进度](../../../../../note/进度/README.md)为准。

- 支撑图与高程：R3-03A/B 已迁至 `navigation/algorithms/common/geometry` 与 `navigation/algorithms/perception`。
- 语义地图与桥接：R3-03D 已迁至 `navigation/algorithms/perception/semantic`（`navigation_semantic`）。
- 地图版本/查询/增量、路由/打包/缓存/编解码与六个 ROS 节点：R3-03C/C2 已迁至
  [`navigation/maps/navigation_maps_service`](../../../../../navigation/maps/navigation_maps_service/README.md)。

本目录仅余 `tests/test_terrain_s4.py`（S4 地形回放守卫，引用 geometry 的 support_map），
不再随 v8_algorithm 安装闭包发布。
