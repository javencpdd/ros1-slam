# data/maps · 地图数据面

> R4-07I-2 起，`hdl_localization` 的默认地图实物在此。

- `hdl_localization_map.pcd`：HDL 全局定位默认地图（原 `ws/src/20_localization/hdl_localization/data/map.pcd`，同字节迁入）。
  - 消费：`hdl_localization/data/map.pcd` 为指向本文件的相对符号链接；`hdl_localization.launch` 的 `globalmap_pcd` 参数可显式覆盖为数据面绝对路径。
- 其余 `m1_world_synth_v1.pcd`、`lite3*.pcd` 等为既有地图资产，维持原状。