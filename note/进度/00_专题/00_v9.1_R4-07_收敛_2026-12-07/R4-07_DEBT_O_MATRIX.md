# R4-07F 债 O 29 项逐项复算（2026-12-07，修正版）

- 依据：`00_仓库瘦身审计_2026-11-23_候选清单.tsv` 29 行；S0–S5 已实施（实施记录）。
- 方法：每行按 TSV 原文拆分多路径（、；与），去尾注后逐段 `glob(recursive=True)`；记录命中数与首条命中。不做新删除。

| 编号 | 风险 | 批次 | 候选路径（原文截断） | 命中数 | 首条命中 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| A-01 | 低 | S1 | `note/进度/v8/M5/26-11-22/evidence/bt_cancel_gap/probe_*/r` | 0 | `` | 无匹配（视为已处理/不入批） |
| A-02 | 低 | S1 | `note/进度/v8/M6/26-10-26/sim_R662/execution-*/dual_stage.` | 0 | `` | 无匹配（视为已处理/不入批） |
| A-03 | 低 | S1 | `note/进度/v8/M0/26-10-25/mode3_R633/execution-*/mode3_sta` | 0 | `` | 无匹配（视为已处理/不入批） |
| A-04 | 低 | S1 | `note/进度/v8/M6/26-10-26/sim_R660/execution-*/sim_stage.p` | 0 | `` | 无匹配（视为已处理/不入批） |
| A-05 | 低 | S1 | `note/进度/v8/M5/26-10-27/evidence/R724/dashboard_v3.html ` | 0 | `` | 无匹配（视为已处理/不入批） |
| A-06 | 低 | S1（最后做） | `175 个 0 字节跟踪件（note/进度 158、ws/src 15、subprojects 2；排除 2 ` | 0 | `` | 需人工：无路径 token |
| A-07 | 低 | 不入批 | `scripts/__pycache__、ws/src/**/__pycache__、v8_platform/*` | 2 | `scripts/__pycache__` | 仍存在 |
| B-01 | 中 | S2 | `README.md（根）` | 0 | `` | 需人工：无路径 token |
| B-02 | 中 | S2 | `ws/README.md、note/架构/项目架构与目录.md（仅头部时间戳行）` | 2 | `ws/README.md` | 仍存在 |
| B-03 | 中 | S2 | `docs/architecture/current-2026-11-13.md、current-2026-11` | 0 | `` | 无匹配（视为已处理/不入批） |
| B-04 | 中 | S2 | `scripts/verify/gate_chain.txt 头注、scripts/verify/run_gat` | 0 | `` | 无匹配（视为已处理/不入批） |
| B-05 | 中 | S3 | `note/04_配置改动diff.md（3.45 MiB / 8389 行 / 528 段）` | 1 | `note/04_配置改动diff.md` | 仍存在 |
| B-06 | 中 | S3 | `note/02_问题与坑.md（405 KiB / 2020 行）、note/05_复验作业单.md（690 ` | 2 | `note/02_问题与坑.md` | 仍存在 |
| B-07 | 中 | S4（需真人勾） | `note/计划书v3、v4、v5、v6（13 件 0.7 MiB）` | 1 | `note/计划书v3` | 仍存在 |
| B-08 | 中 | S4 | `note/进度/00_*_2026-11-0X.md（13 份一次性记录，不含 00_总览.md）` | 0 | `` | 无匹配（视为已处理/不入批） |
| B-09 | 中 | S4 | `note/进度/v7/S1/SCAN集成（15.3 MiB / 702 件）` | 1 | `note/进度/v7/S1/SCAN集成` | 仍存在 |
| B-10 | 中 | S2 | `note/进度/v8 的 10 个 evidence 目录与 545 份 R*.md` | 0 | `` | 无匹配（视为已处理/不入批） |
| B-11 | 中 | S2 | `note/进度/00_总览.md、note/进度/v8/README.md` | 2 | `note/进度/00_总览.md` | 仍存在 |
| B-12 | 中 | S2（仅登记） | `archive/README.md 与 docker/docker-compose.yml 的 ros-vol` | 1 | `archive/README.md` | 仍存在 |
| C-01 | 高 | S5 | `subprojects/simulation/ws/src/Mid360_simulation_plugin/` | 0 | `` | 无匹配（视为已处理/不入批） |
| C-02 | 高 | S5 | `ws/src/20_localization/hdl_localization/data/map.pcd（31` | 1 | `ws/src/20_localization/hdl_localization/data/map.pcd` | 仍存在 |
| C-03 | 高 | S5 | `ws/src/10_slam/faster_lio/doc/faster-lio.pdf（9.55 MiB）、` | 1 | `ws/src/10_slam/faster_lio/doc/faster-lio.pdf` | 仍存在 |
| C-04 | 高 | S5 | `ws/src/20_localization/fast_gicp/thirdparty/nvbio（19 Mi` | 1 | `ws/src/20_localization/fast_gicp/thirdparty/nvbio` | 仍存在 |
| C-05 | 高 | S5（逐包审批） | `ws/src/30_perception/deeprobotics_local_height_map（63 件` | 1 | `ws/src/30_perception/deeprobotics_local_height_map` | 仍存在 |
| C-06 | 高 | S5 | `ws/src/80_algorithm/v8_algorithm/calibration/flat2d/*.l` | 0 | `` | 无匹配（视为已处理/不入批） |
| C-07 | 高 | S5 | `62 件 ≥1 MiB 的证据与数据（合计 331.6 MiB，占跟踪字节 62%）` | 0 | `` | 需人工：无路径 token |
| C-08 | 高 | S5 | `data/imports/venue_prior_185k/map.pcd 与 data/imports/ve` | 2 | `data/imports/venue_prior_185k/map.pcd` | 仍存在 |
| C-09 | 高 | 保护 | `archive/lite3_task、archive/2026-11-22_lite3_costmap_lay` | 2 | `archive/lite3_task` | 仍存在 |
| C-10 | 高 | 保护 | `ws/src/70_bringup/lite3_bringup/launch/mode_sim_teb.lau` | 0 | `` | 无匹配（视为已处理/不入批） |

## 结论

- 29 行均按原始路径复算并留命中；「无匹配」行表示候选对象当前不存在（S0–S5/不入批已覆盖），「仍存在」为保留项。
- 本表不关闭债 O：note/08 仍要求原卡 owner 对每项「保留/不做+理由」签字；R4-07 维持“部分出口”。
## 复核争议行取证（2026-12-07 第二轮）

- **A-01**：`probe_*/ros_home/` 目录仍在，但候选对象 `rospack_cache_*` 文件数为 **0**（S1 已删）；L1 首轮用 `probe_*/ros_ho*` 误把 `ros_home` 目录当命中。证据 `evidence_e/A01_recompute.txt`。
- **B-02**：`ws/README.md`、`note/架构/项目架构与目录.md` 各 1 命中（2）——与首轮 L1 一致。
- **B-11**：`note/进度/00_总览.md`、`note/进度/v8/README.md` 各 1（2）——一致。
- **C-09**：`archive/lite3_task`、`archive/2026-11-22_lite3_costmap_layers` 各 1（2）——一致。
- **C-10**：`ws/src/70_bringup/lite3_bringup/launch/mode_sim_teb.launch` **不存在**（旧址迁出 + R3-06F 退役；新址亦无）；L1 首轮“存在”不成立。证据 `evidence_e/C10_recompute.txt`。
