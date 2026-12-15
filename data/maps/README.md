# data/maps · 目录索引

> 最新更新时间：2026-12-15。本文件就是目录索引：逐目录、逐文件写清状态（活／死／平台引用）、
> 用途与消费者；历史轮次读数在
> `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_map_*/`，本文不复述。
> 本目录在 `.gitignore:14` 整目录忽略，仅下列 tracked 子集入仓；核对以底账 sha 为准，勿用
> `git ls-files` 计数。

## 0. 现状与铁律

- **无 PCD**：`data/maps` 与 `data/imports` 均无 PCD；全仓唯一 PCD 为证据副本
  `note/…/R3-01/ramp_band/ramp_scan10_multi.pcd`（sha `f1529958…`）。新图须按 §8 重新登记。
- **受管判据**：进本目录的文件必须被 registry／launch／测试／工具实际消费，并在 PCD 底账
  （§8）登记 sha／点数／来源与置信度；一次性采集、运行产物不入本目录。
- **legacy 只进不出**：`legacy/` 与 `generated/legacy/` 为死件归档，不参与运行时解析；
  指向旧路径的残余引用（passability 默认底图、`r3_support_routes.py` 等）按缺件失败，属既定
  fail-closed，不得为兼容回连。再启用须按 §8 重新登记，另卡办理。

## 1. 根级

| 文件/目录 | 状态 | 说明 |
| --- | --- | --- |
| `README.md` | 索引 | 本文件 |
| `.gitkeep` | 占位 | 目录标记（tracked） |
| `registry.json` | 活 | 地图注册表，5 条目（§7）；`nav_maps.load_registry`、`fixtures/apps/*.yaml` 的 `map_registry` 指向它 |
| `registry.template.json` | 活 | 注册表模板（同 5 条目占位），新图登记起点 |
| `generated/` | 活描述符目录 | 见 §2 |
| `collections/` | 采集证据区 | 一世界一目录（`<world>_<采集时相>/`：`scan.pcd`＋`manifest.json`＋`bag.pointer`＋`readings/`）；**不进 registry**，bag 外置不入 Git；见 §8 |
| `legacy/` | 死件归档 | 见 §4 |
| `real_lite3_20261103/` | 平台引用·原位 | 真机包，见 §5 |
| `worlds/` | 活（Gazebo 模型） | 见 §6 |

## 2. `generated/`（活描述符）

