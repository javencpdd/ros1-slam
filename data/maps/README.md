# data/maps · 地图数据面

> R4-07I-2 起，`hdl_localization` 的默认地图实物在此。

- `hdl_localization_map.pcd`：HDL 全局定位默认地图（原 `ws/src/20_localization/hdl_localization/data/map.pcd`，同字节迁入）。
  - 消费：`hdl_localization/data/map.pcd` 为指向本文件的相对符号链接；`hdl_localization.launch` 的 `globalmap_pcd` 参数可显式覆盖为数据面绝对路径。
- 其余 `m1_world_synth_v1.pcd`、`lite3*.pcd` 等为既有地图资产，维持原状。
## PCD 资产底账（2026-12-11，T-20261211-02）

- 全仓 26 张 PCD（本目录 20、`data/imports` 2、`navigation/vendored` 3（含
  `hdl_localization/data/map.pcd` 符号链接）、note R3-01 `ramp_band` 1）的逐张登记（sha256/POINTS/
  字节/mtime/来源依据/置信度）见
  `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_map_inventory/01_PCD_INVENTORY.md`。
- **`lite3.pcd` 当前 sha256 `047c7257073fb514d8ecc34bbad2f92168c90b9339dcf5dc3c70fc5803916365`，
  现值来路待查**（仓内无来源记录，勿据文件名/日期推断）；与 `sim_venue.pcd`、`lite3_1007*.pcd`、
  `real_lite3_20261103/lite3.pcd` 的关系未证。
- 本目录在 `.gitignore:14` 整目录忽略；交付/迁移核对以底账 sha 为准，勿用 `git ls-files` 计数。
