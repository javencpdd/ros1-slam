# spatial/far · FAR 项目侧适配

本目录即组件根（catkin 包名暂用 `global_far` 兼容）。

- `far_node.py`：FAR 航点 → 原子任务帧/滚动 `WaypointStream`、语义地形、取消与 3D 到达判据（纯逻辑 + ROS `main()`）。
- `scripts/run_global_far.py`：roslaunch 入口。
- `launch/far_stack.launch`：FAR 后端与适配器的装配资源（上游 `far_planner` 位于
  `../far_planner`，`visibility_graph_msg` 位于 `../visibility_graph_msg`，均在
  `navigation/algorithms/planning/global/spatial/` 内并随 target 构建闭包安装）。
- `tests/`：FAR 专属离线判据与共享参考类型互检。

`route_contract`（Route 与 WaypointStream 类型标识）由 Support 组件（`../support`，兼容包名 `global_planning`）提供；FAR 依赖 Support，反向不成立，Support 可单独构建运行。

## 完整性边界（2026-12-16 T-20261216-05）

- 上游算法 `far_planner`（BSD，固定上游 SHA 2799b696 + 本地身份适配提交）与
  `visibility_graph_msg` 已内迁至本目录兄弟包，`global_far` 的 `package.xml` 声明
  `exec_depend far_planner`，随 `target_workspace.py` 的 robot/x86_sim 闭包构建安装；
  `config/` 由 CMake 安装到包 share，安装态 `$(find far_planner)/config/default.yaml` 可解析。
- `far_node.complete_task_identity` 在 BT `goal_task` 未携带 `reference_identity` 时用任务字段
  补出合法的 `v9.waypoint_stream/1` 身份信封（显式身份保留不改、缺 mission 仍按原闸门拒绝）；
  `waypoint_reference` 因此可在独立入口/旧调用方下产出滚动流，且 `reference_frame` 缺省取
  `~world_frame`。旧 `seq=` 死回调已移除。
- FAR 原生输出仍是两点 `Path` + 滚动 `WaypointStream`，不是完整 `GlobalRoute`；
  `goal_layer_selection=false` 保持不变（多层目标层由 Support 后端承担或由 Assembly 拒绝）。
- 真机/ARM 未在本卡验证（NOT_RUN）；只做离线适配/构建/配置正反控，不宣称真机导航通过。