| 文件 | 状态 | 消费者（2026-12-11 行号） |
| --- | --- | --- |
| `nist_sensor_v1.json` | 活 | registry `nist_sensor` v1；`nav_maps.load_map` 校验 |
| `nist_sensor_v2.json` | 活 | registry v2；`framework/tests/test_navigation_app.py:154,157`、`test_asset_paths.py:83,88`；`fixtures/graphs/graph_3d_gazebo_{far,bt,app,app_safety,app_mapped,loc}.yaml` 的 `map_json` |
| `nist_stairs_120_nav_v1.json`（+`_app.yaml`/`_task.json`） | 活 | registry `nist_stairs_120_nav` v1；app/task 为配套导航入口；由下件 inflate 0.20 m 派生 |
| `nist_stairs_120_s020x170_support.json` | 活 | registry `nist_stairs_120`；`regression/gazebo3d_mapping.py:693` 默认 truth；`a1_3d_combo_matrix.py:20`／`a3d_algorithm_matrix.py:34`／`a5_v8x1_replay.py:109` 默认；console `build_maps_index.py:328`、`maps.json:383` |
| `nist_mapped_v1.json` | 活 | `far/tests/test_native_references.py:29` **硬加载**（缺件即红，无 skip）；`scripts/verify/r3_support_routes.py:51` 加载（其 PCD 已清，脚本面 fail-closed） |
| `v8_m1_hdl_v1.json`（+`_app.yaml`/`_task.json`） | 活（夹具，三件均未追踪 ignored 面） | `local_native/tests/test_support_assoc.py:112`、`test_support_assoc_outlet.py:21`（缺则 SkipTest 8 例）；`fixtures/map_combos/m1_{synth,slam}.json:6-7`；`scripts/verify/p4_nav_hdl.sh:22` 默认 APP |
| `v8_m1_hdl_v2.json` | 活（图谱默认/夹具） | `fixtures/graphs/graph_3d_m2_lio_*.yaml`、`graph_3d_m1_hdl_*.yaml` 的 `map_json` 默认；`fixtures/apps/m2_far_est_r401c.yaml` 声明 `map:{id:v8_m1_hdl,version:2}`（该 registry 条目已随 T-20261211-05 裁剪，app 解析 fail-closed，文件保留供图谱默认与后续重登记） |
| `m2_far_est_v1_task.json` | 活（夹具 task） | `fixtures/apps/m2_far_est_r401c.yaml:8`；`scripts/verify/m2_loop_runner.sh:61-62` |
| `m1_world_v2_v1.json`（+`_task.json`/`_app.yaml`） | 活（2026-12-12 重采转换） | registry `m1_world_v2` v1；源 `collections/m1_world_v2_20261211_165645/scan.pcd`，`map_anchor T=0,0,0.45,0,15°`（pitch 入 `source.uri`）；1 面 + 106 障碍 |
| `m1_world_v1.json`（+`_task.json`/`_app.yaml`） | 活（同上） | registry `m1_world` v1；源 `collections/m1_world_20261211_175756/scan.pcd`；1 面 + 415 障碍 |
| `nist_stairs_120_recol_v1.json`（+`_task.json`/`_app.yaml`） | 活（同上） | registry `nist_stairs_120_recol` v1；源 `collections/nist_stairs_120_20261211_180200/scan.pcd`；10 面（地面＋5 级踏面；多数级分两块、最高一级单块） |
| `nist_stairs_120_s020x170_recol_v1.json`（+`_task.json`/`_app.yaml`） | 旧几何·保留追溯 | registry v1；源旧 collection `…_180449/scan.pcd`（z-scale 0.51 压平几何，**读数已作废**；采集目录已清理，归档存 `/home/jack/ros1-slam-archive/maps/…_180449/`） |
| `nist_stairs_120_s020x170_recol_v2.json`（+`_task.json`/`_app.yaml`） | 活（2026-12-13 踢面恢复重建） | registry v2；源新 collection `…_20261213_222215/scan.pcd`；6 面（地面＋5 级踏面 0.23–1.00 m；`model.sdf` z-scale 恢复 1.0） |
| `legacy/` | 死件归档 | 见 §3 |

## 3. `generated/legacy/`（死件归档，只进不出）

| 文件 | 死因 |
| --- | --- |
| `mapped_m1_v1.json`／`_app.yaml`／`_task.json` | 旧 M1 描述符，零加载者；`fixtures/map_combos/m1_slam.json:3` 仅注文提及历史名 |
| `ramp_scan10_v1.json` | ramp 扫描描述符；`scripts/verify/r3_support_routes.py:86` 点名，但其 PCD 已清（T-05），既 fail-closed |
| `evt_preview_stairs_v1{,_app,_task}` | EVT 预览图，零引用 |
| `m2_far_est_v1_app.yaml` | 旧 app 副本（现役 app 在 `fixtures/apps/`） |
| `v8_flat_full_v1{,_app,_task}`、`v8_flat_r3_v1{,_app,_task}`、`v8_flat_r4_v1{,_app,_task}` | v8 平台早期 flat 图，零引用 |
| `r3_01_ramp/`、`r3_03_nist/`、`r3_03_ramp/`、`r3_03_repro/`、`r3_03_v2/` | R3 迁移期 PCD 派生目录，零引用 |

## 4. `legacy/`（根级死件归档，只进不出）

