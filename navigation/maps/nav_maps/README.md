# Maps 资产登记与发布

`nav_maps.registry` 解析登记表中的地图 ID 和版本，加载资产并验证文件摘要与坐标系。`nav_maps/run_map_file.py` 使用同一资产路径解析，发布锁存的 SupportMap 与状态。

正式目标构建器同时安装 Catkin 入口和 Python 分发包。部署通过 `NAV_ASSET_ROOT` 选定资产根，通过 `NAV_MAP_REGISTRY_PATH` 可指定登记表。按对应应用锁定资产版本。存储继续使用版本化的 `data/maps/`。
