# 全仓 PCD 资产底账（2026-12-11，T-20261211-02）

> 扫描口径：全仓 `find . -name "*.pcd"`（排除 `workspaces/` 构建产物面）共 **27** 个实物；
> 其中 `navigation/vendored/10_slam/faster_lio/PCD/scans.pcd`（30,945,211 B，`.gitignore` 的 `*.pcd`
> 命中、未跟踪）为**运行期生成物**，按卡面口径**不计入 26**；其余 **26 = data/maps 20 + data/imports 2 +
> navigation/vendored 3（含 1 符号链接）+ note/R3-01 ramp_band 1**，逐张登记如下。
> 分类不以文件名猜：依据列给出 note/、registry、README、提交或同字节交叉证据；追不到的写「来源待查」。

> **2026-12-11 清理（T-20261211-04）注记**：本表为**删除前快照**；其中 5 张仿真运行图已按
> `evidence_map_cleanup_2026-12-11/legacy_deleted_manifest.csv` 删除（`mapped_nist_gt1`、
> `ramp_multi_x10/x40/x50`、`sim_accumulated`）；其余 21 张删除前后 sha 全同（`kept_sha_check.log`）。
> 底账数据不回改。

> **2026-12-11 第二轮清空（T-20261211-05）**：本表其余 21 张（真机 4、受管仿真 9、第三方 6、
> 符号链接 1、生成物 scans.pcd 1）已按主理人裁定清除，全仓仅留 `note/…/ramp_band/ramp_scan10_multi.pcd`
> 证据副本；删除台账 `evidence_map_cleanup2_2026-12-11/legacy_deleted_manifest2.csv`。本表仍为
> 删除前快照，数据不回改。

## 1. 26 行清单

