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


## 2026-12-11 第二轮：maps 面清空（T-20261211-05，主理人裁定）

- **现状：`data/maps` 与 `data/imports` 已无 PCD**；全仓仅保留 `note/…/R3-01/ramp_band/ramp_scan10_multi.pcd`
  这一份**证据副本**（sha `f1529958…` 不变）。真机图（主理人：可再采集）与受管/第三方仿真图均已清除。
- **消费者退役**：`mode_sim_hdl.launch` / `m2_hdl.launch` / `lite3_localization/hdl_localization.launch`
  的 `map_name` **已删默认、改为必传**；`registry.json` 移除 PCD 派生条目（余 nist_sensor×2、
  nist_stairs_120、two_level_boxes、nist_stairs_120_nav）；PCD 组合 `combos/m1_*.json` 已删除。
- **悬空引用（保留文件、fail-closed，待新图重生成或另裁）**：`generated/*.json` 中 `pcd://…` 源
  （mapped_m1_v1/v8_m1_hdl v1,v2/nist_mapped/r3_01_ramp/r3_03_ramp/r3_03_repro/r3_03_v2/ramp_scan10_v1/
  evt_preview_stairs_v1 等）、平台 adapters 测试引用的 `m1_world_synth_v1.pcd`、nav_platform
  `fixtures/map_combos` 安装面副本、`m2_smoke.sh` Stage C 地图交换工作流；清单见
  `evidence_map_cleanup2_2026-12-11/consumers_retired.txt`。
- **删除台账**：`legacy_deleted_manifest2.csv`（21 项：PCD 15＋imports 2＋vendored 2＋符号链接 1＋
  scans.pcd 生成物 1；本目录 ignored 面，入仓副本见
  `evidence_map_cleanup2_2026-12-11/legacy_deleted_manifest2.csv`）。
- **重新登记标准**：新图到位后按上节「目录标准与分类规则」登记（须被 registry/launch/combos/工具消费
  并登记 sha）；禁止把一次性采集/运行产物直接放回本目录。