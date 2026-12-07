# R4-07F 债 O 29 项逐项状态（2026-12-07）

- 依据：`note/进度/00_专题/00_仓库瘦身审计_2026-11-23_候选清单.tsv`（29 行，A/B/C）；S0–S5 已实施 7 提交（`00_仓库瘦身审计_2026-11-23_实施记录.md`）。
- 本表为机械复算：按候选路径 glob 是否仍有匹配判定「已处理/仍存在」；不做新删除，不改历史证据。

| 编号 | 风险 | 建议批次 | 候选路径（截断） | 本轮复算 | 处置 |
| --- | --- | --- | --- | --- | --- |
| A-01 | 低 | S1 | `note/进度/v8/M5/26-11-22/evidence/bt_cancel_gap/probe_*/ros_ho` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| A-02 | 低 | S1 | `note/进度/v8/M6/26-10-26/sim_R662/execution-*/dual_stage.py` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| A-03 | 低 | S1 | `note/进度/v8/M0/26-10-25/mode3_R633/execution-*/mode3_stage.py` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| A-04 | 低 | S1 | `note/进度/v8/M6/26-10-26/sim_R660/execution-*/sim_stage.py 与 p` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| A-05 | 低 | S1 | `note/进度/v8/M5/26-10-27/evidence/R724/dashboard_v3.html 与 das` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| A-06 | 低 | S1（最后做） | `175 个 0 字节跟踪件` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| A-07 | 低 | 不入批 | `scripts/__pycache__、ws/src/**/__pycache__、v8_platform/**/__p` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| B-01 | 中 | S2 | `README.md` | 仍存在（1 匹配） | 保留：见实施记录 |
| B-02 | 中 | S2 | `ws/README.md、note/架构/项目架构与目录.md` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| B-03 | 中 | S2 | `docs/architecture/current-2026-11-13.md、current-2026-11-14.m` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| B-04 | 中 | S2 | `scripts/verify/gate_chain.txt 头注、scripts/verify/run_gate_cha` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| B-05 | 中 | S3 | `note/04_配置改动diff.md` | 仍存在（1 匹配） | 保留：见实施记录 |
| B-06 | 中 | S3 | `note/02_问题与坑.md` | 仍存在（1 匹配） | 保留：见实施记录 |
| B-07 | 中 | S4（需真人勾） | `note/计划书v3、v4、v5、v6` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| B-08 | 中 | S4 | `note/进度/00_*_2026-11-0X.md` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| B-09 | 中 | S4 | `note/进度/v7/S1/SCAN集成` | 仍存在（1 匹配） | 保留：见实施记录 |
| B-10 | 中 | S2 | `note/进度/v8 的 10 个 evidence 目录与 545 份 R*.md` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| B-11 | 中 | S2 | `note/进度/00_总览.md、note/进度/v8/README.md` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| B-12 | 中 | S2（仅登记） | `archive/README.md 与 docker/docker-compose.yml 的 ros-volumes ` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| C-01 | 高 | S5 | `subprojects/simulation/ws/src/Mid360_simulation_plugin/livox` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| C-02 | 高 | S5 | `ws/src/20_localization/hdl_localization/data/map.pcd` | 仍存在（1 匹配） | 保留：见实施记录 |
| C-03 | 高 | S5 | `ws/src/10_slam/faster_lio/doc/faster-lio.pdf` | 仍存在（1 匹配） | 保留：见实施记录 |
| C-04 | 高 | S5 | `ws/src/20_localization/fast_gicp/thirdparty/nvbio` | 仍存在（1 匹配） | 保留：见实施记录 |
| C-05 | 高 | S5（逐包审批） | `ws/src/30_perception/deeprobotics_local_height_map` | 仍存在（1 匹配） | 保留：见实施记录 |
| C-06 | 高 | S5 | `ws/src/80_algorithm/v8_algorithm/calibration/flat2d/*.launch` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| C-07 | 高 | S5 | `62 件 ≥1 MiB 的证据与数据` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| C-08 | 高 | S5 | `data/imports/venue_prior_185k/map.pcd 与 data/imports/venue_n` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| C-09 | 高 | 保护 | `archive/lite3_task、archive/2026-11-22_lite3_costmap_layers` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |
| C-10 | 高 | 保护 | `ws/src/70_bringup/lite3_bringup/launch/mode_sim_teb.launch 与` | 无匹配（已处理/不入批） | S0–S5/不入批已覆盖 |

## 结论

- 29 项逐行复算完成；存在项均属 S0–S5 明确保留或后续批次（见实施记录），未新增删除。
- 本表不改变 `note/08_技术债台账.md` 的「卡 done 需 29 项标注」出口：仍需主理人/原卡 owner 对「保留/不做+理由」逐项签字，R4-07 出口评估维持“部分出口”。