| 绝对路径 | 分类 | sha256 | POINTS | 字节 | mtime (UTC) | 来源日期/证据出处 | 依据/置信度 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `/home/jack/ysc-code/ros1-slam/data/imports/venue_nist_dataset/map/map.pcd` | 第三方样例 | `059ae0a68e5fa65d1b3089a1fe779394399698a927156de365f0893a48a7c14e` | 185872 | 5948155 | 2026-10-26 23:10:44 | NIST venue 数据集导入；与 venue_prior_185k 两件同字节（R4-07 债 O C-08：各 5.67 MiB 同内容、保留/不做） | 高（同内容与债条在册；原始下载记录未见） |
| `/home/jack/ysc-code/ros1-slam/data/imports/venue_prior_185k/map.pcd` | 第三方样例 | `059ae0a68e5fa65d1b3089a1fe779394399698a927156de365f0893a48a7c14e` | 185872 | 5948155 | 2026-10-26 23:10:44 | venue 先验 185k 导入；与 NIST dataset 同字节（R4-07 债 O C-08） | 高 |
| `/home/jack/ysc-code/ros1-slam/data/maps/hdl_localization_map.pcd` | 第三方样例 | `a54b84b564e041d412a429abc8825a9fc8b01c866a361ff3802b2e0d350d9e91` | 2046776 | 32752512 | 2026-10-16 18:58:48 | 上游 hdl_localization 默认全局地图；R4-07I-2 从 ws 同字节迁入（R4-07I_EXIT L52：32,752,512 B、sha a54b84b5…e91；data/maps/README） | 高（迁移）；上游采集来源未证 |
| `/home/jack/ysc-code/ros1-slam/data/maps/lite3.pcd` | 来源待查 | `047c7257073fb514d8ecc34bbad2f92168c90b9339dcf5dc3c70fc5803916365` | 5543 | 177623 | 2026-11-26 23:48:28 | 现值 sha 047c7257…（5543 点/177,623 B/mtime 2026-11-26 23:48:28）；R0-02 data_maps.sha256（2026-11-30）已在册；历史钉值曾为 aaa09362…（=lite3_1007_polished，note/02 v7 期）；**现值来路无记录（不编造）**；与 sim_venue.pcd、real_lite3_20261103/lite3.pcd、lite3_1007*.pcd 的关系**未证**（mtime 与 sim_venue 同分钟仅观察） | 现值在册：高；来源：无 |
| `/home/jack/ysc-code/ros1-slam/data/maps/lite3_1007.pcd` | 真机 | `768b576a72eb714f4bcde6586bf67fe64c59c3d8e36dc390d8aa37d954fc6a2b` | 3291502 | 105328317 | 2026-10-17 09:37:59 | 2026-10-07 真机采集（note/02 坑条同名副本清单、note/进度/v7/S1/P3b 与 S3/P6 文档） | 中（无原始采集日志） |
| `/home/jack/ysc-code/ros1-slam/data/maps/lite3_1007_polished.pcd` | 真机 | `aaa09362c5f1aef93d2cbbb36f4b71f42ce32a5c98083f6c379c39cb27146f34` | 386549 | 6184931 | 2026-10-17 09:37:59 | lite3_1007 的 polished 版（note/02 同名清单）；与 real_lite3_20261103/lite3.pcd 同字节 | 中高 |
| `/home/jack/ysc-code/ros1-slam/data/maps/m1_world_synth_v1.pcd` | 仿真 | `a19ff1c5b48fffa6558fa3414584b0150a055ed7d4c2d5be22e40b52809c6e1e` | 16382 | 262300 | 2026-10-27 03:25:43 | M1 合成世界地图（note/02 R1019 使用记录、note/进度/01_批次、R0-02 在册） | 高 |
| `/home/jack/ysc-code/ros1-slam/data/maps/mapped_m1.pcd` | 仿真 | `b9bad7cde5e0108cf4ca6ca9f7416eb81f8c66b7b2c05a1495a45b04c19ed1ca` | 72762 | 1164380 | 2026-11-02 06:00:46 | mapping 产物；与 mapped_m1_gt1 同字节（R0-02、R3-01 far_replay_m1） | 中高 |
| `/home/jack/ysc-code/ros1-slam/data/maps/mapped_m1_gt1.pcd` | 仿真 | `b9bad7cde5e0108cf4ca6ca9f7416eb81f8c66b7b2c05a1495a45b04c19ed1ca` | 72762 | 1164380 | 2026-11-02 06:00:54 | mapping 产物（gt1 变体）；与 mapped_m1 同字节；R0-02 | 中高 |
| `/home/jack/ysc-code/ros1-slam/data/maps/mapped_nist.pcd` | 仿真 | `8537cd2f6a03e0a0f6096239b8db9f9d7a04d61b5e70a26c30cfb4017aaef82f` | 324493 | 5192078 | 2026-11-02 06:26:11 | NIST 场地 mapping 产物；与 mapped_nist_gt1 同字节（R0-02、R3-01 far_replay_nist） | 中高 |
| `/home/jack/ysc-code/ros1-slam/data/maps/mapped_nist_gt1.pcd` | 仿真 | `8537cd2f6a03e0a0f6096239b8db9f9d7a04d61b5e70a26c30cfb4017aaef82f` | 324493 | 5192078 | 2026-11-02 06:26:24 | 同 mapped_nist（gt1）；R0-02 | 中高 |
| `/home/jack/ysc-code/ros1-slam/data/maps/ramp_multi_x10.pcd` | 仿真 | `f0df73612378469e45b787e757a1987e8d6c34316296f4b4f147e81b4decd0b9` | 66814 | 1877780 | 2026-12-02 16:47:26 | ramp_scan10.world（10°）实采融合；**v1 manifest（`c5a40721`，`cloud_to_pcd --frames 10`）** 与 R3-01 NOTES §5 表（spawn -1.0/transform/sha）；现盘 v2 manifest 不含本张 | 高 |
| `/home/jack/ysc-code/ros1-slam/data/maps/ramp_multi_x36.pcd` | 仿真 | `cec831d79ce8e09a9c53e630dfecdbb0c12a47090cabd58b31d8ab168e1adddb` | 218894 | 6230367 | 2026-12-02 19:06:38 | ramp_capture_manifest（spawn -3.6/transform/sha） | 高 |
| `/home/jack/ysc-code/ros1-slam/data/maps/ramp_multi_x40.pcd` | 仿真 | `3b61a58e15764c430ad1d16355e12a23cd0c9656d8ad04c72e3931d666dc0ece` | 118297 | 3368039 | 2026-12-02 16:35:57 | **v1 manifest（`c5a40721`，`--frames 10`）** 与 R3-01 NOTES §5（spawn -4.0/transform/sha）；现盘 v2 manifest 不含本张 | 高 |
| `/home/jack/ysc-code/ros1-slam/data/maps/ramp_multi_x48.pcd` | 仿真 | `f6f04326df9336187e4f7a2149c16e1fcab11c178ef2db44c496180dbadf5a20` | 297325 | 8468414 | 2026-12-02 19:08:15 | ramp_capture_manifest（spawn -4.8/transform/sha） | 高 |
| `/home/jack/ysc-code/ros1-slam/data/maps/ramp_multi_x50.pcd` | 仿真 | `7c99ce0992fb7043f29b1ddeea2dab219c52ce0b5cb779b50317fd2a94a81a55` | 154817 | 4409792 | 2026-12-02 16:49:18 | **v1 manifest（`c5a40721`，`--frames 10`）** 与 R3-01 NOTES §5（spawn -5.0/transform/sha）；现盘 v2 manifest 不含本张 | 高 |
| `/home/jack/ysc-code/ros1-slam/data/maps/ramp_scan10_multi.pcd` | 仿真 | `f15299585a72058cfa1f44ac8c4f5bb6f0690b2dad00ebc6a73ca067f718fb5c` | 176269 | 5008306 | 2026-12-02 16:32:11 | ramp_capture_manifest（spawn -2.6/transform/sha）；证据副本另存 ramp_band（R3-01 NOTES §5） | 高 |
| `/home/jack/ysc-code/ros1-slam/data/maps/ramp_scan10_sensor.pcd` | 仿真 | `26d30b3f3cdbdadaa1f0c7009c5058b892bf97d8f1b51ae29874d7073c2757d9` | 8801 | 249159 | 2026-12-02 13:21:59 | R3-03 证据（2026-12-02）ramp 地图消费者试验采集 8801 点，未登记为资产（R3-03 NOTES L289/297） | 高 |
| `/home/jack/ysc-code/ros1-slam/data/maps/real_lite3_20261103/lite3.pcd` | 真机 | `aaa09362c5f1aef93d2cbbb36f4b71f42ce32a5c98083f6c379c39cb27146f34` | 386549 | 6184931 | 2026-11-02 19:23:21 | 路径日期 2026-11-03；内容与 lite3_1007_polished 同字节（aaa09362） | 中高（字节等同；采集记录未见） |
| `/home/jack/ysc-code/ros1-slam/data/maps/sim_accumulated.pcd` | 仿真 | `50fbb0b68022ecad241f659ceca11e73b229320b6bd303b40f1cde5b0c613b78` | 17035 | 380545 | 2026-11-18 15:32:14 | 仿真累积图；R0-02 在册；生成过程记录未见 | 中 |
| `/home/jack/ysc-code/ros1-slam/data/maps/sim_venue.pcd` | 仿真 | `e26cc356af941fce127485d616b19b07117ddac7c0b46c73596f6c22ffbe8e55` | 126752 | 4056315 | 2026-11-26 23:48:28 | sim_venue 仿真世界图（note/02 v7 G8sim、R0-02 在册） | 高 |
| `/home/jack/ysc-code/ros1-slam/data/maps/venue_prior_185k.pcd` | 第三方样例 | `059ae0a68e5fa65d1b3089a1fe779394399698a927156de365f0893a48a7c14e` | 185872 | 5948155 | 2026-10-26 23:10:44 | 导入 venue 先验 185k；与 data/imports 两件同字节（R4-07 C-08） | 高 |
| `/home/jack/ysc-code/ros1-slam/navigation/vendored/20_localization/hdl_localization/data/map.pcd`（符号链接 → ../../../../../data/maps/hdl_localization_map.pcd） | 第三方样例 | `a54b84b564e041d412a429abc8825a9fc8b01c866a361ff3802b2e0d350d9e91` | 2046776 | 49 | 2026-12-07 08:53:54 | **符号链接** → data/maps/hdl_localization_map.pcd（data/maps/README 明示）；内容 sha 同目标 | 高 |
| `/home/jack/ysc-code/ros1-slam/navigation/vendored/20_localization/ndt_omp/data/251370668.pcd` | 第三方样例 | `4c177ea0c660e15754ab35ca82f3d2d20d306c85f4b566be4fa2b6dffa91040b` | 69088 | 1105596 | 2026-10-16 18:58:48 | ndt_omp 上游示例数据（包内 data/ 示例） | 高（上游示例；采集来源未知） |
| `/home/jack/ysc-code/ros1-slam/navigation/vendored/20_localization/ndt_omp/data/251371071.pcd` | 第三方样例 | `a6e9a39042c643284b09763b9aa0a1cec0d741f673854dede1ee43cc9ec5d47f` | 69792 | 1116860 | 2026-10-16 18:58:48 | ndt_omp 上游示例数据（包内 data/ 示例） | 高（上游示例；采集来源未知） |
| `/home/jack/ysc-code/ros1-slam/note/进度/00_专题/00_v9.1_R3-01_证据_2026-12-02/ramp_band/ramp_scan10_multi.pcd` | 仿真 | `f15299585a72058cfa1f44ac8c4f5bb6f0690b2dad00ebc6a73ca067f718fb5c` | 176269 | 5008306 | 2026-12-02 16:34:20 | R3-01 证据副本（R3-01 NOTES §5「多帧合并件随证据入库 ramp_band/」）；与 data/maps/ramp_scan10_multi.pcd 同 sha | 高 |

