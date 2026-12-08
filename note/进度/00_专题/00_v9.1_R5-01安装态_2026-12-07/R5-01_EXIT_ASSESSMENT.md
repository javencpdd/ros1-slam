# R5-01 正式出口评估（2026-12-08）

- 任务：`T-20261208-13`；安装代际 `ee805c11…`（identity `fb36267d…`）。
- 依据：`R5-01_RESULT_MATRIX.md`、各 L1 报告与 `evidence_*` 原始日志。
- **判定：R5-01 未达正式出口。** 下列证据成立，但阻塞项未闭合；不接续 R5-02。

## 1. 成功项（有证据）

| 项 | 结论 | 证据 |
| --- | --- | --- |
| 安装态 12 计划矩阵 | 57 PASS / 2 FAIL / 2 NOT_RUN = 61；59 份 import 日志 outside/source_business 全空 | `evidence_matrix_final2/`（代际 10644a56，L1 PASS） |
| 代表加载 | 平台 install-only 6/6、定位 pose_contract、局部 local.contracts | `evidence_install/` |
| M2 运行四工况 | normal/obstacle/cancel/locloss 全 PASS | `evidence_runtime2/3b/3c/`（L1 PASS） |
| G5 活动消费 | 安装包解析 `v8_m1_hdl@2`，注册=实物 `f0cfe4a9…` | `evidence_g5/`（L1 PASS） |
| 门禁 | `dev.py gate` 11 件，ISO rc=1/VCC rc=6 在册，其余 0；gate_chain 同 | `evidence_matrix_final*/`、`evidence_gate_head/` |
| 登记红解释 | execution_known_red 3 ERROR；pose_mux 82 tests OK 但 known_red；map_views R3-03 | 矩阵 §1 |
| SCAN 安装资源 | advanced_param 逐字节副本随装，展开 8/8 PASS | `evidence_scan/`（L1 PASS） |
| TF | localization.tf_negctl/extrinsics 等安装套件 PASS | 12 计划矩阵 |
| lite3 | x86_64 构建目标登记；ARM 实载 NOT_RUN | `README.md` §3 |

- 2026-12-08 补记：B0-4 缺省重复中 Stage A 单次判据 PASS（A④ 0.0021），但
  `lio_loop=15.8 m`、分析口径末端 24.5 m；**该 PASS 不是 LIO 稳定，也不改变本评估的出口判定**。

## 2. 未闭合项与阻塞

| 项 | 当前 | 阻塞 / 责任 / 退出 |
| --- | --- | --- |
| LIO / Stage A | 两轮 A④ 2.23%/10.23%；T-20 补采（`2d8b2700…`）raw 0/1,782,894、锚点正确；B0 陀螺契约成立（差≤1.19°），但逐点 `time` 全 0、C16 `curvature=0`；B0-4 缺省重复 A④ 0.0021 PASS 但 `lio_loop=15.8 m`、末端 24.5 m；结论降级为“转向触发、机制未定”；T-26 输入侧 time 已修（代际 `6e2319fc…`，294/294 帧非零），T-27 消费侧 C16 仍 `curvature=0`，同轮 A④ 0.1220/`lio_loop=114.714 m`；T-29 Velodyne 诊断 A④ 0.1213/`lio_loop=54.064 m` 仍发散，B 证伪；T-33 C16 消费 time（vendored 第二例外）后三跑 A④ 0.1182/0.1398/0.1515 FAIL、分析末端 383.6–663.1 m ⇒ **A 不足**；T-38 卡 B 只读 dump（`1c678d77…`）三跑 1 PASS/2 FAIL、A④ 0/0.0882/0.3656，15.977 s 无内部异常，turn 后 `cov_ba`/`cov_grav` 先越界（三跑一致） | 逐点 time 链已修至消费端仍不收敛；零偏/重力协方差先异常但机制未定；调参/进一步输入对照另裁；退出：修后 A④<1% **且** LIO 轨迹与 GT 一致可重复；A④ 单独不足 |
| P4 HDL 四工况 | 安装链 `/hdl_odom` 10 Hz 可起；`place` est_gt 11.8/31.9 m；对齐探针 t+3 接近、t+10/-49 m、t+20/-382 m | HDL 仿真定位发散（同 LIO 族）+ `hdl_gate` 缺失；责任算法/运行门禁；退出：HDL 稳定且 gate 可注入后跑四工况 |
| SCAN 正常 | FAIL：重规划段漂移、dist_end 3872.659 | 与 LIO 同族；责任算法/建图线；退出：稳定到点 |
| SCAN 取消 | 接线 PASS；运动中取消 FAIL | 矩阵口径：warmup 两跑 ACK `1:cancelled`、still_disp **0.5097/0.015 m**（判据 0.01）；cancel1 静止仅证接线，cancel2/3 INVALID；见 `evidence_scan_cancel/SCAN_CANCEL.md`、`R5-01_RESULT_MATRIX.md:115`；退出：ACK、Safety 撤权、运动停稳全证 |
| SCAN 障碍 | INVALID（T-07 第 2 代，`ee805c11…`）：run6 cloud=map=0；run7 raw=cloud=map=0；同窗 LIO 公里级发散 | 阻塞上移 LIO 转向输入契约（B0）/时戳链；退出：输入修复后同点 raw>0→cloud>0→occ≥20 再判 |
| 独立多层 | NOT_RUN | 场景执行器未接 install，且需登记新窗口；责任 R5-01 运行门禁；退出：登记窗口+执行器接安装产品 |
| FAR 跨层 / Safety 最终授权 / OPN-03 在线 CAP | 待裁/授权 | 按原登记分项；不阻塞其余安装态验证 |

