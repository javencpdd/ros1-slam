# spatial/far · FAR 项目侧适配

本目录即组件根（catkin 包名暂用 `lite3_global_far` 兼容）。

- `far_node.py`：FAR 航点 → 原子任务帧/滚动 `WaypointStream`、语义地形、取消与 3D 到达判据（纯逻辑 + ROS `main()`）。
- `scripts/run_global_far.py`：roslaunch 入口。
- `launch/far_stack.launch`：FAR 后端与适配器的装配资源（上游 `far_planner` 走 overlay）。
- `tests/`：FAR 专属离线判据与共享参考类型互检。

`route_contract`（Route 与 WaypointStream 类型标识）由 Support 组件（`../support`，兼容包名 `lite3_global_planning`）提供；FAR 依赖 Support，反向不成立，Support 可单独构建运行。
