# R4-06B 六系统矩阵与实载探针（2026-12-07）

- 任务卡 `T-20261207-33`；基线 `bb106784`。
- 实载：builder 镜像遮蔽 `/opt/ros1-slam`（`repo_ws_present=no`），仅只读挂载 `workspaces→/gen`；`source install/setup.bash` 后 `rosrun navigation_maps_service map_cache_node.py _map_id:=l1map`；`NODE_ALIVE=yes`，cmdline 指代际 `install/lib/navigation_maps_service/map_cache_node.py`，`PYTHONPATH` 首项为代际 `install/lib/python3/dist-packages`（`evidence_b/live_load_probe.log`、`live_load_probe2.log`）。
- 限制：该节点运行期未 import `map_service`，故 `/proc/<pid>/maps` 无代际前缀模块；模块加载由 R4-06A 无源码 import 探针（4/4 命中）独立证明。
- 矩阵与 BLD-T 状态见 `R4-06_EXIT_ASSESSMENT.md`。