## 3. 交付物与复跑

- 结果矩阵：`R5-01_RESULT_MATRIX.md`（逐项绑定证据/代际）。
- 独立 L1：`L1_REPORT_{install_first,matrix,runtime,scan,stagea,hdl_install,open_scene,pose,g5,final}.md`。
- 关键代际：`ee805c11…`（当前安装态）、`10644a56…`（12 计划）、`23f4d62a…`（首卡/门禁）。
- 复跑：`scripts/verify/r5_install_matrix.sh`、`r5_install_probe.sh`、`m2_loop_runner.sh --product install`、
  SCAN `v_scan_bt.sh`/`v_scan_p4.sh`（`SCAN_WS_SETUP`）、`map_registry_probe.py`、`pose_divergence.py`。

## 4. 2026-12-08 补充证据与提交

- T-20 补采 `4f123140`（代际 `2d8b2700…`）：A1 首帧 RPY≈0、A4 raw 0/1,782,894、
  +15° 锚点校正后 turn 起发散。
- B0 `0272a6b1`（代际 `2d8b2700…`）：B0-1 陀螺成立、B0-2 逐点时戳不成立、B0-3 慢转仍发散、
  B0-4 缺省重复 A④ PASS 但 LIO 15.8/24.5 m；`evidence_lio_turn/B0_READINGS.md`。
- T-07 `946b7e7a`/`a53d2be9`（run5 `2d8b2700…`；run6/run7 `ee805c11…`）：P4 分层诊断 +
  run3–run8 失败原件；run6 cloud=map=0、run7 raw=cloud=map=0；`SCAN_OBSTACLE_INSTALL.md` §3。
- T-26 `ae1950df`：输入侧 `sim_adapter` 逐点 time 落地；T-27 `26be9cfb` 只读评估消费侧；
  T-29 `a462fa80` Velodyne 诊断 A④ 0.1213/`lio_loop=54.064 m` 仍发散，B 证伪，生产未改。
- T-36 `0a088cfc`：HEAD `5b84bc33` 上 `dev.py gate` 11 件，仅 ISO(rc=1)/VCC(rc=6) 在册非零；
  PYST 加 `PYTHONPYCACHEPREFIX` 后 rc=0（P-203）；VCC 全量 42 RED 行/30 对/22 目标，
  新文档 0；见 `GATE_HEAD_C16.md`。
- T-38 `a004b613`（卡 B，note/04 第三例外）：只读 dump 默认关闭；代际 `1c678d77…`、identity `edebd4c1…`；三跑 1 PASS/2 FAIL，15.977 s 无内部量异常，turn 后 0.12–0.84 s 首批持续越界且阶跃排序三跑一致为 `cov_ba1`>`cov_ba0`>`cov_grav1/0`；不调参、出口未变；`evidence_lio_internal/READING.md`。
- T-33 `eae1b172`+`f0a8c8a6`（vendored 第二例外，note/04 登记）：C16Handler 消费逐点 time；
  代际 `f54652f5…`、identity `797c0b1a…`，Stage A 三跑 rc=1、A④ 0.1182/0.1398/0.1515 FAIL、
  `lio_loop` 113.2/148.7/199.7 m；C16 路径实载但 **A 不足**，转向后发散不变；
  `evidence_lio_c16/READING.md` 与两轮 L1 报告。后续 LIO 内部/时序语义需主理人新授权另卡。
- 这些批次只改判读/阻塞/证据，不改判据、阈值、生产件；不改变本评估“未达正式出口”。

## 5. 边界

- 仿真结果不构成真机许可；ARM 实载 NOT_RUN。
- 未 push；后续只在本评估解除对应阻塞后重评正式出口。