## 2. `data/maps/lite3.pcd` 专项（按卡面要求）

- 当前 sha256：`047c7257073fb514d8ecc34bbad2f92168c90b9339dcf5dc3c70fc5803916365`
  （POINTS 5543、177,623 B、mtime 2026-11-26 23:48:28）。
- **现值来路待查**：仓内未找到能证明该 5543 点版本来源的记录；不编造来源。
  （可证事实仅到：「R0-02 data_maps.sha256（2026-11-30）已登记此 sha」与「mtime 11-26 23:48」。）
- 历史参照：更早的在册钉值为 `aaa09362…`（= `lite3_1007_polished.pcd`，386,549 点；note/02 v7 期
  坑条与 R1019 前后记录）；两条在册值之间的替换过程**无记录**。
- 与其它地图的关系：与 `sim_venue.pcd`（`e26cc356…`）、`real_lite3_20261103/lite3.pcd`（`aaa09362…`）、
  `lite3_1007.pcd`（`768b576a…`）/`lite3_1007_polished.pcd`（`aaa09362…`）**均未证**；
  mtime 与 `sim_venue.pcd` 落在同一分钟仅属观察，不作证据。

## 3. 同字节簇（交叉证据）

| sha256 | 成员 | 关系 |
| --- | --- | --- |
| `059ae0a6…` | `data/maps/venue_prior_185k.pcd`、`data/imports/venue_prior_185k/map.pcd`、`data/imports/venue_nist_dataset/map/map.pcd` | 三件同字节（R4-07 债 O C-08：两 imports 各 5.67 MiB 同内容） |
| `b9bad7cd…` | `mapped_m1.pcd`、`mapped_m1_gt1.pcd` | 同字节 |
| `8537cd2f…` | `mapped_nist.pcd`、`mapped_nist_gt1.pcd` | 同字节 |
| `aaa09362…` | `lite3_1007_polished.pcd`、`data/maps/real_lite3_20261103/lite3.pcd` | 同字节（后者为按日期命名的副本） |
| `f1529958…` | `data/maps/ramp_scan10_multi.pcd`、`note/…/R3-01/ramp_band/ramp_scan10_multi.pcd` | 同字节（后者为证据副本） |
| `a54b84b5…` | `data/maps/hdl_localization_map.pcd`、`navigation/vendored/…/hdl_localization/data/map.pcd`（符号链接） | 链接指向同文件 |

## 4. 备注

- `data/maps/*` 在 `.gitignore:14` 整目录忽略（少数在册件曾显式加白）；本底账以**磁盘实物**为准，不代表 git 跟踪。
- 26 张中仅 8 张被 git 跟踪（imports 2、hdl_localization_map、ramp_scan10_sensor、vendored 3、ramp_band 1）；
  其余 18 张为忽略面资产——交付/迁移时须按本表 sha 逐张核对，勿以 `git ls-files` 计数。
- 分类词表：真机 / 仿真 / 第三方样例 / 来源待查；「上游示例」「导入数据」均归入第三方样例并在依据列注明。
