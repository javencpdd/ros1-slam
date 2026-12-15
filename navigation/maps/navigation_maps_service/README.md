# navigation_maps_service · 地图版本、查询与增量服务

> 最新更新时间：2026-12-05 CST。R3-03C/C2 自 `v8_algorithm/representation` 迁入；验收状态以[项目进度](../../../note/进度/README.md)为准。

本包承担地图“服务面”：版本与内容身份、证据、查询、原子增量、快照、缓存/合并/中继与编解码；
建图算法归 `navigation/algorithms/mapping`，静态地图资产与视图归 `navigation/maps/nav_maps`，
语义感知与桥接归 `navigation/algorithms/perception/semantic`（`navigation_semantic`）。

## 模块

| 实现 | 职责 |
| --- | --- |
| [map_service.py](map_service.py) | MapService 版本/内容身份、证据、查询、原子增量、快照；MapStore 多图文件与锁 |
| [map_cache.py](map_cache.py) | 按 surface_id 聚合操作、生成/合并 map_delta；ack 推进 base |
| [map_bundle.py](map_bundle.py) / [map_router.py](map_router.py) | 带校验的地图交付包与多图路由 |
| [occupancy_adapter.py](occupancy_adapter.py) / [open_data_import.py](open_data_import.py) | PGM/占据栅格适配与公开地图、world、数据集导入/来源校验 |
| [ros_map_codec.py](ros_map_codec.py) | `nav_msgs_ext` 与 JSON 快照/delta 的编解码 |

## ROS 入口（catkin_install_python，顶层可执行）

- `map_node.py`：Trigger 查询；参数 `~map_json`、可选 `~evidence_json`、`~query_points`。每次重新读取并返回 map_id/version/digest 与各点全部层、支撑、净空和观测状态。
- `delta_map_node.py`：订阅 JSON `map_delta/v1`，发布版本化 `/nav_support_map`、`/nav_map_status`，`~query` 返回快照；`~state_path` 用于重启恢复。
- `map_cache_node.py`、`map_merge_node.py`、`map_delta_relay.py`：typed `nav_msgs_ext` 的 cache/merge/relay。
- `multi_map_node.py`：多图适配节点。

## 契约要点

MapService 以内容 digest、map_id/version 防止回退和无变化升版；propose_delta 按 delta_id 幂等，
旧 base、同 id 异内容或非法结果拒绝，成功后原子升版并通知监听者。快照保存地图、证据、history 与
applied_deltas，临时文件/fsync/原子替换；恢复核对内容身份。MapStore 支持显式 acquire/release，
文件锁是调用方生命周期责任。

## 打包

- 纯 Python 发行键 `map_service`（`navigation/maps/navigation_maps_service`，py-modules 见 [pyproject.toml](pyproject.toml)）。
- Catkin 包 `navigation_maps_service`：六个入口脚本以 0755 安装于包 bin 目录，兄弟模块闭包随
  `install(DIRECTORY)` 发布（入口脚本排除，防止 0644 覆盖可执行位）。