| 文件 | 死因 |
| --- | --- |
| `lite3.pgm`、`lite3.yaml` | 2D 栅格（2D 栈 R3-06F 已退役）；`passability` 默认底图旧路径 fail-closed；console 索引存在性判空自动跳过 |
| `mapped_m1.json` | 旧 M1 地图残留，零引用 |
| `legacy_deleted_manifest.csv` | 台账：2026-12-11 首轮删 5 张旧仿真运行图 |
| `legacy_deleted_manifest2.csv` | 台账：第二轮 PCD 面清空 21 项 |
| `nist_stairs_120_support.json`、`nist_stairs_120_s020_support.json`、`nist_stairs_120_s020x165_support.json` | 旧 NIST 支撑变体；现役为 `generated/…_s020x170_support.json` |

## 5. `real_lite3_20261103/`（平台引用真机包，原位零改动）

- 内容：`registry.json`（包内注册表）、`lite3_real_v1/v2/v4` 各 `json/_app.yaml/_task`（v4 另有
  `_live_task`）、`lite3.yaml`、`env_inventory.txt`、`m2_stage_b.log`、
  `nist_stairs_120_s020x170_support.json`（支撑图副本）。
- 消费者：`navigation/platform/nav_platform/configs/lite3/lite3_real_3d.app.yaml:9,11`、
  `lite3_real_3d_far.app.yaml:13,15`（`map_registry` 与 v4 task）。
- 未追踪（ignored 面）；**不得移动/清理**，退役须主理人裁定。

## 6. `worlds/`（Gazebo 模型）

| 目录 | 文件 | 消费者 |
| --- | --- | --- |
| `nist_stairs_120/` | `model.config`、`model.sdf`、`meshes/nist_stairs_120.dae`、`materials/textures/plywood256x256.png` | `subprojects/simulation/ws/src/gazebo_sim/worlds/nist_stairs_120_s020x170/model.sdf`（mesh 引用 `model://nist_stairs_120`）；遗留按需 `subprojects/simulation/ws/src/gazebo_sim/launch/nist_stairs_120.launch`（Console 不展示/无栈） |
| `nist_stairs_120_s020x170/` | `model.config`、`model.sdf` | `subprojects/simulation/ws/src/gazebo_sim/launch/nist_stairs_120_s020x170.launch`、`m2_gazebo.launch`、`app_world.launch`（`model_path`）；`fixtures/apps/m2_far_est_r401c.yaml`；`framework/tools/map_from_pcd.py` 默认 |
| `nist_stairs_120_test.world`（根级） | 零引用历史测试 world 残留；未纳入本轮死件归档（worlds/ 保持零改动），候选下轮清理 | — |

## 7. registry 条目对照（`registry.json`；模板 `registry.template.json` 除 `two_level_boxes`
为 v1 外其余一致，label 亦略异）

| map_id | version | path |
| --- | --- | --- |
| `nist_sensor` | 2 | `data/maps/generated/nist_sensor_v2.json` |
| `nist_sensor` | 1 | `data/maps/generated/nist_sensor_v1.json` |
| `nist_stairs_120` | 1 | `data/maps/generated/nist_stairs_120_s020x170_support.json` |
| `two_level_boxes` | 2 | `navigation/platform/nav_platform/contracts/fixtures/map_ml_two_surfaces.json` |
| `nist_stairs_120_nav` | 1 | `data/maps/generated/nist_stairs_120_nav_v1.json` |
| `m1_world_v2` | 1 | `data/maps/generated/m1_world_v2_v1.json` |
| `m1_world` | 1 | `data/maps/generated/m1_world_v1.json` |
| `nist_stairs_120_recol` | 1 | `data/maps/generated/nist_stairs_120_recol_v1.json` |
| `nist_stairs_120_s020x170_recol` | 1 | `data/maps/generated/nist_stairs_120_s020x170_recol_v1.json`（旧几何·保留追溯） |
| `nist_stairs_120_s020x170_recol` | 2 | `data/maps/generated/nist_stairs_120_s020x170_recol_v2.json`（踢面恢复后现役） |

## 8. 登记、底账与历史指针

