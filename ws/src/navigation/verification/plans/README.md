# 方案编目（E0 主机面）

| 方案 | 类型 | 套件 |
| --- | --- | --- |
| mapping | 主 | map_service, map_bundle, map_cache_delta, elevation_router, multi_map, semantic, open_data, occupancy, support_map |
| localization | 主 | tf_negctl, pose_contract, node_contract（容器）, adapters, recovery |
| global_planning | 主 | route_contract, capability_firewall, support_planner, offline_capability, far, scene_map |
| local_planning | 主 | native, contracts, execution_known_red, dynamic, pose_mux（known red）, trajectory_validation |
| navigation | 主 | contract, bt_policy, app, bt_assembly, bt_swap（known red） |
| safety | 主 | velocity_limit, pose_safety, framework, gates, ultrasonic |
| integration | 主 | interfaces, capability, trajectory_validation, contracts, build_entrypoints, target_workspace, framework（known red）, gate_chain |
| perception | 子 | object_tracker |
| terrain | 子 | observer |
| tracking | 子 | monitor |
| traversability | 子 | public（未建，R3-05） |
| map_views | 子 | views（未建，R3-03） |

套件命令、工作目录与 PYTHONPATH 以 `verification/catalog.py` 为唯一来源；本表只作导读。
