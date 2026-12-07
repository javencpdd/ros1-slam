# R4-07G 债 O 29 项逐项签认审阅单（2026-12-07，修正版）

- 用途：满足 note/08 债 O 出口“29 项逐项标注 已处理 / 不做+理由”。**本单待主理人逐项勾选后方可回写台账。**
- 依据：审计候选清单 TSV（原文）、R4-07F 机械复算、S0–S5 实施记录。
- 口径：有明确路径 token 的条目按当前 glob 命中判定；**叙述性/无路径条目一律“需人工复核”，不自动视为已处理。**

| 编号 | 风险/批次 | 候选路径（原文） | 建议动作（原文） | 复算命中 | 首条命中 | 拟处置 | 勾选 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-01 | 低/S1 | `note/进度/v8/M5/26-11-22/evidence/bt_cancel_gap/probe_*/ros_home/rospack_cache_*（20 件）` | 删除这 20 个缓存文件，保留 probe 目录其余 299 件 | 0 | `` | **已处理**（当前无匹配；S0–S5/不入批覆盖） | ☐ |
| A-02 | 低/S1 | `note/进度/v8/M6/26-10-26/sim_R662/execution-*/dual_stage.py（14 件）` | 每个 execution 保留结果，脚本副本收敛为一份 | 0 | `` | **已处理**（当前无匹配；S0–S5/不入批覆盖） | ☐ |
| A-03 | 低/S1 | `note/进度/v8/M0/26-10-25/mode3_R633/execution-*/mode3_stage.py 与 probe_r633.py（合计 28 件）` | 同上 | 0 | `` | **已处理**（当前无匹配；S0–S5/不入批覆盖） | ☐ |
| A-04 | 低/S1 | `note/进度/v8/M6/26-10-26/sim_R660/execution-*/sim_stage.py 与 probe_r660.py（合计 24 件）` | 同上 | 0 | `` | **已处理**（当前无匹配；S0–S5/不入批覆盖） | ☐ |
| A-05 | 低/S1 | `note/进度/v8/M5/26-10-27/evidence/R724/dashboard_v3.html 与 dashboard_v5.html` | 留 v5、删 v3，R724 正文补一句指向 | 0 | `` | **已处理**（当前无匹配；S0–S5/不入批覆盖） | ☐ |
| A-06 | 低/S1（最后做） | `175 个 0 字节跟踪件（note/进度 158、ws/src 15、subprojects 2；排除 2 个 .gitkeep）` | 逐目录与 R 正文对表后删；收益 0 字节、只降文件数 | — | `` | **需人工复核**（叙述性条目，无路径 glob；按原建议动作确认） | ☐ |
| A-07 | 低/不入批 | `scripts/__pycache__、ws/src/**/__pycache__、v8_platform/**/__pycache__` | 本地可清，无需入库动作 | 2 | `scripts/__pycache__` | **保留/不做**（仍存在；依原建议动作未执行或后续批次，理由待确认） | ☐ |
| B-01 | 中/S2 | `README.md（根）` | 只改导航：系统结构段补算法层与全局后端开关，入口表补 80_algorithm 与双后端记录 | — | `` | **需人工复核**（叙述性条目，无路径 glob；按原建议动作确认） | ☐ |
| B-02 | 中/S2 | `ws/README.md、note/架构/项目架构与目录.md（仅头部时间戳行）` | 更新两处时间戳（架构件不动正文），ws/README 补拆层后包表 | 2 | `ws/README.md` | **保留/不做**（仍存在；依原建议动作未执行或后续批次，理由待确认） | ☐ |
| B-03 | 中/S2 | `docs/architecture/current-2026-11-13.md、current-2026-11-14.md、current-2026-11-15.md` | 保留 11-15 为唯一当前入口，另两份加「时点快照」眉批（不动正文），docs/README 补三件关系表 | 0 | `` | **已处理**（当前无匹配；S0–S5/不入批覆盖） | ☐ |
| B-04 | 中/S2 | `scripts/verify/gate_chain.txt 头注、scripts/verify/run_gate_chain.sh:15` | 死数改指针式（现读＝grep -cvE），不动成员、不动 rc 语义 | 0 | `` | **已处理**（当前无匹配；S0–S5/不入批覆盖） | ☐ |
| B-05 | 中/S3 | `note/04_配置改动diff.md（3.45 MiB / 8389 行 / 528 段）` | 按版本/年份分卷 + 顶部索引，原字节保留 | 1 | `note/04_配置改动diff.md` | **保留/不做**（仍存在；依原建议动作未执行或后续批次，理由待确认） | ☐ |
| B-06 | 中/S3 | `note/02_问题与坑.md（405 KiB / 2020 行）、note/05_复验作业单.md（690 KiB）` | 先补目录索引，再议分卷 | 2 | `note/02_问题与坑.md` | **保留/不做**（仍存在；依原建议动作未执行或后续批次，理由待确认） | ☐ |
| B-07 | 中/S4（需真人勾） | `note/计划书v3、v4、v5、v6（13 件 0.7 MiB）` | 归档到 archive/legacy_plans/ 并一次性批量改指 | 1 | `note/计划书v3` | **保留/不做**（仍存在；依原建议动作未执行或后续批次，理由待确认） | ☐ |
| B-08 | 中/S4 | `note/进度/00_*_2026-11-0X.md（13 份一次性记录，不含 00_总览.md）` | 移入 note/进度/归档/2026-11/，README 补指针 | 0 | `` | **已处理**（当前无匹配；S0–S5/不入批覆盖） | ☐ |
| B-09 | 中/S4 | `note/进度/v7/S1/SCAN集成（15.3 MiB / 702 件）` | 整体归档到 note/进度/归档/v7_SCAN/，入口留指针 | 1 | `note/进度/v7/S1/SCAN集成` | **保留/不做**（仍存在；依原建议动作未执行或后续批次，理由待确认） | ☐ |
| B-10 | 中/S2 | `note/进度/v8 的 10 个 evidence 目录与 545 份 R*.md` | 生成 evidence 索引（只增不改） | 0 | `` | **已处理**（当前无匹配；S0–S5/不入批覆盖） | ☐ |
| B-11 | 中/S2 | `note/进度/00_总览.md、note/进度/v8/README.md` | 补「当前工作入口」指针到 .ai 卡与 note/架构 的 11-22 四件；不改历史结论 | 2 | `note/进度/00_总览.md` | **保留/不做**（仍存在；依原建议动作未执行或后续批次，理由待确认） | ☐ |
| B-12 | 中/S2（仅登记） | `archive/README.md 与 docker/docker-compose.yml 的 ros-volumes 挂载` | 不动，只列入保护边界 | 1 | `archive/README.md` | **保留/不做**（仍存在；依原建议动作未执行或后续批次，理由待确认） | ☐ |
| C-01 | 高/S5 | `subprojects/simulation/ws/src/Mid360_simulation_plugin/livox_laser_simulation/scan_mode/{avia,horizon,tele,mid40,mid70}.csv（121.5 MiB）` | 待裁定：仓内第三方原件不动，或改 Git LFS / 外置 | 0 | `` | **已处理**（当前无匹配；S0–S5/不入批覆盖） | ☐ |
| C-02 | 高/S5 | `ws/src/20_localization/hdl_localization/data/map.pcd（31.24 MiB）` | 待确认：能否改指 data/maps 注册表地图 | 1 | `ws/src/20_localization/hdl_localization/data/map.pcd` | **保留/不做**（仍存在；依原建议动作未执行或后续批次，理由待确认） | ☐ |
| C-03 | 高/S5 | `ws/src/10_slam/faster_lio/doc/faster-lio.pdf（9.55 MiB）、doc/faster-lio-nclt.png（3.20 MiB）` | 待确认：可外置为文档数据面 | 1 | `ws/src/10_slam/faster_lio/doc/faster-lio.pdf` | **保留/不做**（仍存在；依原建议动作未执行或后续批次，理由待确认） | ☐ |
| C-04 | 高/S5 | `ws/src/20_localization/fast_gicp/thirdparty/nvbio（19 MiB）` | 待确认：先确认 CUDA 是否构建，再定去留 | 1 | `ws/src/20_localization/fast_gicp/thirdparty/nvbio` | **保留/不做**（仍存在；依原建议动作未执行或后续批次，理由待确认） | ☐ |
| C-05 | 高/S5（逐包审批） | `ws/src/30_perception/deeprobotics_local_height_map（63 件）、30_perception/lite3_perception、00_drivers/lslidar_driver、00_drivers/lslidar_msgs、10_slam/pcd2grid` | 待确认：逐包判备选硬件驱动 / 离线工具 / 搁置载体，不删 | 1 | `ws/src/30_perception/deeprobotics_local_height_map` | **保留/不做**（仍存在；依原建议动作未执行或后续批次，理由待确认） | ☐ |
| C-06 | 高/S5 | `ws/src/80_algorithm/v8_algorithm/calibration/flat2d/*.launch（14 份）` | 待确认：属一次性探针还是保留的实验入口 | 0 | `` | **已处理**（当前无匹配；S0–S5/不入批覆盖） | ☐ |
| C-07 | 高/S5 | `62 件 ≥1 MiB 的证据与数据（合计 331.6 MiB，占跟踪字节 62%）` | 待审批：外置数据面 + 仓内留 pointer 与 sha | — | `` | **需人工复核**（叙述性条目，无路径 glob；按原建议动作确认） | ☐ |
| C-08 | 高/S5 | `data/imports/venue_prior_185k/map.pcd 与 data/imports/venue_nist_dataset/map/map.pcd（各 5.67 MiB，同内容）` | 待确认：可否合并为一份并改 registry 绑定 | 2 | `data/imports/venue_prior_185k/map.pcd` | **保留/不做**（仍存在；依原建议动作未执行或后续批次，理由待确认） | ☐ |
| C-09 | 高/保护 | `archive/lite3_task、archive/2026-11-22_lite3_costmap_layers` | 不动（保护边界） | 2 | `archive/lite3_task` | **保留/不做**（仍存在；依原建议动作未执行或后续批次，理由待确认） | ☐ |
| C-10 | 高/保护 | `ws/src/70_bringup/lite3_bringup/launch/mode_sim_teb.launch 与 B 链相关入口` | 不动（保护边界） | 0 | `` | **已处理**（当前无匹配；S0–S5/不入批覆盖） | ☐ |

## 签认区

- 主理人整体意见：☐ 全部按拟处置签认　☐ 部分调整（逐行备注）　☐ 暂不签
- 签署：__________　日期：__________
- 签认后由 qoder 回写 `note/08_技术债台账.md` 债 O 段并更新 R4-07 出口评估；此前 R4-07 保持“部分出口”。