- **PCD 底账**（26 张历史快照／sha／来源与置信度）：
  `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_map_inventory/01_PCD_INVENTORY.md`。
- **清理与收敛证据**：`evidence_map_cleanup_2026-12-11/`（首轮 5 图）、
  `evidence_map_cleanup2_2026-12-11/`（第二轮 PCD 面清空 21 项）、
  `evidence_maps_tidy_2026-12-11/`（第三轮目录收敛：移动日志／引用面扫描／套件读数；
  含 `L1_独立复核报告.md`：L1 PASS，审 `b324b5a6`＋`42211cf4`）。
- **分类规则**：真机／仿真／第三方样例／来源待查；须有 note／registry／commit 等实物依据，
  不得只按文件名。真机件按来源日期建子目录（如 `real_lite3_20261103/`）；引入件放
  `data/imports/`，不复制进本目录。
- **重新登记标准**：新图到位后须被 registry／launch／测试／工具实际消费，并在底账登记
  sha256／POINTS／字节／来源；禁止把一次性采集/运行产物直接放回本目录。
- **踢面恢复**（2026-12-13，T-20261213-04）：`worlds/nist_stairs_120_s020x170/model.sdf`
  的 mesh scale 由 `1.70 1.70 0.51` 改为 `1.70 1.70 1.0`（.world 文件未改，world sha 不变）；
  新 collection `…_20261213_222215` 重采并重建支撑面图 v2；旧 v1 与旧 place 读数作废、保留追溯。
- **评测链同步**（2026-12-14，T-20261214-02）：`generated/nist_stairs_120_s020x170_support.json`
  面高按 dae 几何重算为 0／0.23／0.43／0.63／0.83／1.03 m（raw z × DAE 节点 scale 0.59 ×
  sdf z-scale 1.0），`source.uri` 改 `z_scale=1.0`，registry 该条 sha 同步；
  `regression/gazebo3d_mapping.py` 的 STEP_LEVELS／CROP.max_z 及 a1／a3d／a5 goal z 一并同步；
  旧真值副本存 `note/进度/00_专题/00_v9.1_NIST-EVAL-CHAIN-EXEC_2026-12-14/`（反控留档）。
- **重采→支撑面图**（2026-12-12，T-20261212-05）：四份 collection 由
  `framework/tools/map_from_pcd.py` 按 manifest 的 `map_anchor`（`T=0,0,0.45,0,15°`，
  Rz·Ry 顺序，pitch 进入 `source.uri`）转成 map 系支撑面图并登记为正式 `map_id`；
  `HDL` 的 `map_name` 默认仍未设置。
- **世界收敛**（2026-12-15，T-20261215-07）：Console 只保留缩放件 `nist_stairs_120_s020x170` 为唯一 NIST 世界/导航夹具；原始 `nist_stairs_120.world` 降 legacy 按需对照（文件保留供复算），`gazebo_sim` 原 9 个 `stair_lab_*` 单变量世界转为离线预检夹具，展示面合并为统一测试场 `test_yard.world`。
- **采集证据区 `collections/`**（2026-12-11 起，MAP-REC-01/02）：按世界重采的 PCD＋manifest＋
  bag 指针三件绑定；`manifest.json` 记世界路径/sha、采集时相、PCD sha/POINTS/字节、
  bag 归档绝对路径/sha/字节与代际指纹；bag 放外部归档（`/home/jack/ros1-slam-archive/maps/`）
  不入 Git；先作为证据，经主理人裁定后才登记为正式 `map_id`。
  现有：`m1_world_v2_20261211_165645`、`m1_world_20261211_175756`、
  `nist_stairs_120_20261211_180200`、`nist_stairs_120_s020x170_20261213_222215`；
  失败轮 `m1_world_v2_20261211_165207_failed_motion`（原件保留）。
  旧 `nist_stairs_120_s020x170_20261211_180449` 已按 T-20261213-04 清理（bag/PCD/readings
  归档于 `/home/jack/ros1-slam-archive/maps/nist_stairs_120_s020x170_20261211_180449/`）。