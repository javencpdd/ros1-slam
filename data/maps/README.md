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


## 目录标准与分类规则（2026-12-11，T-20261211-04）

- **受管资产判据**：PCD 进 `data/maps` 必须被 registry / launch / combos / 生成 json / 工具消费引用，
  并在底账（`note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_map_inventory/01_PCD_INVENTORY.md`）
  登记 sha256 / POINTS / 字节 / mtime / 来源与置信度。
- **运行产物不入受管面**：一次性采集中间件、累积器输出等按需生成（或落 /tmp/证据区），不长期留存本目录。
- **分类规则**（与底账一致）：真机 / 仿真 / 第三方样例 / 来源待查；分类须有 note/registry/README/commit
  或同字节交叉证据，不得只按文件名。
- **目录结构**：真机件按来源日期建子目录（如 `real_lite3_20261103/`）；仿真受管图保持扁平命名并在
  registry/combos 引用；引入件放 `data/imports/`，不复制进 `data/maps/`。
- **删除台账**：`legacy_deleted_manifest.csv`（本目录，ignored 面；入仓副本见
  `evidence_map_cleanup_2026-12-11/legacy_deleted_manifest.csv`）。2026-12-11 首轮清理删除 5 张旧仿真
  运行图（`mapped_nist_gt1`、`ramp_multi_x10/x40/x50`、`sim_accumulated`）；真机/第三方/证据副本零改动。
