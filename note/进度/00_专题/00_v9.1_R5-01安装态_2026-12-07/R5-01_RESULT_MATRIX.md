# R5-01 结果矩阵（安装态，2026-12-08）

> 最新更新时间：2026-12-15

- 任务：`T-20261208-02`（终版汇总）；前置 T-69/T-70/T-71/T-20261208-01。
- **被审实现提交**：`b638d61a985a6efc3668af940f2143528cc01dac`；本文档提交时 HEAD
  `4573151a`（仅 SCAN L1 文档）。
- **安装代际**：`10644a56558e95810172590200be98b96b1d475de985c7f147eb6930fd812678`
  （identity `e7662526…`；由 83f2518e/b638d61a 正式重建，symlinks=0）。
- 早期代表/M2 证据绑定 `23f4d62a…`（identity `cb0afd77…`）；两代差异为 SCAN
  `70_scan.launch` 默认值与其 `scan_advanced_param_base.xml` 资源，矩阵已在 10644a56 复跑。
- **2026-12-08 最新代际**：C16 后 `f54652f5…` 见 `MATRIX_INSTALL_f54652f5.md`；
  卡 B 后 `1c678d77…`（dump 默认关）见 `MATRIX_INSTALL_1c678d77.md`；两者 12 计划
  均 57/2/2、M2 四工况全 PASS。HEAD 门禁串见 `GATE_HEAD_C16.md`（仅 ISO/VCC 在册非零）。
- 证据根：`evidence_install/`、`evidence_build/`、`evidence_matrix_final/`、
  `evidence_matrix_final2/`、`evidence_gate_head/`、`evidence_runtime{2,3b,3c}/`、
  `evidence_scan/`、`evidence_stagea/`、`evidence_hdl_install/`、`evidence_hdl_probe/`、
  `evidence_scan_cancel/`、
  `evidence_flypoint/`、`evidence_flypoint_open/`、`evidence_flypoint_raw/`、
  `evidence_lio_cause/`、`evidence_lio_capture/`、`evidence_lio_turn/`、
  `evidence_scan_obs/`、`evidence_pose/`、`evidence_g5/`、`evidence_p4_probe/`、`evidence_p4_install/`。
- 2026-12-08 追加（T-20261208-22）：T-20 补采（`4f123140`）、T-07 P4 分层诊断
  （`946b7e7a`/`a53d2be9`）、B0 转向输入契约（`0272a6b1`）。三者只用于修订
  LIO/SCAN 障碍的判读与阻塞，不改判据/阈值/生产件；矩阵其它行仍绑定原代际。
  补充证据代际：T-20/B0 为 `2d8b2700…`；T-07 run5 为 `2d8b2700…`、run6/run7 为 `ee805c11…`。

## 0. 证据限定：仿真外参实载未定义（2026-12-09 追加，T-20261209-13）

> **对 §3、§4 中涉 /Odometry/里程计发散的条目，以及 §6、§7、§9–§25 的全部 sim LIO 读数生效
> （对应节标题已标【外参未定义】；§3/§4 的 SCAN 本体结论不在此列）。**
> 修复前的 `m1/m2_mapping.launch` 用 `<param value="[…]">` 设零外参；roslaunch `auto` 类型
> 把该值存成**字符串**，faster_lio `nh.param<std::vector<double>>` 读不到而回退空 vector，
> `MatFromArray` 越界读 ⇒ 每次运行的 `offset_R_L_I/offset_T_L_I` 是进程堆残留的**未定义值**
> （T-20261209-12 回放诊断实证：最坏情形 2761 点全 NaN、降采样塌成 1 点、300 次
> `Too few points`；launch 参数组合不同则堆布局不同，跑次间可能落在不同值）。
> 因此上列各节的 under/漂移/effect/残差/lio_loop **只具同一 launch 配置内的相对可比性**，
> 跨卡、跨轮、与真机之间不可比。外参敏感度实测（回放，同二进制同数据）：零外参 under 1.26°，
> 工厂外参（T=[-0.011,-0.02329,0.04412]，差 4.4 cm）2.45°（`evidence_offline_bag/`）。
> 修复：2026-12-09 `m1/m2_mapping.launch` 改用 `<rosparam>` YAML 列表（语义不变 R=I、T=0），
> 新代际 `05314210…`；安装态基线重跑与读见 `evidence_extrinsic_fix/`。
> 另：§10–§25 里以 under 作主判据的条目，其口径于 2026-12-10 由 T-20261210-01 改造并裁定——
> **under（legacy/locked）不得作机制判据**（见 §26），相关判定降为历史读数。
> 本节只加限定，不改历史读数与判定。

## 1. 12 计划安装态矩阵（`evidence_matrix_final2/`）

| 计划 | verdict | PASS | FAIL | NOT_RUN | 套件 |
| --- | --- | --- | --- | --- | --- |
| mapping | PASS | 9 | 0 | 0 | 9 |
| localization | PASS | 7 | 0 | 0 | 7 |
| global_planning | PASS | 6 | 0 | 0 | 6 |
| local_planning | FAIL | 4 | 2 | 0 | 6 |
| tracking | PASS | 1 | 0 | 0 | 1 |
| perception | PASS | 1 | 0 | 0 | 1 |
| terrain | PASS | 1 | 0 | 0 | 1 |
| traversability | PASS | 1 | 0 | 0 | 1 |
| navigation | PASS | 5 | 0 | 0 | 5 |
| safety | PASS | 15 | 0 | 0 | 15 |
| integration | INVALID | 7 | 0 | 1 | 8 |
| map_views | INVALID | 0 | 0 | 1 | 1 |
| **合计** | — | **57** | **2** | **2** | **61** |

- 全部 spec 为 `install_full`，prefix 指 10644a56 install；59 份套件 import 日志
  `outside=[]`、`source_business=[]`（业务代码全落安装树）。
- 对照源矩阵 **58/2/1**：唯一差异 `integration.build_entrypoints` 为源码 build 入口
  套件，安装场景 NOT_RUN；`map_views.views` 两侧同为 R3-03 NOT_RUN。
- 登记红（`evidence_matrix_final2/local_planning.out`；明细见
  `evidence_matrix_final/red_verbose.out`，后者为 15:10 代际记录，其 `pose_mux` 旧文案
  以 final2 为准）：`local.execution_known_red` 27 tests、**3 ERROR**
  （E_LOCAL_SUPPORT；原 6 FAIL 未复现，成分漂移）；`local.pose_mux` **82 tests OK**
  但 known_red 恒记 FAIL；`map_views` 未跑，原因 R3-03。

## 2. 代表加载与无源码（`evidence_install/`）

- 平台 install-only 冒烟 A–F 6/6；定位 `pose_contract`、局部规划 `local.contracts`
  PASS；`outside/source_business` 全空。
- 无源码探针：15 个 ROS 包落 install；CSV sha256 `aa486c66…`；`nav_platform`、
  `map_service`、`navigation_localization`、`support_map`、`local_native` 全落 install。
- lite3：I-5 代际 `2f3932ad…` 按 x86_64 构建目标登记；**ARM 实载 NOT_RUN**。

## 3. 运行级（M2 安装产物）　【外参未定义适用项：见 §0】

| 工况 | 结果 | 关键读数 | 证据 |
| --- | --- | --- | --- |
| normal | **PASS** | 终点 0.0061 m（tol 0.15）、停稳、cmd 0 | `evidence_runtime2/normal_r1` |
| obstacle | **PASS** | 真实障碍 81 帧、零穿透、清障后 0 位移 | `.../obstacle_r1` |
| cancel | **PASS** | ACK 0.061 s、200 采样 0 非零、新任务 0.4418 m | `.../cancel_r1` |
| locloss | **PASS** | 1 s 归零、5 s 持续零、恢复 10 s 不复动 | `.../locloss_r1` |

- 安装树派生复跑：normal 0.0192 m（3b）、cancel ACK 0.061 s / 202 采样 0 非零（3c），
  `runtime_identity.txt` 显示 app_runner/launch/各节点均 install。
- 中间轮 `evidence_runtime3b/cancel_r1` 首跑 **FAIL**（`cancel_ack=false`，残留进程干扰）；
  清理后 3c 复跑 PASS，失败记录保留不改，最终读数以 3c 为准。
- P4：`p4_judge` 在历史完整根实跑 **1 PASS / 3 未通过**（rc=1），仅证明判定器入口。
  **安装态 P4 HDL 组合 NOT_RUN**；M2 四工况覆盖同类正常/障碍/定位失效/取消判据。
- P4 障碍（T-07 第 2 代，代际 `ee805c11…`）：P4 harness 已加 raw/cloud/map 三层计数与注入回读；
  `run6_diag` 判 INVALID——注入点 `cloud_near=0、occ_pts_near=0`（run6 尚无 raw 层）；
  `run7_diag` 补 raw 层后同为 0；两跑均 `goal_delivered=True`、首规 120 点、`restore_delta_m=0.0`；
  同窗 `/Odometry` 已漂到 `-784/-1039/-1685 m`（run5 在 `2d8b2700…` 更早到 `-19956/-2812 m`）。
  **P4 输入不可证，阻塞上移到 LIO 转向输入契约（B0）**；未写 PASS/FAIL，证据 `evidence_scan_obs/run{3..8}_diag/`。

## 4. SCAN 安装态（`evidence_scan/`，代际 10644a56）　【外参未定义适用项：见 §0】

- 资源修复：`advanced_param.xml` 逐字节副本随 `lite3_scan` 安装；安装态展开
  **8/8 PASS**。
- 实载：三工况 Gazebo 均从 install 加载扫描 CSV；节点 7/7。
- 工况：正常 **FAIL**（重规划段持续漂移、dist_end 3872.659）、取消 **FAIL**
  （无 ACK、停后位移 0.4983 m）、定位失效 **PASS**（3.572 s 归零/0 m）、
  障碍 **NOT_RUN**（未证注入进入栅格）。
- 登记缺口：SCAN 里程计/规划发散、无取消 ACK 消费者、障碍输入未证、
  plan_manage 无 install 规则（launch 仍未随装）、`scan_bt_bridge` 无 cancel 分支。
- **2026-12-10 复跑以 §29 为准读**：正常工况已在最终干净代际 `8139fc47…`（identity `39cb9f21…`、
  提交 `c52b5ca0`）按原判据 **PASS**（`dist_end_m=0.072`、`arrived=true`、`reached_s=31.29`）；
  本节「正常 FAIL / dist_end 3872.659」为 2026-12-08 历史读数（代际 10644a56），原文保留不改。
  取消/定位失效/障碍各行读数未变。

## 5. 最终门禁

- `dev.py gate`：11 件，非零 2 件 → **ISO(rc=1)** 在册已知态、**VCC(rc=6)** 在册基线；
  其余 9 件 rc=0。
  - 初跑：`evidence_matrix_final/dev_gate.out`，2026-12-07 15:10，代际 23f4d62a。
  - HEAD 复跑（b638d61a 触及 `syn_face` 内脚本后）：`evidence_gate_head/dev_gate_head.out`，
    2026-12-07 17:17，提交 0d61f617，读数同（PYST 69 件全过）；首跑 PYST rc=123 为
    只读挂载下 `py_compile` 写缓存失败，非语法失败，处置见同目录 `README.md`。
- `gate_chain`：同读数（`evidence_matrix_final/gate_chain.out`）。
- `p4_judge`：历史根 rc=1（见 §3），安装态未跑。

## 6. 出口判定与阻塞　【外参未定义：见 §0】

**R5-01 未达正式出口。** 已完成安装态矩阵、代表加载、M2 四工况、SCAN 安装资源与
三工况取证，以及 Stage A 安装态实跑（接线 PASS、验收 FAIL）；下列项仍缺证据或裁决：

| 项 | 状态 | 阻塞 / 责任 / 退出条件 |
| --- | --- | --- |
| P4 HDL 组合 | NOT_RUN（链通、回归前置未对齐） | `/hdl_odom` 约 10 Hz、零加载/spawn 错误（`evidence_p4_probe`）；P4 安装态两跑 `place` 的 est_gt 偏 **11.829/31.951 m**；对齐探针显示 HDL 初值 t+3 接近 (3.43,2.25)、t+10/-49 m、t+20/-382 m 发散 ⇒ 阻塞为 **HDL 仿真定位发散**（同 LIO 族）+ `hdl_gate` 缺失（`evidence_p4_install/P4_INSTALL_ATTEMPT.md`）；退出：HDL 定位稳定后跑四工况（`hdl_gate` 已由 T-44 验证可起/切/恢复，gate 缺失项关闭：`../00_v9.1_hdl_gate隔离_2026-12-08/README.md`，locloss 读数仍 INVALID 见 §8）；2026-12-10 装配旧视图修复结果见 §30；HDL 发散阻塞未解除。 |
| Stage A / LIO | FAIL（安装接线 PASS；结论降级为“转向触发、机制未定”） | 两轮 10/11：A④ 2.23%/10.23%、LIO 14.7/79.4 m；开阔场景仍 9.73/10.09%。T-20/B0（`2d8b2700…`）补采：输入 raw 0/1,782,894 点、15° 锚点正确；陀螺契约成立（差 1.19°/0.65°），但逐点 `time` 全 0 且 C16 deskew 时间 `curvature` 硬置 0；锚点校正后发散从 turn 起。B0-4 缺省重复 A④ 0.0021 PASS 但 `lio_loop=15.8 m`、分析末端 24.5 m ⇒ **A④ PASS 不能当 LIO 稳定**。T-26 已修输入侧：`sim_adapter` 透传逐点 `time`，代际 `6e2319fc…` 的 Stage A 采到 **294/294 帧 time 非零（0.00584–0.094495 s）**；但 T-27 确认消费侧 C16Handler 仍 `curvature=0`，同轮 A④ **0.1220 FAIL**、`lio_loop=114.714 m`。T-29 已做 Velodyne 诊断（temp 副本，生产未改）：A④ **0.1213 FAIL**、`lio_loop=54.064 m`（C16 为 114.714 m），仍几十米级发散，且失去 C16 机体盒 ⇒ **B 证伪**。T-33 已按授权 A 让 C16Handler 消费逐点 time（vendored 第二例外，note/04 登记，`eae1b172`+`f0a8c8a6`）：代际 `f54652f5…` 三跑 A④ **0.1182/0.1398/0.1515 FAIL**、`lio_loop` 113.2/148.7/199.7 m、分析末端 383.6/411.7/663.1 m；C16 路径实载（`lidar_type 4`、C13 盒回执、`In num≈2734`）且 time 逐帧非零 ⇒ **A 不足**，turn 后失一致不变。T-52：首持续异常均在 GT 转起后 **0.145–0.232 s**（yaw −0.54..−1.01°、位置 0.051–0.094 m），最早直接证据在扫描-地图更新侧（IMU/deskew/丢帧/饥饿/先兆排除）；T-53 2.4 m：首秒亏损放大 3.6–5.6×、首异常 +0.085..+0.179 s，地图/历史混杂仅证敏感；T-54：pre 随 IMU（复演 ≤0.22°/扫描）、首秒 Σd_yaw **−2.92°**；T-55 time 清零：Σd −2.06°（仅减约 **29%**）且整段更差（54.2 m/A④ 31%）；T-56：GN corr **0.941**、同号 23/24、Σgn 占 **58%**（首秒 73%）；T-57 阈值 0.05：Σd −3.36 vs −2.23、effect −59.8、loop 20.4→80.5，更差、转选项 2；T-58：首秒 Σd −3.974°、valid −1.705°、stale（valid_corr 拒绝仍入选）−2.060°、平面拒绝若入选 −75.4°（§18）。退出：LIO 内部/时序语义需主理人新授权后另卡，修后 A④<1% **且** LIO 轨迹与 GT 一致可重复；T-48 三跑补测（A④ 0.1535/0.1334/0.1377）定位相位速度阶跃脉冲与 G 契约成立，单变量臂 B（速度加速度限幅）待批——见 §9 |
| G5 | PASS（活动消费链） | 代际 `ee805c11…`、提交 `ac554282`、L1 PASS；安装包 `nav_platform/nav_maps` 解析 `v8_m1_hdl@2`，注册/实物 sha `f0cfe4a9…` 一致、task map 同版；全表 9/11 OK，`v8_m1_hdl@1`、`ramp_scan10@2` 为未消费历史偏差，登记数据债不擅改（`evidence_g5/G5_MAP_CONSUMPTION.md`、`L1_REPORT_g5.md`） |
| 独立多层（two_floor） | NOT_RUN | 场景执行器未接 install 产品；离线面已收口，见 §31；运行级仍 NOT_RUN，规划待裁 |
| SCAN 正常 | FAIL（登记缺口） | 里程计/规划发散；修复属 SCAN 行为决策 |
| SCAN 取消 | **PASS（T-45 新代际 legacy/new 双口径；旧代际 FAIL 保留）** | 旧代际 `2d8b2700…`：warmup 两跑 ACK `1:cancelled`、still_disp **0.5097/0.015 m**（判据 0.01）FAIL；cancel1 静止仅证接线、cancel2/3 INVALID（T-18，`evidence_scan_cancel/SCAN_CANCEL.md`）；`1c678d77…` warmup 三跑 0.0746/0.1656/0.6605 m FAIL（§8 T-43）。新代际 `05f0d710…`（identity `983aa134…`，提交 `a4b492b6`）：GT 前置 **0.2713/0.2505 m**、归零 **0.101/0.101 s**、停稳 **0.0/0.0 m**，legacy/new 双口径 PASS；阈值 5 s/0.01 m 未改（测量口径按主理人 2026-12-08 裁定双报）。见 §8；正式换代另裁 |
| SCAN 障碍 | INVALID（安装态第 2 代，blocked） | run6：cloud=map=0；run7：raw=cloud=map=0；两跑 goal/首规/还原正常；同窗 LIO 已公里级发散。见 `SCAN_OBSTACLE_INSTALL.md` §3、`evidence_scan_obs/run{6,7}_diag/`；阻塞上移 **LIO 转向输入契约（B0）/时戳链**；退出：B0/输入修复后同点 raw>0→cloud>0→occ≥20 再判行为 |
| FAR 跨层 / Safety 最终授权 / OPN-03 在线 CAP | 待裁/授权 | 按原登记分项，不阻塞其余安装态验证 |

- 因此不接续 R5-02 技术债终审；后继工作包为 R5-01 运行门禁补齐（P4 HDL、Stage A、
  多层场景）与 SCAN 缺口裁决；G5 已 PASS（`ac554282`）。
## 7. 2026-12-08 LIO/SCAN 补充证据（不改判据）　【外参未定义：见 §0】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| T-20 A1/A4 | 首帧 RPY≈0；raw map 系 `|z|>10` 0/1,782,894 点；15° 锚点正确 | 输入无位置野值；`4f123140`；`evidence_lio_capture/run1/` |
| B0-1 陀螺 | 转向窗积分差 **1.186° / 0.645°**（缺省/慢转） | 契约成立；`0272a6b1` |
| B0-2 逐点时戳 | turn 帧 `time` 全 0；C16Handler `curvature=0` | **契约不成立**；`pointcloud_preprocess.cc:219` |
| B0-3 慢转 | turn 指令 0.6→0.3 后仍发散（锚点 15° 末端 618.1 m；`lio_loop` 175.557 m） | 单靠降速不收敛；`run2_slow/turn_probe.diff` |
| B0-4 缺省重复 | A④ 0.0021 PASS，但 `lio_loop=15.8 m`、分析末端 24.5 m | A④ 不能单独充当 LIO 健康门；`evidence_lio_turn/B0_READINGS.md` |
| T-26 输入侧 time | `6e2319fc…`：294/294 帧非零，0.00584–0.094495 s；selfcheck PASS | 输入侧已修；`ae1950df`；`evidence_lio_time_input/READING.md` |
| T-27 消费侧 | C16 仍 `curvature=0`；同轮 A④ 0.1220、`lio_loop=114.714 m` | Velodyne 布局同形但失 C16 盒；A/B 待裁；`26be9cfb` |
| T-29 Velodyne 诊断 | A④ **0.1213 FAIL**、`lio_loop=54.064 m`；time 295/295 非零 | B 证伪；生产未改；`a462fa80`；`evidence_lio_velodyne/READING.md` |
| T-33 C16 消费 time（A） | 代际 `f54652f5…`、identity `797c0b1a…`；三跑 A④ **0.1182/0.1398/0.1515 FAIL**、`lio_loop` 113.2/148.7/199.7 m、分析末端 383.6/411.7/663.1 m；time 290–297/290–297 非零；A③ 与退净全 PASS | 例外已装载实跑但 **A 不足**，turn 后发散模式不变；`eae1b172`+`f0a8c8a6`；`evidence_lio_c16/READING.md` |
| T-38 卡 B 状态 dump | 代际 `1c678d77…`、identity `edebd4c1…`；三跑 1 PASS/2 FAIL（A④ 0/0.0882/0.3656，末端 89/128/313 m）；15.977 s 处无内部量异常（最大 \|z\| 1.8–3.0）；turn 后 0.12–0.84 s 首批持续越界，阶跃排序三跑一致 `cov_ba1`>`cov_ba0`>`cov_grav1/0` | 只读 dump、默认关闭、不调参；零偏/重力协方差先异常，机制仍未定；`a004b613`；`evidence_lio_internal/READING.md` |
| T-07 P4 | run6 cloud=map=0；run7 raw=cloud=map=0；同窗 LIO 公里级发散（`ee805c11…`） | P4 行为判据未成立，blocked；`946b7e7a`、`a53d2be9` |

- 卡 B 方向：B0-2 失败后，输入侧（T-26）与消费侧（T-33）逐点 time 链均已落地；
  C16 消费后 A④ 三跑仍 FAIL ⇒ 发散主因不在“逐点 time 未消费”。T-38 已按授权输出内部量：
  15.977 s 无内部异常，turn 后 `cov_ba`/`cov_grav` 先越界（三跑一致），位置误差随后。
  仍不能区分“输入加速度在转向时不成立”与“LIO 模型/可观测性退化”；调参或进一步输入
  对照需主理人另裁，本线不自行开工。
- 本表不改变 §1 的 57/2/2=61；Stage A/SCAN 障碍仍不计入 PASS。

## 8. 2026-12-08 SCAN 取消修正与 hdl_gate 证据（不改判据）

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| T-43 SCAN 取消诊断 | 代际 `1c678d77…` install；warmup 三跑 FAIL：3.607 s/0.0746 m、0.0 s/0.1656 m、0.001 s/0.6605 m；取消后 SCAN 仍出 0.16–0.30 m/s 1.3–5.2 s，三跑均收到悬停重规划 `traj_id=2`（+0.62~2.17 s）；mux 逐帧跟随无责；探针 vx-only 锁存/LIO 漂移（0.25–0.26 m/3 s）放大读数；桥 hover 目标回清 `cancelled` | 分层归因：位移来源＝SCAN 层；L1 三轮 PASS；`b45a2f58`；`../00_v9.1_SCAN取消停止链_2026-12-08/DIAG.md` |
| T-44 hdl_gate | 合成源注册模式（`/hdl_odom_raw→/hdl_odom`）：起 10 Hz/切 0 帧且源推进 50/恢复 10 Hz，PASS；真实 HDL 链 attach（`mode_sim_hdl`，`/hdl_odom` 9.97 Hz sim 钟；该 launch 无 raw 话题，标注用 `/hdl_odom→/hdl_odom_gated`）：三态 PASS；locloss **INVALID**（本链无 BT/mux、`/cmd_vel` 无消息、无 `localization_ok`，`/sim/odom_gt` 50 Hz 在） | 代际身份与 gate 状态绑定落盘；不代表 HDL 四工况；L1 PASS；`637b8347`；`../00_v9.1_hdl_gate隔离_2026-12-08/README.md` |
| T-45 SCAN 取消修正 | 新代际 `05f0d710…`（identity `983aa134…`）；mux 八源（cancel priority 2，`/lite3/safety/cancel_cmd_vel`）；桥取消期 20 Hz 零速至显式新任务、hover 不再自解锁；warmup 两跑 GT 前置 0.2713/0.2505 m、归零 0.101/0.101 s、停稳 0.0/0.0 m，legacy/new 双口径 PASS；mux 日志 `scan_planner -> cancel`，`/cmd_vel` 0.1 s 归零而 `/scan_planner/cmd_vel` 仍 0.3 m/s 约 1–3.3 s；阈值 5 s/0.01 m 未改 | 测量口径按主理人 2026-12-08 裁定修正并双报；legacy 假 PASS 登记为已知限制；旧 mux 判件对新表报红、新判件 9 项全过；L1 PASS；`a4b492b6`；`../00_v9.1_SCAN取消修正_2026-12-08/README.md` |

- 本表不改变 §1 的 57/2/2=61；`05f0d710…` 不是本矩阵的在册代际，正式换代须另裁。
- P4 HDL 组合的阻塞收窄为 **HDL 仿真定位发散**（gate 项已关，T-44）；HDL 四工况仍未跑。
- SCAN 障碍（T-07）、Stage A/LIO 维持原登记；本表不新增 PASS。

## 9. 2026-12-08 T-47/T-48：转向 IMU 输入实测与候选（不改判据）　【外参未定义：见 §0】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| T-47 陀螺比较订正 | 旧口径 −3.280%/−3.264%；按运行时 `base_link→rslidar=Ry(15°)` 转 base 后 **+0.114%/+0.144%**（内部窗 +0.152%/+0.201%）；URDF+数据+正反控三证 | **投影伪差**，T-47 候选①撤销；`61645576`；`evidence_lio_stagea_imu/GYRO_FRAME_ADDENDUM.md` |
| T-48 Stage A 加速度补测 | 三跑 A④ **0.1535/0.1334/0.1377 FAIL**（fly 13–15%）；活动发布端=Gazebo IMU 插件（`sim_adapter --no-imu`、无第二发布者）；首 bundle **G/\|mean_acc\|=0.9998/0.9996**；干净段与 GT 比力模型逐相位残差均值 ≤0.09 m/s² | 初始化 G 契约成立；`7925206`；`evidence_lio_stagea_imu/README.md` |
| 可重复输入异常 | 每相位切换后 **3–79 ms 单帧 ~100 m/s²（10g）脉冲**，Δv≈0.50 m/s（三跑全复现）；偶发 100 Hz 振荡仅 run1（acc ±11 m/s²、ω_y ±0.087） | 载体瞬时改速候选；**未见可重复传感器数据错误** |
| 时序 | 转向脉冲（距相位起 +3/+8/+4 ms）→ 局部 0.15 m +0.03～0.09 s → cov_ba/grav 首持续 **+0.83～0.87 s** | 输入脉冲最早；协方差异常不早于输入 |
| 决策 | 提交单变量对照：载体速度**加速度限幅斜坡**（a_max≈1.0 m/s²），臂 B 三跑 对照臂 A（run1–3 已备）；未执行、未动 LIO 参数/外参开关/判据 | **待主理人批准**；`77e1464`；L1 三轮 PASS |

- 本表不改变 §1 的 57/2/2=61；Stage A 正式关闭条件不变：**A④<1% + LIO/GT 回环一致且连续三轮可重复 + M2 四工况复验通过**。
- **R5-01 仍未达正式出口**；Stage A 下一项＝臂 B（待批），DUT 外参/估计开关属步③另授权。

## 10. 2026-12-08 T-50：仿真 B 组（载体加减速限幅 1.0/1.0）三跑对照　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| B 组代际/配置 | `4806aadd…`（identity `7527e1e1…`）；插件 `liblite3_planar_drive.so` `65f8b6a8…` 含限幅参数；三跑加载行 `lin_accel_limit=1.000 ang_accel_limit=1.000`（仅 /tmp 实验 launch 设参，默认 0 关闭） | 斜坡生效；生产/默认路径不变 |
| 阶跃脉冲 | 相位切换窗 IMU 峰值 **9.9–12.0 m/s²**（A 组 100–112）、单帧 Δv **≤0.060**（A 0.50–0.56）；`spikes≥30` 仅生成落地 1 次 | **脉冲已消除** |
| GT 几何 | 直行 4.85–4.87 m（A 同量）；转向相位 177.0–180.1°；**回程段额外 +10.0° yaw**（角斜坡衰减），回程末点偏轴、`gt_start_end` 0.67–0.93 m（A 0.49） | 未缩短直行；回程轨迹改变（执行副作用） |
| LIO 结果 | A④ **9.22/8.23/3.39%**（A 15.35/13.34/13.77）；回环误差 **225/120/179 m**（A 575/333/391）；A③ 漂移 0.91/0.67/0.75 | **0/3 过 A④<1%**；仍发散 |
| 内部量 | 无脉冲条件下 turn 后 +1.11/+1.22/+1.14 s 仍出现 cov_ba/grav 首持续异常；偶发 100 Hz 振荡仅 B1（B2/B3 无） | 振荡非必要因素 |

- **判定：消除速度阶跃脉冲不足以恢复定位**；不进入 M2 四工况复验，不改写 Stage A 结论，R5-01 仍未达正式出口。
- 混杂已登记：B 回程额外 10° 旋转/斜飞（若需严格「同一段 180°」需另裁提前释放变量）；B1 偶发振荡。
- 下一观测（另授权）：纯直线段漂移判定；B+逐点 time 消费（deskew 开）；外参/估计开关（算法线）。
- 证据：`evidence_lio_armB/README.md`、`runB{1,2,3}/`、`ab_compare.json`、`generation_identity.txt`；L1 见该目录报告。

## 11. 2026-12-08 T-51：固定对齐复算与纯直行三跑（不改判据）　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| 复算口径 | 运动前静态窗一次对齐（含 `base_to_rslidar` t=0.34、pitch 15° 与 `camera_init` 15° 锚点），整段沿用；误差=GT 航向系 lon/lat/vert/yaw；持续偏差=0.15 m 连续 5 帧 | 先前 tan15° 伪垂向漂移已排除 |
| A/B 直行段 | 6/6 跑 max 0.099–0.132 m，无 0.15 越线；A_run1 两段 ~0.5 s 0.10–0.13 m 瞬态（第二段止于转前 0.08 s，转起时 0.120 m）；B_runB1 另有 1.71 s 0.10–0.12 m 瞬态。运动前 LIO 初始化瞬态 0.18–0.47 m 不计入直行判据 | 直行段无持续越线 |
| 转向时间轴 | GT 转起 − turn_cmd：A +2..+8 ms、B +218..+229 ms（角斜坡 0.2 s）；首持续 0.15 m 在 GT 转起后 **+0.515/+0.674/+1.863 s（A）**、**+0.786/+0.689/+1.327 s（B）**，运动开始后至转前无一越线 | 主异常窗口收窄到**实际转动后 0.5–2 s** |
| 纯直行三跑 | 代际 `4806aadd`、限幅 1.0/1.0、wz 指令恒 0；GT 行程 4.85–4.86 m、航向 0.000°、停稳 0.371–0.376 s、保持段位移 0.0000 m、RTF 0.418–0.447 | 机制三跑全 PASS |
| 直行 LIO 结果 | 末点相对位移差 norm **0.049/0.124/0.180 m**；S3 唯一持续越 0.15 m（11.354 s，垂向 −0.137/纵向 −0.115 为主，停车后未回落；另有 6.85–10.16 s 连续 3.3 s >0.10 m） | 2/3 稳定；**直行未复现转向后同量级发散**，1/3 留次生偏差 |
| S3 内部量 | 原始 IMU 静态窗（3.5–4.8 s）逐轴差 ≤0.002 m/s²（输入同源；运动窗 [5.0,6.0] 差异由 out 时刻 4.884/4.910/5.062 s 窗错位造成）；S3 `ba_z` 初始化窗 0.013→0.473/0.506、3.5–4.8 s 均值 0.275、起步窗峰 0.491 m/s²（S1/S2 起步窗峰 −0.034/+0.127）、`grav_x` 2.474（≈14.6°） | 差异在估计器初始化，不在输入；云/deskew 未记录 |

- **判定**：转向后发散可重复（6/6），纯直行 2/3 稳定、1/3 出现 0.15 m 级次生偏差；不成立「无转向即 3/3 稳定」，也不成立「直行可复现同量级漂移」。Stage A 出口未变，不启动 M2 四工况。
- 下一最小验证：GT 转起 +0.5..+2.0 s 原始三件套（IMU/EST/GT）逐帧核对 + 补点云/特征健康记录；直行再加 3 跑估 S3 型发生率。
- 边界：纯仿真；GT 仅评估；未改生产参数/外参/判据；点云原始帧未入探针；`run8_diag/scan.log` 未动。
- 证据：`evidence_lio_straight/README.md`、`runS{1,2,3}/`、`*_est_gt_align.json`、`generation_identity.txt`、`temp/`；L1 见该目录报告。

## 12. 2026-12-08 T-52：转动后最早持续漂移环节与点云补录（不改判据）　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| 逐帧口径 | T-51 固定对齐；LIO 航向先左乘 `Ry(15°)` 再取 yaw（未修正时 120° 附近有 −4.5° 伪差）；零点=GT yaw rate>0.05 连续 2 帧；首个异常=航向误差 >0.5° 连续 2 帧 | 与 T-51 JSON 对齐逐值为 0 |
| 最后正常/首异常帧 | 六跑（B1/B2/B3/T52/ctrl0.6/ctrl0.3）首异常均在 onset **+0.145..0.232 s**，该帧 yaw −0.54..−1.01°、位置仅 0.051–0.094 m、effect 393–408；位置 0.10/0.15 m 分别在 +0.286..0.965 s / +0.594..1.467 s | 首异常→0.15 m 为 **0.42–1.30 s**（相对最后正常帧 0.51–1.39 s），跨跑一致 |
| IMU vs 更新 | onset..+1 s：gyro−GT ≤0.22°；LIO−gyro **−1.69..−3.62°**；cmd→onset 窗 LIO−gyro ≤0.06° | **偏差在点云更新侧，不在 IMU 预测** |
| deskew 天然对照 | `2d8b2700`、逐点 time 全 0（deskew 关）：0.6 rad/s 首秒 LIO−gyro **−3.04°**、0.3 rad/s **−2.69°** | 首秒亏损与 deskew 无关，且不随转速成比例（固定时间基线偏移亦不成立） |
| T-52 补录 | 代际 `4806aadd`、限幅 1.0/1.0、state dump+点云补录；`SMOKE_LIO lio_loop=94.851 lio_gt_delta=94.139`、9 PASS/2 FAIL 复现（smoke A③ drift=0.712 是 GT 回环）；点云 462 帧 time 462/462 非零（t_min/t_max 中位 0.019/0.082 s，`end_calc−下一 hdr` 中位 −0.0185 s）；IMU 14–20 样本/扫描、内隙 ≤5 ms；effect 转前 400→转窗 361（min 228）；14 处丢帧 0.190–0.226 s，转向窗内 1 处（28.66 s，晚于首异常与 0.15 m） | 点云/IMU 输入无缺口；**配准残差/innovation 未提供、更新前状态未记录**；插件逐点 time 为序号合成 |
| 判定 | 最早直接证据：**扫描-地图更新在转动起始**；排除 IMU 输入、deskew、丢帧、匹配饥饿、状态量先兆（均更晚或无关） | Stage A 出口未变，不启 M2 四工况 |
| 两解释与最小实验 | A 扫描-地图对应/几何 vs B IEKF 更新动力学；**最小实验：转向点 4.85 m→2.4 m（或反向转）单变量**；偏置随几何变⇒A，不变⇒B | 若 A：对应一致性/鲁棒加权，复验本卡 LIO−gyro 回落与 0.15 m 移出；若 B：更新参数/结构需另授权 |

- 证据：`evidence_lio_turnwindow/README.md`、`B{1,2,3}/`、`runT52_A/`（含 `cloud/`、`roslogs/`〔mapping/gazebo 数据日志+sha+code_ref，非忽略路径〕、`audit/`）、`ctrl_deskewoff_run1_default/`、`ctrl_deskewoff_run2_slow/`、`input_vs_update_6runs.json`；L1 见该目录报告。
- 边界：纯仿真；GT 仅评估；生产参数/外参/判据未改；S3 直行 0.180 m 偏差继续挂账；`run8_diag/scan.log` 未动。

## 13. 2026-12-08 T-53：2.4 m 转向位置对照三跑（诊断，不改判据）　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| 单变量 | 仅 stageA 转向触发 `x−sx>=4.85`→`>=2.4`（断言恰 1 处；stageC 不动）；同代际 `4806aadd`、同起点/方向/0.5 m/s/0.6 rad/s/限幅 1.0/1.0 | 2.4 m 仅诊断 |
| GT 核实 | 实际转向位置 **2.442/2.448/2.448 m**（4.85 m 组 4.888/4.890/4.905）；转向窗 x 位移 0.090–0.092 m（原组 0.088–0.093）；稳态 **33.41°/s**、升到 0.5 rad/s **0.46 s**（两组相同） | 角速度曲线同形 |
| 首秒 LIO−gyro | 2.4 m **−6.02/−11.21/−15.73°** vs 4.85 m −1.69/−2.83/−2.31°（放大 3.6–5.6×，三跑均越出原组区间）；IMU gyro−GT ≤0.15° | **对转向段/地图历史高度敏感**，解释 A（对应/几何）获支持 |
| 首异常/0.15 m | 首异常 **+0.085/+0.120/+0.179 s**（yaw −0.55..−0.77°，位置 0.034–0.067 m）；0.15 m **+0.473/+0.591/+0.618 s**（越线时 yaw −4.5..−7.6°） | 均早于 4.85 m 组 |
| 结果 | `lio_loop=17.406/18.260/83.031 m`；A④ 0.0000/0.0123/0.1035（仅 run1 过，但 LIO 仍 17 m） | 仍发散；A④ 不作稳定门 |
| 匹配 | effect 转前 316–321（4.85 m 组 384–400，地图更小）、转窗 343–379、首异常帧 364–376 | 不饥饿；地图范围/历史随直行缩短而变 |
| 丢帧混杂 | 点云 header 间隔 >0.15 s：run1/2/3 = **2/25/28** 处；与首秒亏损 −11.21/−15.73/−6.02° 无单调关系，首异常帧不在丢帧处 | 限制“同条件”强度，已登记 |
| 边界 | 2.4 m 同时改地图范围与运动历史，只证“敏感”，不分离坐标与地图/历史 | 下一步 T-54：默认关闭的更新前/更新后/innovation 观测（vendored 例外核准），原 4.85 m 复现 |

- 证据：`evidence_lio_turnwindow/shift24/README.md`、`run24_{1,2,3}/`（含 cloud/audit/roslogs）、`compare.json`；工装 `scripts/verify/lio_t53_shift_diag.sh`、`lio_t53_shift_compare.py`；L1 见该目录报告。
- 边界：纯仿真；GT 仅评估；生产/外参/判据未改；S3 0.180 m 挂账；M2 未启动；`run8_diag/scan.log` 未动。

## 14. 2026-12-08 T-54：更新前/后观测（第四例外，默认关闭）与 4.85 m 复现　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| 观测扩展 | `debug/update_probe_en=false`（默认关）+ path；同扫描记 pre/post 位姿、`d_yaw`、effect、残差均值/绝对均值；`.h` +7、`.cc` +53，0 删除；改前/改后 sha 已登 `note/04` 第四例外；默认路径仅多一次 `state_ikfom` 拷贝（N2） | 只读、默认行为不变 |
| 代际/复现 | build_key `59a89280…`、identity `d31602bc…`、`libfaster_lio.so` `00122855…`（faster_lio 侧与 4806aadd 仅差本观测；sim 插件库另因路径/重建不同）；原 4.85 m 跑 `lio_loop=53.556 m`、A③ 0.874、A④ 0.0881（9 PASS/2 FAIL） | 异常复现 |
| 直接分解 | 零点 26.317；首个 post 异常 26.545（pre −0.359°、post −0.641°、d_yaw −0.282°、effect 406、残差绝对均值 0.049 m）；onset..+1 **Σd_yaw −2.92°**（10 帧，effect 均值 400）；26.36–26.76 五帧 −2.26° | **更新施加负航向修正并累积** |
| 预测无责 | 从上一 post 用同一 IMU 流按滤波器积分复演：转窗 −0.02..−0.22°/扫描、全跑中位口径 −0.008..+0.058°/扫描；每扫描 **15–25** IMU 样本（转窗 18–23）、末端距结束 ≤5 ms（中位 ~2.6）；gyro−GT 首秒 −0.227° | pre 与 IMU 一致；非传播/输入 |
| 修复层级 | 匹配（scan-to-map measurement），非 IMU 预测/传播；匹配内部两候选：(a) 时间基线/deskew（快照 vs `header+t_max 0.071–0.100`）、(b) 地图对应/几何（2.4 m 放大 3.6–5.6×、effect 316–321 vs 384–400）。斜率检验：d_yaw~扫描转角 slope +0.07..+0.10、负截距 −0.37..−0.53°/扫描、corr 0.09–0.25（纯 0.1 s 偏移 slope 应≈1）⇒ 不能只归时间基线；T-52 已判固定时间偏移不成立，T-53 注明地图/历史混杂 | 须一项 A/B 分离 |
| 最小 A/B | 同诊断代际加默认关闭 `mapping/snapshot_scan`（true：end=header、deskew no-op），仅 /tmp 开启，4.85 m 跑一次；Σ`d_yaw(onset..+1)` 回落 ⇒ (a)；仍负 ⇒ (b) | **第三方行为变更，须先核准**；未核准不改默认 |

- 证据：`evidence_update_probe/README.md`、`evidence_lio_turnwindow/t54_4p85/run1/`（update_probe、analysis、cloud、roslogs）、`evidence_update_probe/{build.log,build.rc,identity.json,install.ready.json}`；工装 `scripts/verify/lio_t54_update_diag.sh`、`lio_t54_update_analysis.py`；L1 见该目录报告。
- 边界：纯仿真；GT 仅评估；观测默认关、生产行为不变；A④ 不作稳定门；S3 挂账；M2 未启动；`run8_diag/scan.log` 未动。
- **已知缺陷（不阻断本卡）**：probe JSONL 的 `pre_yaw_deg/post_yaw_deg/d_yaw_deg` 为 `SO3ToEuler`（已含 ×57.3）再乘 180/π，实际 ×57.3 且未作 Ry(15°) 对齐；权威 `d_yaw` 取 `analysis/` 四元数复算。代码修正/重登记/重建并入下一卡。

## 15. 2026-12-08 T-55：快照时间基线 A/B（time 清零 relay，诊断）　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| 单变量 | relay 只把 `/rslidar_points.time` 4 字节清零（header/frame/点原样）→ `/rslidar_points_snap`；`/tmp` mapping 副本 `common/lid_topic` 消费；同代际 `59a89280`、4.85 m、限幅 1.0/1.0、update probe | 生产 launch/adapter/vendored 未改 |
| relay 核验 | 468 帧；输入 time 非零 2,788,696 点；输出非零 **0**；relayed cloud 探针 t=0 468/468；header 间隔中位 ~0.1 s、最大 0.214 s（3 处丢帧） | 单变量成立 |
| A/B（onset..+1） | 基线 T-54 Σ`d_yaw` **−2.92°**（effect 400、残差 0.050）→ 快照 **−2.06°**（effect 397、残差 0.044）；首异常 +0.228→+0.354 s；+1..+3 −1.81→−1.01° | 时间基线/deskew 贡献 ~29–44%，非主因 |
| 结果 | `lio_loop=54.195 m`（基线 53.556）；A③ 0.613、A④ **0.3112**（基线 0.0881） | 清零时间不是修复（飞点更差） |
| 判定 | 匹配内部候选 **(b) 扫描-地图对应/几何为主**，(a) 时间基线/deskew 为次；更新负修正仍在健康匹配下持续 | 下一步须对“匹配/对应”单机制 A/B |
| 下一步（须裁定） | ① `filter_size_map`/`esti_plane_threshold` 单变量 A/B（LIO 调参）；② 默认关闭的对应统计观测（法向/权重/残差符号，vendored 扩展）——分别需核准；本卡不实施 | 复验：Σ`d_yaw(onset..+1)` |≤0.5°| + 三轮 A④<1% + LIO/GT 一致 |

- 证据：`evidence_lio_turnwindow/t55_snap/README.md`、`run1/`（update_probe、cloud、relay、analysis、roslogs）；工装 `scripts/verify/cloud_time_zero_relay.py`、`lio_t55_snapshot_diag.sh`、`lio_t52_cloud_probe.py --topic`；L1 见该目录报告。
- 边界：纯诊断；单跑 A/B；relay 增一跳、header 不变；S3 挂账；M2 未启动；`run8_diag/scan.log` 未动。

## 16. 2026-12-08 T-56：对应面垂直偏航 GN 分量（第五例外，默认关闭）　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| 观测扩展 | update probe 增 `gn_h_yaw/gn_g_yaw/gn_n/gn_step_deg`（对应面点-面残差对世界竖直轴的 GN 步），并修正 T-54 JSONL yaw 双乘 180/π；`.cc` `22fb6d72…`→`81ee2566…`，`.h` 不变；默认关；note/04 第五例外 | 只读、默认行为不变 |
| 代际/复现 | build_key `4f785aab…`、identity `19150a6f…`、lib `a69c5ea8…`；4.85 m 跑 `lio_loop=53.115 m`、A③ 0.580、A④ 0.0886（9 PASS/2 FAIL） | 异常复现 |
| 逐扫描对照 | 转窗 24 帧：**corr 0.941、同号 23/24、Σd_yaw −4.846°、Σgn_step −2.799°（58%）**；首秒 Σd_yaw −2.325°、Σgn_step **−1.688°（73%）**；effect 394、残差 0.047 m；首异常 26.3417（+0.011 s，d −0.253/gn −0.229，eff 390） | **对应几何本身带负航向；滤波跟随有偏测量** |
| 判定 | 匹配层已定：非 IMU/预测、非更新增益；对应几何候选：平面法向/阈值、地图分辨率/体素、`valid_corr` 门控 | 具体几何机制待一项 A/B |
| 下一步（须裁定） | 单参数 A/B（`esti_plane_threshold` 或 `filter_size_map`，仅 /tmp 诊断配置）看 Σgn_step/Σd_yaw；属 LIO 调参，按规则先核准；若不变→对应门控/法向估计 | 复验 Σd_yaw/Σgn_step |≤0.5°| + 三轮 A④<1% + LIO/GT |

- 证据：`evidence_lio_turnwindow/t56_4p85/README.md`、`run1/`（update_probe/analysis/cloud/roslogs）、`evidence_update_probe/t56_generation/`、`build_t56.*`；工装沿用 `lio_t54_update_analysis.py`（已扩 GN 字段）；L1 见该目录报告。
- 边界：纯仿真、单跑；GN 为无鲁棒权重/先验的近似（解释 58–73% 修正量，用于机制判定）；S3 挂账；M2 未启动；`run8_diag/scan.log` 未动。

## 17. 2026-12-09 T-57：`esti_plane_threshold` 0.10 vs 0.05 单参数 A/B（诊断）　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| 单变量 | 沿用代际 `4f785aab`、原 4.85 m 轨迹、限幅 1.0/1.0、update probe；A `esti_plane_threshold=0.10`（生产默认），B 仅 `/tmp` mapping 副本根级覆盖 0.05；六跑交替 A/B/A/B/A/B，实载值每次由 `params.txt` 启动日志核验（`global=0.1/0.05`、private 未设） | 生产 launch/yaml/vendored 未改 |
| 首秒 Σd_yaw | A **−1.42/−2.77/−2.51°**（均值 −2.23，极差 1.35）→ B **−3.21/−3.80/−3.07°**（均值 −3.36）；**B 三跑全部越出 A 区间**（比 A 最负者仍更负） | 变差可重复 |
| 首秒 Σgn_step | A −0.81/−1.45/−0.85（均值 −1.04）→ B −1.59/−1.49/−2.38（均值 −1.82） | 同向恶化 |
| 匹配/残差 | effect A 395.7（384.9–414.5）→ B 335.9（323.2–360.9），**−59.8**；残差绝对均值 0.049→0.0496 | 匹配减少但残差不降 |
| 整段 | `lio_loop` A **17.6/29.8/13.8 m**（均值 20.4）→ B 150.8/67.2/23.3 m（均值 80.5；B3 仍落在 A 区间内，均值差由 B1/B2 拉动）；飞点率 A 0–4.6% → B 12.9–39.1%；A④ A1 PASS（0.0000）、A2/A3 FAIL（0.0201/0.0462）、B1–B3 均 FAIL（0.1385/0.3911/0.1291）（不作稳定门） | B 明显更差；A1 单跑 A④ PASS 不代表 LIO 稳定（loop 仍 17.6 m、A③ FAIL） |
| 判定 | 收紧平面阈值不是修复：匹配减少且负航向更大 ⇒ 单轴结果与“噪声点混平面”假说不符，提示偏置可能来自对应选择/门控或地图分布（假说，待选项 2 验证）；0.10 维持生产默认 | 按批准规则转选项 2 |
| 下一步 | 选项 2：默认关闭观测平面拟合通过与 `valid_corr` 拒绝的对应点，分别统计“若入选”的垂直偏航 GN 贡献（j、r·j）及按法向方位分桶的 H/g，定位负偏置来源（第六例外，须先核准） | 复验 Σd/Σgn |≤0.5°| + 三轮 A④<1% + LIO/GT 一致 |

- 证据：`evidence_lio_turnwindow/t57_ab/`（`README.md`、`ab_summary.json`、A1–B3 各跑 update_probe/analysis/cloud/params/roslogs）；工装 `scripts/verify/lio_t57_plane_diag.sh`、`lio_t57_ab_summary.py`；L1 见该目录报告。
- 边界：纯仿真、诊断；A 组自身波动较大但 B 的变差在方向与幅度上均超出；S3 挂账；M2 未启动；`run8_diag/scan.log` 未动。

## 18. 2026-12-09 T-58：平面筛选与 `valid_corr` 淘汰分解（第六例外，默认关闭）　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| 观测扩展 | update probe 增 `gp`：cnt/no_map/plane_rej/valid/stale/stale_zero + 有效/陈旧/平面拒绝三组垂直偏航 GN（h/g、四方位桶）；`.h` +4、`.cc` +97，0 删除；默认关；note/04 第六例外 | 只读、默认行为不变 |
| 代际/复现 | build_key `b4dec08e…`、identity `d8280a87…`、lib `a4cb2e11…`；4.85 m 跑 `lio_loop=56.370`、A③ 0.559、A④ **0.0849**（9 PASS/2 FAIL）；probe 395 条全含 gp，实载 0.10 | 异常复现 |
| 首秒分解 | onset 25.492；Σd_yaw **−3.974°**；Σgn_all −1.866°；**有效对应 −1.705°（43%）**；**陈旧（valid_corr 拒绝仍入选、旧残差）−2.060°（52%）**；effect 3239 中 stale 18.3%（占 valid+stale 18.4%）、H 34%；stale_zero 0 | 两类对应均带负航向 |
| 平面拒绝 | 首秒 plane_rej 142 点；若按"若入选"假设计入，其聚合 GN 步长 **−75.4°**（远负于实际），即平面门控在排除负贡献，非偏置源；无地图 300 点无定义法向 | 门控方向正确 |
| 转前/其后 | 转前 3 s：d −0.208、valid −0.442、stale_old +8.502（反向）；+1..+3 s：d −2.394、valid +0.293、stale −0.522（stale 占比 43.6%） | 负修正集中于转向首秒 |
| 一致性 | 上游 `std::vector<bool>` 在 `par_unseq` 下按位写竞争：effect−(valid+stale) 0–13 点/帧（中位 1）；gn_h 与 h_valid+h_stale 相对差中位 0.16%、p90 8.4%、首秒最大 20.3%；分组符号不受影响 | 分解精度以此为界 |
| 判定 | 修复层级=匹配层；两条独立机制：**(A) `valid_corr` 拒绝未清选择、旧残差入选**（可单点修复，约占首秒一半）；**(B) 有效对应几何自身负偏**（需鲁棒/法向/地图侧单变量） | 第三方行为修复须裁定 |
| 修复提案（未实施） | A：`valid_corr` 为假时清 `point_selected_surf_` 并阻止进入 corr；新诊断代际 4.85 m 三跑看 Σd/Σgn、effect、lio_loop、A④；若不足转 B。区分"修正变小"与"匹配减少" | 复验：三轮 A④<1% + LIO/GT 一致，再 M2 |

- 证据：`evidence_gate_probe/README.md`、`run1/`（probe/analysis/gate/cloud/roslogs）、`evidence_gate_probe/{build_t58_full.log,build_t58.rc,identity.json,install.ready.json,generation_identity.txt}`；工装 `scripts/verify/lio_t58_gate_run.sh`、`lio_t58_gate_analysis.py`；L1 见该目录报告。
- 边界：纯仿真、单跑；观测默认关、生产 0.10/launch/yaml 不变；S3 挂账；M2 未启动；`run8_diag/scan.log` 未动。

## 19. 2026-12-09 T-59：修复 A（valid_corr 拒绝清选择位）默认关闭 A/B　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| 开关 | `debug/valid_corr_clear_en=false`（默认关）；true 时 valid_corr 失败清选择位；`gp` 增 fix_a/cleared；`.h` +3、`.cc` +14/−1；note/04 第七例外 | 默认行为不变 |
| 代际 | build_key `a8a8e75b…`、identity `ac5f6cf0…`、lib `fc5b5112…`；构建 rc=0 | 单机制 |
| 首轮（无效） | 注入 `value="1"` 被定型 int，节点 param<bool> 回退 false（`fix_global=1` 但 `gp.fix_a=0`）；原件压缩保留 | 布尔注入坑；不作证据 |
| A/B（有效） | A/B 交替各三跑，实载 fix_global 与 `gp.fix_a` 一致（A=0/B=1）；A stale 600/669/629，B stale 131/104/57（vector<bool> 竞争残留）、cleared 515–569 | 机制生效但未清尽 |
| 首秒 | Σd_yaw A **−1.827**（−2.105…−1.357）→ B **−2.597**（−3.435…−2.015；配对 3/3 更负，B2 仍在 A 区间）；Σgn A −1.014 → B −0.977（几乎不变） | 负航向未减 |
| 匹配/整段 | effect 397.7→331.2（−66.6，−17%）；残差 0.0519→**0.0715（+38%）**；`lio_loop` 45.0→**60.6 m**；飞点 6.9%→**11.4%**，三对逐跑均更差 | 只见匹配减少且更差 |
| 判定 | 修复 A 不足以修复转向负航向；默认关保留；不启动 fix-on Stage A 三轮；下一步转有效对应几何（B），须另裁 | Stage A 出口未变，M2 未启动 |

- 证据：`evidence_fix_a/README.md`、`{A1,B1,A2,B2,A3,B3}/`、`ab_summary.json`、`attempt1_bool_typing/`、`evidence_fix_a/{build_t59.log,build_t59.rc,identity.json,install.ready.json,generation_identity.txt}`；工装 `scripts/verify/lio_t59_fix_{diag,run,ab}.sh`、`lio_t59_fix_summary.py`；L1 见该目录报告。
- 边界：纯仿真；开关仅 /tmp、生产默认 false；S3 挂账；M2 未启动；`run8_diag/scan.log` 未动。

## 20. 2026-12-09 T-60：反向转（-0.6 rad/s）三跑诊断　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| 单变量 | 同代际 `a8a8e75b…`、同场景/起点/限幅，仅 turn180 wz +0.6→**-0.6**（/tmp smoke 复制件）；GT 转向点 4.89–4.90 m、1 s Δyaw −25.65/−25.68/−25.68° | 方向翻转成立 |
| 欠转 | `under=−sign(wz)·Σd`：左转 A **+2.02/+1.36/+2.11**；右转 R **+1.47/+1.94/+0.22**（6/6 正） | 方向对称欠转 |
| 内侧假设 | 左转内侧 L `under_g` +4.3/+31.7/+22.7（3/3）；右转内侧 R +4.5/+5.7/**−16.2**（2/3，R3 外侧左 +13.6） | 内侧非稳定来源（5/6） |
| 首异常/0.15 m | 右转 R：首异常 +0.169/+0.264/+1.113 s、0.15 m +0.467/+0.977/+0.519 s；左转 A：+0.309/+0.239/+0.212 s、+0.914/+0.837/+1.102 s（T-52 逐帧） | 右转首异常略早、0.15 m 量级相近 |
| 整段 | `lio_loop` 91.885/9.170/93.545 m；A③ 0.522/0.682/0.653 全 FAIL；A④ 0.1202/**0.0000**/0.1211 | 仍发散；A④ 非稳定门 |
| 判定 | 转向偏差随方向翻转 ⇒ 支持地图/历史滞后或旋转欠补偿；固定左侧几何不成立；下一步速率标定或几何桶观测须另裁 | 生产/判据未改；S3 挂账、M2 未启动 |

- 证据：`evidence_reverse_turn/README.md`、`{R1,R2,R3}/`（probe/analysis/roslogs/console）、`driver.out/rc`；工装 `scripts/verify/lio_t60_reverse_{diag,run,ab}.sh`；L1 见该目录报告。
- 边界：纯仿真、三跑；GT 仅评估；未改 launch/world/判据/阈值/生产配置/代际；`run8_diag/scan.log` 未动。

## 21. 2026-12-09 T-61：转向速率标定 0.6 vs 0.3 rad/s（左转三跑）　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| 单变量 | 同代际 `a8a8e75b…`、同场景/限幅，仅左转 turn180 0.6→**0.3**；GT 1 s Δyaw +14.66/+14.81/+14.88°（0.6 为 +25.3..+25.5°，约半速） | 速率标定成立 |
| 欠转 | 首秒 `under` 0.6 **+2.02/+1.36/+2.11**（均值 1.83）→ 0.3 **+1.97/+1.57/+1.35**（均值 1.63，0.89×）；逐扫描均值 0.6 −0.142/−0.212/−0.158 → 0.3 −0.106/−0.131/−0.108（约 0.68×） | **非 ∝ω**；纯时间滞后不成立 |
| 首异常/0.15 m | 0.3：+0.213/+0.247/+0.059 s、+0.512/+0.647/+1.347 s；0.6 左转：+0.309/+0.239/+0.212、+0.914/+0.837/+1.102 | 同量级 |
| 整段 | `lio_loop` 112.991/158.889/48.709 m；A③ 0.392/0.367/0.374 **PASS**；A④ 0.3613/0.1519/0.0694 FAIL | A③ PASS 不代表稳定；A④ 非稳定门 |
| 判定 | 速率减半而欠转仅 −11%（区间重叠）⇒ 显著速率无关分量，指向“转向起始固定角度亏损”（首转窗离散对应/旋转未计入）或同幅地图几何偏置；下一步应做几何桶/首转窗逐帧分离，不再参数扫描 | 生产/判据未改；S3 挂账、M2 未启动 |

- 证据：`evidence_rate/README.md`、`{S1,S2,S3}/`（probe/analysis/audit/roslogs/console）、`driver.out/rc`；工装 `scripts/verify/lio_t61_rate_{run,ab}.sh`；L1 见该目录报告。
- 边界：纯仿真、三跑；GT 仅评估；未改 launch/world/判据/阈值/生产配置/代际；`run8_diag/scan.log` 未动。

## 22. 2026-12-09 T-62：帧内去畸变开关单变量 A/B（中继 time 变换）　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| 单变量 | 中继 `t'=tmax−K(tmax−t)`：K=1 原消息透传、K=0 全置帧尾；`/tmp` mapping remap `/rslidar_points→/rslidar_points_dsk`；K=0 每帧 `out_tmin=out_tmax=tmax`、mapping `max_subs=1`；源 launch/world/vendored/代际未改 | 单变量成立 |
| 首秒 under | K=1 **1.427/3.090/2.598**（均值 2.372，1.43–3.09）→ K=0 **2.503/1.399/2.244**（均值 2.049，1.40–2.50）；0.864×，配对 2/3 略低，B1>A1 | 未达 ≥50%/0 |
| 其他 | Σgn K1 −0.989/−1.111/−1.247 → K0 −1.303/−0.514/−1.300；effect/残差无方向性改善；`lio_loop` 83.9/46.8/148.6→34.5/160.1/77.0 m；飞点 13.8/27.1/14.3%→6.3/12.9/7.9%；A③/A④ 全 FAIL | 仍发散、A④ 非稳定门 |
| 首异常/0.15 m | K1 +0.240/+0.098/+0.181 s、+0.936/+1.082/+0.573 s；K0 +0.065/+0.246/+0.070 s、+0.764/+0.649/+0.476 s | 同量级 |
| 判定 | **deskew 排除**：关闭帧内去畸变未消除固定欠转（仅 −13.6%，配对不一致）；下一步转查 Ry15 投影/法向扇区/地图几何；L2 修法本卡不做 | 生产/判据未改；S3 挂账、M2 未启动 |

- 控制口径：K=1 中继臂 under 均值 2.37 高于 T-61 直连 1.83（中继/时序或跑间波动）；有效对照为同一中继下 K1 vs K0。
- 证据：`evidence_deskew/README.md`、`{A1,B1,A2,B2,A3,B3}/`（probe/analysis/audit/relay/roslogs/console）、`pilot_K1/`、`driver.out/rc`；工装 `scripts/verify/lio_deskew_relay.py`、`lio_t62_deskew_{diag,run,ab}.sh`；L1 见该目录报告。
- 边界：纯仿真、每臂三跑；GT 仅评估；未改 launch/world/判据/阈值/生产/代际；`run8_diag/scan.log` 未动。

## 23. 2026-12-09 T-63：在线外参估计开关 A/B（extrinsic_est_en）　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| 前提订正 | `m2_mapping.launch` 的 `sim_extrinsic_zero=true` 已设 R=I/T=0/est=false（覆盖 yaml true/工厂 T）；故 **B=false 为现状，A=true 为新配置** | 非“关估计修现状” |
| 单变量 | /tmp launch 末尾覆盖 estimate=true/false；A/B 实载 true/false（含 pilot_A1=true）；其余参数/代际一致 | 单变量成立 |
| 首秒 under | A=true **0.016/1.724/2.347**（均值 1.362，中位 1.72）→ B=false **3.493/2.138/1.941**（均值 2.524，中位 2.14）；均值降 **46%**、中位降 19%；配对 −3.477/−0.414/**+0.406** | 部分作用、不可重复 |
| 其他 | Σgn A −0.054/−0.793/−1.236 vs B −1.922/−1.060/−1.598；effect 394.5/400.3；res 0.0475/0.0506；loop 均值 41.2→67.2；fly 8.5%→11.5%；逐扫描均值 A −0.123 vs B −0.139（配对 1/3）；A③/A④ 全 FAIL | 首秒改善由 A1 拉动，逐扫描不支持可重复 |
| 首异常/0.15 m | A +1.320/+0.307/+0.111 s、+0.441/+1.011/+1.504 s；B +0.264/+0.207/+0.170 s、+0.871/+1.912/+0.767 s | A1 显著推迟 |
| 判定 | 外参估计是“可动杠杆”而非已证根因；未达约 0 或 ≥50% 可重复；生产保持 est=false；下一步默认关观测 offset_R/T 逐扫描（est=true）解释 A1 vs A3 | 修法属 L2；S3 挂账、M2 未启动 |

- 无效轮：attempt1 注入点被 `sim_extrinsic_zero` 条件 param 覆盖（两臂均 false），原件压缩保留；attempt2 注入移至 launch 末尾。
- 证据：`evidence_extrinsic/README.md`、`{A1,B1,A2,B2,A3,B3}/`、`pilot_A1/`、`attempt1_both_false/`、`driver.out/rc`；工装 `scripts/verify/lio_t63_ext_{diag,run,ab}.sh`；L1 见该目录报告。
- 边界：纯仿真、3+3；GT 仅评估；未改 launch/world/判据/阈值/生产/代际；`run8_diag/scan.log` 未动。

## 24. 2026-12-09 T-64：有效对应几何桶（第八例外，默认关闭）　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| 观测扩展 | gp 增有效对应 range/inc/res 三组 4 桶（n/h/g）；`.cc` +37、0 删除；`.h` 不变；默认关；note/04 第八例外 | 只读、默认不变 |
| 代际/运行 | build_key `d832f00b…`、identity `95b77031…`、lib `97055b99…`；rc=0；三跑 `lio_loop` 29.525/93.053/1.697；A③ 全 FAIL、A④ 1P/1F/1P；首秒 under 1.295/1.064/1.700 | 低偏置三轮 |
| 几何桶（首秒 step°） | **res>0.1：−0.198/−0.165/−0.172**（n≈340）；res 0.05–0.1：−0.112/−0.081/−0.073；res<0.02≈0 | 高残差主负 |
|  | **inc>0.8：−0.485/−0.822/−0.398**（n≈700）；inc<0.2：−0.141/−0.108/−0.009；0.2–0.5 多为正 | 高入射角最强 |
|  | **range<2：−0.438/−0.539/−0.374**；**4–8：−0.408/−0.350/−0.402**；>8 正（抵消） | 近/中距负 |
| 完整性 | 三跑 `bucket_sum_mismatch_frames=0`；四桶 n 和=valid | 分桶可信 |
| 判定 | 负航向结构上集中“高残差+高入射角+近距”对应；run3 loop 仅 1.7 m 时模式仍在 ⇒ 非发散次生。下一步候选：按 |r| Huber（δ≈0.05–0.1）或入射角/法向门控，默认关单变量 A/B；修法属 L2 | 生产/判据未改；S3 挂账、M2 未启动 |

- 过程：run1 误写 T-58 gate 目录后已移回并从提交恢复；run2/3 首版 runner `set -e` 提前退出已修，rc 按 smoke 结果补 1。
- 证据：`evidence_geom/README.md`、`run{1,2,3}/`（probe/analysis/geom/console）、`build_t64.*`、`generation_identity.txt`；工装 `scripts/verify/lio_t64_geom_analysis.py`、`lio_t64_geom_{run,ab}.sh`；L1 见该目录报告。
- 边界：纯仿真、三轮低偏置；GT 仅评估；未改 launch/world/判据/阈值/生产/代际；`run8_diag/scan.log` 未动。

## 25. 2026-12-09 T-65：高残差 Huber 加权（第九例外，默认关闭）　【外参未定义：见 §0；under 见 §26】

| 项 | 读数 | 结论/绑定 |
| --- | --- | --- |
| 单变量 | 同代际/场景/起点/限幅；A/B 唯一变量根级 `debug/robust_residual_en`；实载 A=false/B=true、δ=0.05；探针 `gp.robust` A=0（rw_n 0）/B=1（B1 全程 rw_n=17159，首秒 670–743） | 单变量成立、加权生效 |
| 代际/运行 | build_key `190597a5…`、identity `1d8c3e3a…`、lib `0871af3d…`；rc=0；六跑 A1,B1,A2,B2,A3,B3 交替；smoke rc=1 为 A③/A④ 基线 FAIL + 退净/进程面僵尸 FAIL（端口零新增，不影响判据） | 诊断代际 |
| 首秒 under | A **2.866/2.719/2.379**（均值 2.655）→ B **2.113/2.376/1.900**（均值 2.130，−19.8%）；**B max 2.376 < A min 2.379** | 可重复降低、超出 A 跑间波动 |
| 残差/修正 | 残差均值 0.0497→0.0371（−25.3%）；effect 397.2→414.9；Σgn −1.509→−1.630 | 加权链路与残差同向 |
| 整段 | lio_loop 均值 143.24→24.99 m；fly 13.45%→4.37%；**A③ 漂移 2/3 对变差（+0.178/+0.203）、1 对反降 0.030，均值 0.622→0.739（+0.117 m）**（逐对 0.580/0.687/0.600→0.758/0.657/0.803）；A④ A 3/3 FAIL、B 1/3 PASS（B3 0.0%） | 整段未达“不恶化” |
| 首异常 | A +0.098/+0.161/+0.327 s（post_err −0.61/−0.76/−1.35°）vs B +0.191/+0.146/+0.204 s（−0.83/−0.62/−0.84°） | 无系统性推迟 |
| 判定 | 高残差对应贡献约 20% 负航向，可重复但非主导；A③ 恶化、A④ 2/3 FAIL、under 仍约 2.1° ⇒ **不晋级，保持默认关**；主项仍指高入射角/近距与地图几何（T-64 inc>0.8、range<2 桶），下一步候选入射角/法向门控或几何源修正（修法属 L2） | 生产/判据未改；S3 挂账、M2 未启动 |

- 过程：首轮 SIM_PKG 旧路径失败、次轮 TaskStop 残留 wrapper 双实例互踩，均无有效数据；修正路径/env 后单实例重跑，处置见 `T-20261209-11.md` 笔记。
- 证据：`evidence_robust/README.md`、`{A1,B1,A2,B2,A3,B3}/`（probe/analysis/cloud/roslogs/robust_param）、`summary.json`、`build_t65.*`、`generation_identity.txt`；工装 `scripts/verify/lio_t65_robust_{diag,run,ab}.sh`、`lio_t65_robust_summary.py`；L1 见该目录报告。
- 边界：纯仿真、3+3；GT 仅评估；未改 launch/world/判据/阈值/生产/代际；`run8_diag/scan.log` 未动。

## 26. 2026-12-10 T-20261210-01：航向欠转口径 under_locked（判据载体）

| 项 | 内容 |
| --- | --- |
| 定义 | `t0`＝cmd 首条 `wz≠0`（墙钟按 imu `(wall,stamp)` 插值到仿真时）；固定窗 `[t0,t0+1.0] s`；端点插值；`under_locked=−sign(wz_cmd)·[(Δyaw_lio)−(Δyaw_gt)]`；yaw 约定同 T-54（LIO=Ry15° 对齐、GT=原始 qyaw）；aux 0.5/2.0 s 仅报告 |
| 复算 | 干净代际 `05314210…` 6 跑原始 capture **离线**复算（`evidence_under_locked/`；脚本 `scripts/verify/lio_under_locked_recompute.py`，commit/blob 见其 `code_ref.txt`；`capture/meta.json` 缺失，墙钟→仿真时改用 imu 对，规则留档） |
| 读数 | under_locked **1.611–2.434°、极差 0.824°**（均值 1.974）；legacy 1.493–2.424°（极差 0.931°）；同窗 GT 转角 23.068–23.196°（极差 0.128°）、LIO 转角 20.761–21.501°（极差 0.740°）；aux 0.5 s 极差 1.120°、aux 2.0 s 极差 1.104° |
| 预锁定门 | 6 跑极差≤0.6° 且 ∈[0.4,2.0]°（复算前写入卡面）⇒ **FAIL**（极差 0.824°；r2_1 2.137°、r2_3 2.434° 超上限） |
| 判读 | 相位锁定只把极差从 0.931° 降到 0.824°（−11%）；波动在 LIO 自身首秒转向响应（0.740°），窗口采样（9/10 帧）不是主因；历史机制效应约 0.4–0.5°，小于指标自身噪声 |
| 裁定 | **under（legacy/locked）不得作机制判据**（卡面预授权，未放宽门槛）；机制卡 T-64/T-62/T-65 复评须另立指标/设计，由主理人另裁。§10–§25 的 under 判定降为历史读数，数值不回改 |
| 回写 | `note/05_复验作业单.md` F 段 2026-12-10 条目（P8，不改门值/正式分母/既有失败记录）；本节与 §0 补句 |

## 27. 2026-12-10 T-20261210-03：最终代际 8139fc47… 安装态 Stage A 回归（外参修复＋节点校验）

| 项 | 读数/结论 |
| --- | --- |
| 代际 | `build_key 8139fc47…`（identity `39cb9f21…`、lib `b52e7030…`、node `1e4b0001…`）；含 launch 外参列表修复（T-20261209-13）与节点侧外参校验（第十例外，T-20261210-02）；安装 launch 与仓库源同 `d0566569…` |
| 每跑核验（3/3） | node exe 与 `/proc/<pid>/maps` 均指向 8139fc47 安装树；`dump-params` 与跑内 `rosparam get` 外参均 **list 9/3**；启动日志 `[extrinsic] T(3)=[0, 0, 0] R(9)=[1, 0, 0, 0, 1, 0, 0, 0, 1]` ×3、fallback WARNING **0** |
| 三跑读数 | `lio_gt_delta` **0.116/0.045/0.097 m**；fly **0.0001×3**；RTF 0.449/0.433/0.443；A①/A② 9.6–10.0/200.0 Hz；0 Too few、0 No Effective；effect 415.2/413.3/425.0；mean_res_abs 0.0185/0.0198/0.0209；相位全 done；`lite3.pcd` sha 起停一致；退净四口零新增 |
| 结构门 | **全过 3/3**（相位 done / fly<1% / lio_gt_delta≤1.0 m / RTF≥0.25 / 0 Too few / 0 No Effective / pcd sha 一致 / 四口零新增） |
| 与干净基线对照 | lio_gt_delta 0.045–0.116（基线 0.049–0.120）；effect 均值 417.8（基线 420.1，≥0.9×）；res 均值 0.0197（基线 0.0178，≤1.5×）⇒ **无显著退化** |
| under 诊断列 | legacy 0.642/0.555/0.939；under_locked 0.842/0.740/1.130——**仅诊断列，按 §26 不作任何判据** |
| 结论 | **外参缺陷已修**（launch 编码＋节点装载双侧可证）；**最终代际 Stage A 稳定**（3/3）；**SCAN P4 的 LIO 发散前置阻塞解除**（§6 出口表中以 LIO 发散为前提的阻塞项可据此推进；§6 原文不改） |
| 证据 | `evidence_final_baseline_guard/`（README/summary.json/三跑目录/under_locked_diag/code_ref/L1）；原始 bag 未入仓 |

## 28. 2026-12-10 T-20261208-07 解阻复跑：SCAN 障碍按原判据 PASS ＋ cloud 诊断口径裁定

> §6「SCAN 障碍」行（出口判定与阻塞表）与 §7「T-07 P4」行为 2026-12-08 历史状态，原文不改，以本节为准读。

| 项 | 读数/结论 |
| --- | --- |
| 判定 | **原判据 PASS**（最终代际 `8139fc47…` 安装态，`SCAN_WS_SETUP`；提交 `55cffc40`） |
| 原判据读数 | `raw_pts_near=50`、`occ_pts_near=134`（≥20）、避让 0.76≥0.40、breach 0.00、到达偏差 0.129≤0.35、还原 `restored=True`；世界件/样张 sha 起停一致；退净零残留 |
| cloud 诊断限定 | **`cloud_pts_near=0` 是分层诊断读数，不是原判据的第三层硬门**：`/cloud_registered` 为 `camera_init` 系降采样云、诊断半径 `SEE_RADIUS=0.55`，源码注「分层诊断（不改判定）」；**不得把 cloud=0 洗成 >0** |
| 口径裁定 | **口径已裁定：按原判据 PASS，cloud=0 作诊断限定**（主理人 2026-12-10） |
| 证据 | `evidence_scan_obs/run9_clean/`（READING.md、p4.json、L1_独立复核报告.md；`32c3b764` 口径注记） |
| 历史 | run3–run8 失败原件保留（`evidence_scan_obs/run{3..8}_diag/`），历史读数不改 |
| 边界 | 不重跑、不改判据、不改阈值；红线见证 INVALID（容器六 unit 面 12≠6，同 run8）为环境面限制，不影响判据行 |

## 29. 2026-12-10 T-20261210-08 复跑：SCAN 正常工况按原判据 PASS（旧 FAIL 历史限定）

> §4「SCAN 安装态」节的正常工况读数（代际 `10644a56…`，FAIL）为 2026-12-08 历史状态，原文不改，以本节为准读。

| 项 | 读数/结论 |
| --- | --- |
| 判定 | **原判据 PASS**（最终代际 `8139fc47…`、identity `39cb9f21…` 安装态；入口 `v_scan_bt.sh` + `SCAN_WS_SETUP`；提交 `c52b5ca0`） |
| 原判据读数 | `verdict=PASS`、`outcome=reached`、`path_points=120`、`ready_s=0.16`、`reached_s=31.29`、`dist_end_m=0.072`、`arrived=true`、`planner_mode=signal`、events 末项 `dwell/reached` |
| 规划/漂移 | replan 规划块 5 段（FSM 实际重规划 4 次）、`final_plan_success=1` 5/5；起点沿走廊单调推进 `(0,0)→(-0.086,0.683)→(-0.277,1.37)→(-0.465,2.01)→(-0.505,2.66)`（z 下行至 -0.129 m）；SCAN 到达监视器 `dist=0.089 m held ≤0.20 m/1.12 s`——无旧轮式重规划段漂移 |
| 身份物证 | `gazebo.log` livox csv 来自 `…/8139fc47…/install/share/…`、`c2e0fac6` 命中 0；`mapping.log` `[extrinsic] T(3)/R(9)` 回执；节点 7/7；退净零残留、11313 监听 0 |
| 与旧 FAIL 差别 | 旧（代际 `10644a56…`）：FAIL/`failed`、`dist_end_m=3872.659`、`arrived=false`、`reached_s=176.4`、replan 起点漂到 `(1.43,-2.64,-0.531)`；差别来自**外参修复后的最终代际**（只陈述读数变化，不作因果外推） |
| 证据 | `evidence_scan/normal_clean_2026-12-10/`（READING.md、probe.json、L1_独立复核报告.md；`c52b5ca0`+`c8ae7a62`） |
| 历史 | 旧 FAIL 原件 `evidence_scan/normal/` 保留，历史读数不回改、不删除 |
| 边界 | 不改判据/阈值/场景/world/生产件；诊断日志不入判定；本节不构成正式出口（出口仍「未达」） |

## 30. 2026-12-10 T-20261210-10：P4 HDL 安装态装配旧视图修复结果同步

> T-20261210-10 只回答「装配旧视图是否修好」，不回答「HDL 发散是否解决」。施工 `238afe59`（code_ref
> `6678ecff`、L1 `93a9f30a`，L1 PASS）；证据 `evidence_p4_install/assembly_fix_2026-12-10/`。

| 项 | 读数/结论 |
| --- | --- |
| 修复 | install-only 下 `tooling/far_overlay/env.sh` 不再 source `ws/devel`、不再前置 `ws/.profiles/x86_sim/src`；按前缀剔除 `ROS_PACKAGE_PATH`/`LD_LIBRARY_PATH`/`PYTHONPATH`/`CMAKE_PREFIX_PATH`/`GAZEBO_PLUGIN_PATH` 中 `/opt/ros1-slam/ws/` 旧视图条目，并补回 install 前缀（share/lib/python/cmake）；`p4_nav_hdl.sh` 以 `FAR_INSTALL_PREFIX` 标记触发；开发态新旧脚本对照 diff 为空（逐字节等价） |
| 包解析 | 容器实测：四个 Python 节点 `find_node`（`lite3_global_planning/run_topic_node.py`、`lite3_local_planning/v8_path_goal.py`、`lite3_local_planning/run_local_ros_node.py`、`local_motion/run_cmd3d_mux.py`）全部解析到 `<gen>/install/lib/…`；`rospack` 三包均指向 `<gen>/install/share/…`；五变量 ws 残留 0 |
| 装配复跑 | 三工况（nav/obstacle/cancel）`v8_nodes=9/9`、`cannot launch=0`、NODE 检查 9× ok（此前缺失的 global/path_goal/local/mux3d 全部在册）；`render.json` 三例 `ok:true`（digest `243c640a…`） |
| HDL 阻塞（未解） | readiness 唯一红 `/v8/local/pose window=0`；place `est_gt_offset=31.544/9.999/9.999 m`（限 0.15）；机器判定 nav **INVALID**（缺 nav_arrival.json）、obstacle **FAIL**（offline A/A2/B/C/D 5/5 PASS、online 缺）、cancel **INVALID**（缺 cancel.json）；locloss 缺 `hdl_gate` 单独登记、不混算；判定行与 rerun2 同型 |
| 口径 | **装配旧视图问题已修，HDL 发散仍阻塞，R5-01 出口仍未达。** 不把装配修复外推成行为通过；不声称 HDL 发散已解决 |
| 过程备注 | ① `timeout 5 rostopic hz /hdl_odom \| grep` 可能因 SIGTERM 丢弃管道块缓冲造成**假阴性**（本次旧法 0 命中）；改用 `rostopic echo -n1`（正常退出即 flush，得 map→base_link 真位姿）与 `stdbuf -oL … hz`（实测约 **9.85 Hz**）确认链在跑。② 交互 shell 内联 `pkill -f "mode_sim_hdl.launch"` 会**自匹配**（cmdline 含同一字符串，实测 143 自杀）；改用文件脚本（cmdline 不含匹配串）规避 |
| 证据 | `evidence_p4_install/assembly_fix_2026-12-10/`（READING.md、env_pre/post_{install,dev}.txt、rerun3/、hdl_odom_liveness.txt、code_ref.txt、L1_独立复核报告.md）；历史 rerun2 INVALID 与失败读数保留 |
| 边界 | 不重跑 HDL 三工况以外的仿真；不改 `env.sh`/`p4_nav_hdl.sh`/判据/阈值/gate/原始证据；本节不构成正式出口（出口仍「未达」） |

## 31. 2026-12-10 T-20261210-12：two_floor 离线路径收口（运行级另案）

> 只回答离线面：五例离线检查与工件自洽；运行级 two_floor 仍 NOT_RUN。施工 `06bda6a5`（code_ref
> `a5dc60e9`、L1 `2b65f501`，L1 PASS）；证据 `evidence_two_floor_offline/closure_2026-12-10/`；
> 运行级规划 `TWO_FLOOR_RUNTIME_PLAN_2026-12-10.md`（待裁定）。原卡 `T-20261208-25` 保持 human/blocked。

| 项 | 读数/结论 |
| --- | --- |
| 五例 | 默认/upstairs/downstairs/upper_detour/blocked 在宿主无 `PYTHONPATH`/`V8_*` 覆盖下均 **rc0、`ok:true`**（blocked `expected_refusal=E_PLAN_NO_ROUTE`） |
| 测试 | `test_scene.py` **Ran 15 tests / OK** |
| 工件 | `scene.py --write` 幂等（`changed_or_missing=[]`）；仅 apps×4/graphs/registry 路径前缀与 manifest sha 变；worlds/maps/geometry/tasks/configs 等 **15 件内容逐字节不变**；`sim_ws` → `subprojects/simulation/ws` 前缀替换 **31/31 配对、0 例外** |
| 边界 | 未改平台路径解析（`navigation/` 零改动）、未新增 alias、未改运行级入口（`--execute`）；`sim_backends.yaml` 仅 allowlist 增补一行 |
| 运行级 | 仍 **NOT_RUN**；容器 E_EXEC_BACKEND 未解（traceback 未归档）；规划件列候选方向 A–D 待裁 |
| 口径 | 离线收口不构成运行级通过，也不改变 R5-01 出口判定（仍「未达」） |

## 32. 2026-12-11 T-20261211-01：仿真域 HDL use_imu=false 固化（指数发散消除；地图/口径另案）

> 主理人裁定（T-20261210-14 路线 C 的 A1 短期修法）：只做算法侧 `use_imu=false`，不改地图/world/PCD/
> 判据/阈值/gate/locloss。施工见本次提交（T-20261211-01）；证据 `evidence_hdl_use_imu_false/`；note/04 登记。

| 项 | 读数/结论 |
| --- | --- |
| 改动 | `navigation/robots/lite3_bringup/launch/mode_sim_hdl.launch` 的 `use_imu` 默认 `true`→`false`（唯一实质改动；注释同步）；安装件与源逐字节一致（sha256 `02b626b9…`） |
| 代际 | build_key `01c4bf83…`、identity `dd1b3317…`、`libhdl_localization_nodelet.so` `2d517475…`；构建首跑 32 并发 OOM、8 并发重建成功（过程事实） |
| 实载 | `/hdl_localization_nodelet/use_imu=false`（三跑 rosparam 实读） |
| 三跑 | `/hdl_odom` 存活 9.39/9.95/10.02 Hz（echo -n1 + stdbuf hz）；20 s 发散探针中位 **2.70/2.70/3.58 m**（对照 T-15 基线 6.7→568 m 指数发散**已消除**）；readiness **PASS ×3**（`/v8/local/pose` window ≥5、nodes=9 topics=5）；三工况不因定位前置 ABORT |
| place | 实读 7.36–7.37 m（run1/run2 各 3 例）、run3 obstacle 19.232 m；全 >0.15 ⇒ **仿真地图/评测口径问题，已另案**，不宣称 HDL 全修好 |
| 行为面 | nav FAIL ×3；obstacle FAIL/PASS/FAIL（离线 A/A2/B/C/D 5/5 PASS 恒成立，在线随运动可用性变）；cancel PASS/INVALID（行为前置）/PASS |
| 口径 | 指数发散消除与定位前置解锁成立；地图/评测口径与 `hdl_gate`/locloss 缺口仍在 ⇒ **R5-01 出口仍未达**（§2b.11） |

## 33. 2026-12-11 T-20261210-16：安装态 hdl_gate 与 locloss 链补齐（locloss 可判定=FAIL；出口未达）

> 闸门按 T-44 已验证的 attach 口径接入安装态：`/hdl_odom → /hdl_odom_gated`，节点 `hdl_gate`
> （nav_platform 组件 `run_gate_relay.py`）；**正式注入面 = 服务 `/hdl_gate/set_enabled`**（std_srvs/SetBool）；
> `rosnode kill /hdl_gate` 仅旧记录/反控。locloss 用例用 /tmp 图副本把 loc 的 `lio_topic` 指向 gated
> （生产 fixture 未改）；判据/阈值未改，HDL 估计器未改。

| 项 | 读数/结论 |
| --- | --- |
| 接线 | `mode_sim_hdl.launch` 增 `hdl_gate`（in=`/hdl_odom`、out=`/hdl_odom_gated`、`enabled=true` 纯转发）；服务 `/hdl_gate/set_enabled` 实读；kill 反控：pre 9.993 Hz → 节点消失、5 s 0 帧 → `rosrun` 恢复 10.000 Hz |
| 代际 | build_key `00c10355…`、identity `cd09eabb…`、launch 源/安装一致 `d2abfd50…`、`libhdl_localization_nodelet.so` `ce5aabf9…` |
| locloss（原判据） | 服务注入：`stop_delay 0.710 s`（≤1.55）、`coast 0.109 m`（≤0.93）、`after_v 0.0`；恢复 `enabled=True` 后 pose 复流（36 帧/10 s）、复动 **0.0 m**；**新任务未解锁**（BT rejected；local `E_LOCAL_POSE_STALE`）⇒ 机器判定 **FAIL**（**不再是缺 gate 的 INVALID**） |
| 链路 | `localization_ok` 心跳在册；BT `localization gate: /v8/local/localization_ok` 与 `localization lost: mission aborted`；local `localization lost > 0.80 s: task dropped (goal cleared, stop latched)`；`/cmd_vel` 失锁窗零速（`loc_series.tsv`） |
| 边界 | 判据/阈值/HDL 估计器未改；place 7.36–7.39 m 属地图/评测口径另案不动；rearm 未解锁（恢复后 staleness/ok 传播）另记；**R5-01 出口仍未达**（§2b.12） |

## 34. 2026-12-11 T-20261211-02：全仓 PCD 资产底账与 est_gt_ab_probe 注释订正

> 只读登记 **26 张 PCD**（data/maps 20、data/imports 2、navigation/vendored 3（含
> `hdl_localization/data/map.pcd` 符号链接）、note R3-01 ramp_band 1；另注记 gitignore 生成物
> `faster_lio/PCD/scans.pcd` 不计入），逐张 sha256/POINTS/字节/mtime/来源依据/置信度见
> `evidence_map_inventory/01_PCD_INVENTORY.md`；**`lite3.pcd` 现值 sha `047c7257…`，来路待查
> （不编造），与 `sim_venue.pcd`/`lite3_1007*.pcd`/`real_lite3_20261103/lite3.pcd` 的关系均未证**。
> `est_gt_ab_probe` 注释订正为「`/hdl_odom` 在当前 `map_name` 对应地图的 map 系；`mode_sim_hdl`/
> `m2_hdl` 默认 `sim_venue`、通用 `hdl_localization.launch` 默认 `lite3`；比较前先确认实载 map_name
> 与 gt-shift 口径」；`--gt-shift` 默认值与探针行为未改。PCD/launch/world/map/判据/阈值零改动
> （26/26 sha 复算同值）。**R5-01 出口仍未达。**

## 35. 2026-12-11 T-20261211-03：HDL place 地图/评测口径诊断（只诊断，不施工）

> 三臂对照（均 `/hdl_odom` echo -n1 存活、9.4–10.0 Hz）＋原件推导：place 7.36–7.39 m **非单一原因**——
> **配对口径**（注入位 (5.2,2.45) vs GT(0,0) 先验差 5.75 m；lite3+5.2/2.45 稳定跑可到 **0.22 m**）、
> **NDT 弱配准滑动**（同一配对 0.22↔7.37；Arm C lite3+shift0 中位 4.13/终值 4.71/max 9.81）、
> **地图选择**（生产跑用 lite3.pcd→4728 NDT 点，非 sim_venue→40132；两图 0.5 m 占据互相关
> 1089/1135/1223 弱刚性对齐）。Arm A（默认 sim_venue+shift0）三跑 6.436/6.524/6.453 稳定（est≈(5.0,4.2)）。
> 裁定：①映射口径**成立**（主因之一，~5.7 m）→ 建议 **L2「判据/工具默认映射」先做**；②地图不匹配
> **成立**（背景主因）→ **L2「仿真地图/评测口径」**；③NDT 滑动**成立**（方差主因）→ **估计器线**。
> 拟合值（sim_venue 隐含偏移 (5.0,4.2)）仅「诊断候选」。证据 `evidence_hdl_place_eval_2026-12-11/`；
> 顺手关闭底账 N1（x10/x40/x50 注 v1/--frames 10）。**R5-01 出口仍未达。**

## 36. 2026-12-15 T-20261215-08：仿真单一路径收敛（C）与 two_floor 运行级尝试

> 主理人裁定方案 C：仿真唯一权威路径 `subprojects/simulation/ws`（容器同址）；退役旧别名挂载与旧路径环境变量；
> 重建 x86_sim 安装代际并尝试 two_floor 五例运行级。旧 §1–§35 原文不回改；本节为新增同步。

| 项 | 读数/结论 |
| --- | --- |
| 单一路径 | `app_config._path`/`nav_maps.registry` 去旧路径特例；`sim_backends.yaml` allowlist 仅 canonical；two_floor `scene.py`/`two_floor_nav.py` 固定 canonical；活面扫描 `sim_ws` 108→0、`sim_repo` 7→0、`V8_SIM_ROOT` 20→0、`V8_SIM_RELATIVE*` 3→0；无新增含 `v8` 路径 |
| 运行时/容器 | compose 去 `sim_ws`/`sim_repo` 别名挂载只留 canonical；Dockerfile/runtime_env/entrypoint/sim/viz/verify/Console 路径同步；`ros1-slam-sim` 按更新 compose 重建、无 `sim_ws` 挂载 |
| two_floor 工件 | `scene.py` 自检 `changed_or_missing=[]`；`test_scene.py` 15/15、`test_inspection_task.py` 2/2；`worlds/maps/geometry/tasks/configs` 12/12 SAME；apps/graphs/registry manifest sha 更新，路径 canonical |
| 安装代际 | build_key `fc001114…`（`BUILD_RC=0`、identity/ready `95b0cd92…`）；`install/share/simulation/config/sim_backends.yaml` 与源同 sha `642375cf…`；容器 `verify_install.py` rc0；`docker/.env` 指向新代际（不再落旧 c2e0 副本） |
| 运行级 | 五例离线 plan（新安装前缀）rc0，blocked `expected_refusal=E_PLAN_NO_ROUTE`；五例 `--execute` 均 rc=2、preflight rc=5（既有 `nav_isolation.py` 期望冻结 ISO 哈希 e1c9984d… 与实际 56276460… 失配；冻结件不改，改判据载体需授权）⇒ **运行级仍 NOT_RUN，无到达/拒绝判据，不宣称 PASS** |
| 回归 | 容器平台路径套件 5/13/20/16 OK；`test_sim_scene` 6 OK + 9 场景；Console 43+7+JS ALL PASS、registry PASS、Docker 11 OK；`check_console` 仅既有 BT 基线红；nav_isolation/decoupling 既有基线失败未改判据 |
| 边界 | 未改判据/容差/安全授权/真机；镜像未重建（源 Dockerfile 已改，exec 登录环境由 runtime_env 覆盖）；旧安装代际保留；R5-01 出口判定仍为「未达」 |

## 37. 2026-12-15 T-20261215-07：Gazebo 统一测试场与 NIST 收敛结果同步（T-20261215-10）

> 本节由 T-20261215-10 新增同步，绑定 T-20261215-07 的提交、代际、关键读数与 L1；
> 旧 §1–§36 原文不回改。T-07 无编译源码改动、未重建 x86 安装代际，其运行 smoke 为 `ros1-slam-sim-viz`
> 源视图，不得当作最终安装态或当前代际读数。

| 项 | 读数/结论 |
| --- | --- |
| 提交 | `1d5bb031`（feat 统一测试场）、`28d6e1e6`（L1 r1 订正）、`023611d6`（归档 L1 r2 PASS 报告）；只本地 commit 不 push |
| 代际 | 未重建 x86_sim（本卡无编译源码改动）；Console smoke 用 `ros1-slam-sim-viz` 源视图（`/outws` + 临时 roscore 11312，结束清理）；不冒充最终安装态 |
| 统一测试场 | `test_yard.world` 8 件非空单资产 2×4 无重叠、716 links、213,782 B、sha256 `385b57…`；`stairstudy`/`stairstudy_visual` 默认切统一场；9 个 `stair_lab_*` 留离线夹具（`blank` 不入场原样保留） |
| NIST/registry | Console 只留缩放件 `nist_stairs_120_s020x170`，删 `sim_nist` 栈（17→16），原 `nist_stairs_120.world` 降 legacy 保留；`world_registry.json` 三分类 worlds 8 / fixture_worlds 9 / legacy_worlds 4（21 个 `.world` 全分类）；`world_registry.py --check` PASS（8 worlds, 2 maps, 11 stack bindings, +9 fixtures, 4 legacy） |
| 生成物/测试 | worlds 8、maps 8（2 support + 6 ref）、scene 8、preview 6、ui/assets/maps 19→10；删 10 旧 scene JSON + 10 旧 preview PNG；ops 7、Console 43、JS ALL PASS、`test_sim_scene` 6 OK + 9 场景；`check_console.sh` 仅既有 BT 基线红；`write` 未改 `data/maps/registry.json` |
| 运行取证 | agent 重启后 health 16 栈、无 `sim_nist`、`stairstudy` 仅 `test_yard.world`；经 agent 真启停 `stairstudy`，`world_load_assert` PASS（8 模型 + ground_plane）、`/tf_frame_assert/ok=true`；20 旧资源 404、新资源 200；停栈清场（源视图环境，非安装态最终代际） |
| L1 | `note/进度/00_专题/00_v9.1_TEST_YARD_2026-12-15/L1_独立复核报告_T07_r2.md`（r1 对 `1d5bb031` FAIL：路径/证据引用/lint 快照；订正 `28d6e1e6` 后 r2 PASS）；报告另存本目录 |
| 边界/披露 | `web/index.html` 未同步（不在 scope）；旧证据目录 `00_v9.1_CONSOLE_USABLE_2026-12-15` 内 16 栈读数属 T-07 当时口径，后由 T-09 13 栈同步覆盖但不回改；不构成 R5-01 出口 PASS |

## 38. 2026-12-15 T-20261215-08：仿真单一路径收敛（C）与 two_floor 运行级尝试结果同步（T-20261215-10）

> 本节由 T-20261215-10 新增同步，与旧 §36 并存（旧节不回改）；绑定 T-08 提交、代际、读数与 L1 边界。

| 项 | 读数/结论 |
| --- | --- |
| 提交 | `1b7eaf52`（feat 单一路径 C 与运行级尝试）、`f727adab`（L1 r1 订正：白名单 363/证据引用/读数落盘）、`fbb024d8`（归档 L1 r2 PASS 报告）；只本地 commit 不 push |
| 代际 | x86_sim build_key `fc001114…`（`BUILD_RC=0`，identity/ready `95b0cd92…`）；`install/share/simulation/config/sim_backends.yaml` 与源同 sha `642375cf…`；`docker/.env` 从 c2e0 指向本代际、`ros1-slam-sim` 重建无 `sim_ws` 挂载、容器 `verify_install` rc0；旧 c2e0 代际保留 |
| 单一路径/工件 | 唯一权威路径 `subprojects/simulation/ws`（容器 `/opt/ros1-slam/subprojects/simulation/ws`）；7 活根 `sim_ws` 108→0、`sim_repo` 7→0、`V8_SIM_ROOT` 20→0、`V8_SIM_RELATIVE*` 3→0；历史 note 白名单 363；two_floor `scene.py` `changed_or_missing=[]`、`worlds/maps/geometry/tasks/configs` 12/12 逐字节同、manifest 17 条 sha 齐；`test_scene` 15/15、`test_inspection_task` 2/2 |
| 运行级 | 新安装前缀五例离线 plan rc0（blocked `E_PLAN_NO_ROUTE`）；五例 `--execute` 均在窗口预检拒窗（attempt rc=2、preflight rc=5；`nav_isolation.py` 期望 `LEGACY_SHA=e1c9984d…` 与实际冻结 `v3_isolation.sh` sha `56276460…` 失配，旧 ISO 仍含旧布局/包名），未派生 Gazebo/ROS 节点，五窗口仅回执/预检日志 ⇒ **运行级 NOT_RUN/阻塞，无到达/拒绝判据，不宣称 PASS**；改判据载体另授权（后续 T-11 承接） |
| 回归/门禁 | 容器平台套件 `test_sim_backends` 5、`test_asset_paths` 13、`test_navigation_app` 20、`test_app_carrier_mode` 16 OK；`test_sim_scene` 6 OK + 9 场景；Console 43 + ops 7 + JS ALL PASS、`world_registry --check` PASS、Docker 11 OK；`check_console` 仅既有 BT 基线红；`test_nav_isolation` 2F/12E、`test_decoupling` 1F、`test_paths` 2F 为既有基线；`docs --check` 04 559≠537；lint 725/41/569/24/0（快照） |
| L1 | `note/进度/00_专题/00_v9.1_SIM_PATH_CANONICAL_2026-12-15/L1_独立复核报告_T08_r2.md`（r1 对 `1b7eaf52` FAIL：历史白名单 356≠363 与证据引用；订正 `f727adab` 后 r2 PASS）；报告另存本目录 |
| 边界/披露 | 镜像未重建（源 Dockerfile 已 canonical，登录环境由 runtime_env 覆盖，静态 env 残留旧路径）；真机/ARM 未做；R5-01 出口仍「未达」；本节不覆盖/洗白旧 §36 |

## 39. 2026-12-15 T-20261215-09：默认 estimator 全量切 super_lio 与适配层存图结果同步（T-20261215-10）

> 本节由 T-20261215-10 新增同步，绑定 T-09 提交、当前安装代际、读数与 L1 边界；不把源视图 Console 读数写成最终安装态全矩阵。

| 项 | 读数/结论 |
| --- | --- |
| 提交 | `2471d945`（feat 默认 super_lio 与适配层存图）、`a98064dd`（L1 r1 订正：对照频率读数/节引用/残余默认路径披露）、`7064c0c5`（归档 L1 r2 PASS 报告）；只本地 commit 不 push |
| 代际 | x86_sim build_key `c5587021…`（构建容器 exit 0；identity/setup/python inventory sha `3c5c6b29…`/`42e35f97…`/`e4be182d…`）；13 对源/安装关键文件 sha 相同（super_lio_adapter launch/output_adapter、`super_lio_sim.yaml`、7 默认 launch、a6/ localization_compare）；`docker/.env` 指向本代际，`ros1-slam-sim` 重建，登录环境 RPP/plugin/model 新前缀、无 `/opt/ros1-slam/sim_ws`、`verify_install` rc0；构建后台包装在 600s 截断但容器继续完成并 exit 0（证据注明） |
| 默认入口 | 7 处 launch `estimator` 默认 `super_lio`（`gazebo_sim/{m1_mapping,m2_mapping,lio_sim}`；`bringup/{lio_mapping,mode_mapping,m2_mapping_sim,scan_nav_sim}`）；活面 `default="faster_lio"` 0 命中；显式 `estimator:=faster_lio` 对照可运行；语义标识（a6 backend-name / m2_extrinsic_ab estimator-mode / 标定 profile estimator.mode / 定位源枚举）已披露未改 |
| Console/存图 | 13 栈（删 `mapping_m1_super`/`scan_flat_super`/`scan_ramp_super`）；`mapping_m1`/`scan_flat`/`scan_ramp`/`mapping_save` 默认 super_lio；`world_registry --check` PASS（8 worlds, 2 maps, 9 stack bindings）；适配层项目侧 PCD 导出 + `mapping_save` 归档 `data/console/saved_maps/archive/map_20261215_224219.pcd`（61,488 点 / 983,996 B，finite true）；`data/maps` 根 PCD 0、registry 未改；上游 `super_lio` 未改 |
| 安装态/运行读数 | `m2_smoke.sh stageA` PASS 10/0（posesrc `/super_lio_output`、drift 0.487≤0.5、点云 10.0Hz、IMU 200Hz、飞点 0.0014、RTF 0.445）；`stageB` PASS 8/0（到达 13.88s、偏差 0.063m、pose 错误 0）；Console 源视图 `mapping_m1`/`mapping_save`/`scan_flat`/`scan_ramp` 默认 super_lio、无 `/faster_lio_online`（`/Odometry` 8.4–10.1Hz、`/nav/local/pose` 9.31/9.12Hz、bag 4.0s/1660 条）；`loc_sim_hdl` 仅启停/话题观测（8.355/8.687Hz），**R5-01 HDL 阻塞在册，不宣称定位 PASS**；显式 faster_lio 对照 `/faster_lio_online`、`/Odometry` `average rate: 10.026` |
| L1 | `note/进度/00_专题/00_v9.1_SUPERLIO_DEFAULT_2026-12-15/L1_独立复核报告_T09_r2.md`（r1 对 `2471d945` FAIL：对照 9.997Hz 读数无证据；订正 `a98064dd` 后 r2 PASS）；报告另存本目录 |
| 边界/披露 | 真机/ARM 实载 **NOT_RUN**，不宣称已验证；镜像未重建（静态 env 残留旧 `GAZEBO_*` 路径已披露）；`loc_sim_hdl` 不构成定位 PASS；R5-01 出口仍「未达」，待 T-11–T-15 重评；旧节不回改 |


## 40. 2026-12-16 T-20261215-11：冻结隔离载体重基与 two_floor 运行级五例

- **P8 载体**：冻结隔离载体按 canonical 单一路径重基并回写 `note/05`/`note/07`（旧→新 sha：v3 `56276460…→4d944694…`、
  nav_isolation `457ea112…→3c94fcd3…`、test `0767f0cf…→254569c3…`、_iso_alt_wrapper `88768ee3…→7ca82e21…`、
  v_window_preflight `556604af…→17bebec6…`）；正负对照 `v3 selftest 10/10`、`v_window_preflight 5/5`、
  `x86_variant 2/2`、`test_nav_isolation 39/39`、容器 `nav_window_preflight rc=0`（`ISO_RC=0`）。
- **代际/容器**：x86_sim `build_key=a1916d7a3bd4275383cffb023079231d93a125ef1541a5ccff73a01290981f63`
  （`BUILD_RC=0`，ready identity `1acebef1…`）；容器 `verify_install.py rc=0`、登录环境 canonical、`sim_ws_exists=no`；
  证据 `00_v9.1_R5-01_T11_TWO_FLOOR_2026-12-15/`。
- **two_floor 五例（最终代际）**：`upper_detour` PASS（validation ok，517 poses/8 local plans/level[10]）、`blocked` PASS
  （validation `ok=true`/`E_PLAN_NO_ROUTE`、无 path、1071 poses）；`default`/`upstairs` FAIL（rc6，`local_arrived=false`，
  trace 末 `E_LOCAL_SUPPORT`，首段上行台阶口因 v3 互斥 cell 的 `declared_transfer` 关联失败）；`downstairs` FAIL（app_rc0
  到达但 trace validation `linear command integral does not explain observed Z motion`，边界渐近期间本地持续 z 指令累计）。
  根因位于 `navigation/algorithms/tracking/tracking/track.py`（v3 互斥 cell 跨面过渡），该文件不在 T-11 作用域，本卡
  `navigation_diff=none` 未改；**结果 2/5 PASS，阻塞如实登记，不宣称整体 PASS**。允许作用域内已完成场景夹具/受控投影开关、
  载体 v3 cells 支撑与下行公共边界连续下行修复（`test_gazebo_carrier3d` 17 + `test_scene` 16 = 33 passed）。
- **出口口径**：R5-01 出口仍**未达**；two_floor 运行级待含 `navigation/` 作用域的后续卡修复 tracking 互斥 cell 过渡后复跑；
  真机/ARM 仍 NOT_RUN。L1 独立复核报告另存本卡证据目录；旧节原文不回改。


## 41. 2026-12-16 T-20261215-12：P4 HDL 地图/评测口径对齐与四工况

- **对齐**：world `m1_world` + 同源 collection `scan.pcd`，按 `frame-transform 0,0,0.45,0,15.0` 派生对齐 PCD
  （证据夹具，未动 `data/maps` 正式面/registry）；原 tilted PCD 的 HDL TF -16.6° 俯仰/ perception 地面误聚障碍消除，
  place 0.029–0.040 m（限0.15）。
- **四工况（安装代际 a1916d7a，p4_judge 原判据）**：normal FAIL（140s，est 0.150/gt 0.839/BT 未 reached，HDL 运动漂移）；
  obstacle PASS（离线 5/5 + 在线 zero1.67s/pen0）；locloss FAIL（服务注入 success/enabled=False、stop0.367s/coast0.022m、
  恢复不动，但 rearm bt_reached false）；cancel PASS（zero11.80s/5s 位移0.0048m/replay PASS）。**2 PASS / 2 FAIL**，
  不宣称 P4 全过；剩余阻塞属 HDL 运动期估计漂移（估计器线）；R5-01 出口仍「未达」；证据
  `00_v9.1_R5-01_T12_HDL_2026-12-16/`，L1 另存。


## 42. 2026-12-16 T-20261215-13：SCAN 最终代际四工况回归

- 代际 a1916d7a…、默认 super_lio、v_scan_bt.sh 独立四例（7/7 节点，退净空，11313=0），判据/阈值/场景未改。
- 结果：normal PASS（reached 31.93s/dist_end 0.034/path120）；obstacle INVALID（p4_bt_probe 120s readiness 未成立）；
  cancel 整体 FAIL（new PASS：ack 1:cancelled/归零 0.101s/5s 位移 0.0m；legacy INVALID：lio_moved false 0.1847<0.25，
  gt 0.2677 成立）；locloss FAIL（kill super_lio_online 后 cmd never zero）。历史 FAIL 原件保留；不宣称四工况全过；
  R5-01 出口仍「未达」；证据 `00_v9.1_R5-01_T13_SCAN_2026-12-16/`，L1 另存。


## 43. 2026-12-16 T-20261215-14：FAR / Safety / OPN-03 三项裁定落册

- **FAR**：保持实验后端，不参与 Support 主线验收、不阻塞 R5-01（依据 `note/架构/FAR后端评估_2026-11-25.md`；T-12 HDL 对齐后可另案重评）。
- **Safety**：仅闭合仿真/安装态安全链授权边界（候选源/唯一写者 /cmd_vel=safety、hold/estop/失联/cancel；R3-02 六场景 6/6、
  安装态 8e501e59 探针、T-12 locloss/cancel 读数）；真机最终授权 `NOT_RUN`，不签真机许可。
- **OPN-03**：在线 CAP 保持未授权、离线 `traversability.public` PASS（R3-04R/R3-05R README）；本包不新增在线消费者，
  不把在线 CAP 写成 R5-01 通过项；另裁条件记册。证据 `00_v9.1_R5-01_T14_RULINGS_2026-12-16/`；R5-01 出口仍「未达」。


## 44. 2026-12-16 T-20261215-15：R5-01 最终代际全矩阵门禁与出口评估

- 冻结代际 a1916d7a…（生产面自 77954c9e 无改动、verify_install rc0、identity 1acebef1…）；真机/ARM NOT_RUN。
- 最终代际读数：P4 HDL 2 PASS/2 FAIL（normal/locloss 运动期估计漂移）；two_floor 2/5（tracking 互斥 cell 阻塞）；
  SCAN normal PASS/obstacle INVALID/cancel 双口径整体 FAIL/locloss FAIL；T-09 m2 stageA/B 读数属 c5587021 代际不互换。
- 门禁：host dev gate sim-viz 未运行未解析 rc=N（gate_rc=9），容器 gate 见证据；docs 04 段数 566≠537（既有基线）；
  不得以链 rc 代替成员判读。**R5-01 正式出口仍「未达」**，剩余项见 `00_v9.1_R5-01_T15_FINAL_2026-12-16/README.md`；
  证据落本目录；L1 另存。


## 45. 2026-12-16 T-20261216-03：HDL 定位链恢复（IMU 预测＋原生 global_localization）

- 根因：粗 NDT `2.0`/降采样 `1.0` 下 IMU 预测路径发散；Gazebo 指令阶跃加速度尖峰在细参数下不是根因；
  最终安装代际 `c05e56ba…`（identity `5557aaf8…`、verify_install rc0）固化仿真默认 `use_imu=true`、
  NDT `1.0`/`0.3`、`use_global_localization=true` 与对齐地图 BBS 参数（平移 ±10 m，单次查询 4.17–5.05 s）。
- 生产改动 3 件：`hdl_localization.launch`（参数显式化＋原生 `hdl_global_localization_node`、`status_topic=/status`）、
  `hdl_status_adapter.py`（默认 `/status`）、`mode_sim_hdl.launch`（仿真默认与 BBS ±10 m 透传）；第三方/判据阈值未改。
- 运行态与重定位：13 节点链就绪、`/status` `/nav/local/loc_converged` `/nav/local/loc_quality` 活体；`/relocalize`
  3/3 ok，dwell 后窗口 xy 0.0174–0.0493 m、yaw≤0.0153 rad（错先验时 2.03–3.32 m 被纠正）。
- P4 四工况（原 `p4_judge.py`）：基线评测图 2 PASS/2 FAIL（normal/locloss 仅 BT `WaitArrival 0.05` 与 local
  `goal_tolerance_m=0.15` 不匹配）；按 R4-01C 先例在评测夹具副本把 local 容差设 0.005（归档 `fixtures/`，
  生产夹具/判据/阈值未改）后 **4 PASS/0 未通过**：normal PASS（gt .024/est .001+bt reached；probe travel 1.463 m）、
  obstacle PASS（离线 5/5+在线 zero 1.37 s/pen 0）、locloss PASS（stop .260 s/coast .006 m/恢复不动/rearm 解锁）、
  cancel PASS（zero 11.98 s/5 s move .0078 m/replay PASS）；中间失败证据均保留。
- 边界：真机/ARM NOT_RUN；mcl_3dl/LIO 仅评估未实装不宣称；R5-01 出口仍「未达」（他项未闭合）；
  证据 `00_v9.1_R5-01_HDL_RECOVER_2026-12-16/`；L1 另存。


## 46. 2026-12-18 主理人裁定：FAR/PCT 纳入验收

- **裁定**：FAR、PCT 纳入 R5-01 全局规划验收；§43 的 FAR 实验后端排除口径按本裁定更新。FAR 保持原生滚动
  `WaypointStream` 语义、不伪装完整 `Route`；PCT 按 `global_pct` 洁净室多层断层/Route 语义核验；CAP-05 完整 Route
  门禁与真机/ARM NOT_RUN 不变。
- **在册状态**：PCT：`T-20261217-01`（`global.pct` 套件、15 项测试、独立 L1 PASS）且 `T-20261217-03` PCT+MCL
  组合实跑 PASS；FAR：`T-20261216-05`（`global.far` 套件、79 项测试、独立 L1 PASS），`T-20261217-03` FAR 官方案例
  因地图单格空洞 FAIL、补充直线任务 PASS（FAIL 原件保留）。
- **门禁/出口**：两算法须纳入最终代际全矩阵与 R5-01 复评；R5-01 正式出口仍「未达」，本裁定不改变已录失败/未跑状态；
  证据 `00_v9.1_RULING_2026-12-18_FAR_PCT_OPN06/`。


## 47. 2026-12-18 主理人裁定：OPN-03 公共通行评估有限在线切片

- **裁定**：OPN-03 剩余子项落册于 `00_v9.1_OPN-03_裁定_2026-12-18.md`：采用现行
  `TerrainObservation`/`TraversabilityAssessment` 契约；能力证据来自机器人实测、Console 允许手动填写（保留来源/
  证据域，仿真统计不自动转为真机 tested）；核心纯库 + 按需适配/服务；测试任务可按场景选择搭配建图/定位/全局/
  局部等算法，公共通行评估为可选输入（当前 Console 场景目录仅全局算法选项，多角色搭配另切片实现）；
  先硬约束后代价、迟延取保守上界/减速度取保守下界；超时/旧数据/丢包/版本不符退化为 hold，不复用旧评估；
  CAP-05 完整 Route 与 FAR WaypointStream/PCT Route 语义不变；批准有限在线切片仅限仿真/测试任务、不接真机/ARM、
  评估恒 `grants_motion=false`。
- **现状/出口**：离线 `traversability.public` PASS 保持（R3-05A，12 项夹具，独立 L1）；在线消费者尚未实现/
  未验收（**NOT_RUN**），不写 PASS；真机/ARM NOT_RUN，R5-01 正式出口仍「未达」；不改 Safety 最终许可/冻结阈值。


## 48. 2026-12-18 T-20261218-08：FAR+SCAN 接入 Console 与 far_node 根因修复（M1 仿真）

- **far_node 根因**：stale 支路改为 `_cancel_seq, cancel_payload`，不再把闭包 `frame`（世界系）覆盖成取消报文
  （新增 AST 回归 `test_stale_cancel_does_not_rebind_world_frame`）；身份瞬时拒绝根因是 FAR(C++) 与适配器(Python)
  各自缓存 `/clock` 的几十毫秒正偏差 → 增加 `RESULT_CLOCK_SKEW_S=0.05` 有界窗口 + `detail` 诊断 + `valid_from`
  钳位，时钟回滚仍严格永久拒绝 `clock_invalid`，既有回滚合同与测试未放宽；FAR 套件 **82 passed, 1 skipped**。
- **bridge/launch**：`far_scan_bridge.py` 的 `~frame` 空值继承 incoming（空则 `map`）、显式可覆盖，输出 `/initial_path`
  与 `/scan_planner/goal` 用全新 `Header`（复制 seq/stamp）不篡改 incoming（16 项 ALL PASS）；`scan_far_sim.launch`
  移除 `waypoint_timeout_s=300` 规避，恢复 far_stack 默认 `10.0 s`。新安装代际
  `f2521ea2bef977239213ab80e79f96796b688dd17f2e7ac457956daa6ed17308` 构建 rc=0、容器内 `verify_install` rc=0，
  安装的 far_node/bridge/launch 与源码 sha256 一致。
- **M1 仿真复跑**：经 Console 场景下发两次独立实跑均 **PASS**（API `run-20261218-152154-44dd0f`、UI
  `run-20261218-152629-269bbc`）；次轮 `probe.json` verdict=PASS，BT `outcome=reached`、`/robot/scan/arrived=True`、
  `gt_dist_to_goal_m=0.0897`、`est_dist_to_goal_m=0.1008`、`gt_travel_m=1.4332`、`est_travel_m=1.3962`，checks 全 true；
  `/nav/3d/global/status` `rejected_results=0`、`stale_waypoints=0`、`bad_results=0`、`unassociated_waypoints=0`；
  `waypoint_timeout_s: 10.0`，bridge 日志 `frame=auto(inherit)` → `resolved: map`。默认 10 s 下两点的静态滚动路径在到点后
  因结果不再刷新触发一次 stale（`invalidations=1`），末帧 `ok=false, reason=E_FAR_CANCEL_UNACKED, points=0`，BT
  `path_state=failed` 但 `outcome=reached`；全程无 `E_FAR_TERRAIN` / `E_FAR_REFERENCE_RESULT`，该末态如实登记不掩盖。
- **Console 接入**：`scenarios.json` 新增 `far_scan`（`m1_official`/`bt`/`far_scan`/`navigate_with_planner.xml`/仅 `execute`），
  `scenarios.py` 白名单命令经 `ros1-slam-sim` 容器隔离 ROS 11323 / Gazebo 11355（支持 `V8_FAR_SCAN_INSTALL_PREFIX`）；
  `console.js`/`console.html`/README 同步字段禁用与提示；`test_scenarios_api.py`/`test_console_ui_features.py` 补正负控/
  幂等/单活跃与 UI 断言。宿主 11 模块 **61 tests OK**、pytest 契约+地图 **21 passed**、ops **7 passed**、node **ALL PASS**；
  `check_console.sh` 仅 `test_bt_config.py` 既有 2 FAIL（与 `00_v9.1_CONSOLE_USABLE_2026-12-15/test_bt_config_baseline_HEAD.txt`
  逐行一致，nav_bt 不在本卡作用域未改）。
- **出口/边界**：旧失败证据与 T-07 原件不回改；`scan_planner` 上游、冻结阈值/判据与 Safety/OPN-03 边界未改；
  真机/ARM **NOT_RUN**；**R5-01 正式出口仍「未达」**；证据 `note/进度/00_专题/00_v9.1_FAR_SCAN_FIX_CONSOLE_2026-12-18/`。


## 49. 2026-12-18 T-20261218-09：Console 低项收口、FAR 旧失败作废与手动待办登记

- **Console 低项**：`v_scan_far.sh` 对非空但缺 `setup.bash` 的安装前缀 FATAL 退出 rc=2（负控
  `t09_prefix_bad.txt`）；`scenarios.py` 输出 `install_prefix`（环境变量值或 `container-default`），
  `agent.py` 场景状态与 `console.js` 日志头部 `install=...` 回显，README/测试同步；Console 宿主
  61 unittest、node ALL PASS；8780 agent 重启为 PID 850891（127.0.0.1、带 f252 前缀），
  `/api/scenarios`、`/api/capability/summary` 由 404 -> 200。
- **FAR 旧失败作废/复评**：按主理人 2026-12-18 授权物理删除并作废 `00_v9.1_MCL3DL_接入_2026-12-17/`
  下 `far_mcl_probe_fixture.json`、`far_mcl_goal_fixture.json`、`far_mcl_probe_alt.json`、
  `far_mcl_goal_alt.json`、`far_launch.log`（旧 FAR+mcl_3dl+local_native 官方 goal 单格空洞 FAIL 与默认超时失败）；
  补充直线 PASS 原件 `far_mcl_*_alt_pass.json` 保留；旧失败不再作为未闭项/验收依据。
  新代际 f252 独立复评（FAR+SCAN M1 官方 goal=(-0.85,-1.25)，70 s）：probe **PASS**，`bt_outcome=reached`、
  `/robot/scan/arrived=True`、`gt_dist_to_goal_m=0.1062`、`est_dist_to_goal_m=0.1476`、`gt_travel_m=1.4192`、
  `est_travel_m=1.4655`；`rejected_results=0`、`stale_waypoints=0`、`bad_results=0`、`waypoint_timeout_s=10.0`，
  默认 10 s 到点后 stale 一次（`invalidations=1`、末帧 `E_FAR_CANCEL_UNACKED`/`points=0`，BT `path_state=failed`/`outcome=reached`），
  全程无 `E_FAR_TERRAIN`/`E_FAR_REFERENCE_RESULT`。与 §48 两次 Console 实跑一致，以 FAR+SCAN 为 FAR 现行官方口径。
- **手动待办口径**：two_floor、SCAN 残余（obstacle INVALID/cancel legacy INVALID/locloss FAIL）与 OPN-03 在线切片
  均按主理人 2026-12-18 指示从自动待办移出，记为“用户通过 Console 任务台手动测试待回填”，不排自动测试卡、
  不因移出改写历史读数或提前写 PASS；OPN-03 在线消费者仍 **NOT_RUN**。P4 HDL 按建议保留生产阈值、沿用已登记
  `arrival005` 评测夹具在最新代际最终复评（本卡仅登记，未冒称已复评）。
- **能力/边界**：机器人能力表按用户口径延后填写，当前口头默认 ≤13 cm 楼梯、≤30° 坡，不写入能力表、
  不宣称 `tested`；R4-03 F/G/H 本地残余与 Console 多角色算法组合另排后续切片；真机/ARM **NOT_RUN**；
  **R5-01 正式出口仍「未达」**；证据 `note/进度/00_专题/00_v9.1_CONSOLE_CLEANUP_2026-12-18/`。


## 50. 2026-12-18 T-20261218-10：P4 HDL 最新代际 f252 arrival005 四工况复评

- **代际/夹具**：x86_sim 最新安装代际 `f2521ea2…`；外部 Gazebo+HDL 链（`mode_sim_hdl.launch` + T12 对齐地图夹具），
  评测夹具沿用 T-20261216-03 已登记副本（`local_native_app_mapped_hdl.yaml` goal_tolerance 0.005 / graph arrival005 /
  `m1_world_scan_map.pcd`），`p4_judge.py` 未改、阈值未改。
- **结果（原判据，2 PASS / 2 未通过，judge_rc=1）**：
  - normal **FAIL**（`nav_probe` 140 s：gt 0.376 m / est 0.393 m、BT `outcome=failed`、travel 1.065 m）；
  - obstacle **PASS**（离线 A2/A/B/C/D 全 PASS；在线 box [1.193,-0.1]、pen 0、zero 3.36 s、deleted）；
  - locloss **FAIL**（stop_delay 0.101 s、coast 0.006 m、恢复不动 pass=true；但 rearm `bt_reached=false`、
    `rearmed=false`，travel 1.2048/1.2358 m）；
  - cancel **PASS**（ack 1:cancelled 2.405 s、5 s 位移 0.0102 m≤0.05、replay PASS）。
- **披露**：与 T-20261216-03 c05e56ba 历史 4/0 不同，f252 复评未保持 4/0；旧证据与本次失败原件均保留，不造绿、
  不改阈值/判据。首次误在无 GPU 的 `ros1-slam-sim` 容器整组运行（1 PASS/3 未通过）仅作诊断保留；最终判定为
  `ros1-slam-sim-viz` 逐项复跑（`p4_viz/judge_root`）。nav/loc 失败原因未定，需另诊断；真机/ARM **NOT_RUN**；
  **R5-01 正式出口仍「未达」**；证据 `note/进度/00_专题/00_v9.1_P4_HDL_FINAL_2026-12-18/`。


## 51. 2026-12-18 T-20261218-11：Console 多角色算法组合与 BT 接入

- **角色化目录/API**：`scenarios.json` 三个场景增加 `roles`（`mapping/localization/global/local`）白名单与默认：
  two_floor（prebuilt_map/carrier/support|pct/local_native）、p4_hdl（prebuilt_map/hdl/support|far/local_native）、
  far_scan（super_lio|faster_lio / mcl_3dl / far_scan / scan_planner）。`scenarios.py` 校验 role 集/选项/默认唯一/
  global 与 algorithm 一致；`validate_request` 兼容省略 roles 的旧请求，拒绝非法 role/选项/冲突；`build_dispatch`/state 带 roles；
  `far_scan` mapping 经 `FAR_SCAN_ESTIMATOR` 透传（`v_scan_far.sh` 仅接受 super_lio|faster_lio，非法 rc=2）。
- **UI/测试**：场景卡片提供 建图/定位/全局规划/局部规划 四角色选择并随 body 发送 roles（global 同步 algorithm）；
  `test_scenarios_api`（roles 目录/非法 role/冲突/estimator 透传/state）与 UI 静态断言 11 tests OK；Console 宿主 11 模块
  61 unittest、node ALL PASS、`node --check console.js` rc=0；`bash -n v_scan_far.sh` rc=0；非法 estimator 负控 rc=2。
- **边界**：仅角色描述/校验/透传，不改场景固定角色链的实际算法与真实仿真（本轮未重跑仿真）；真机/ARM **NOT_RUN**；
  **R5-01 正式出口仍「未达」**；只 commit 不 push；证据 `note/进度/00_专题/00_v9.1_CONSOLE_MULTIROLE_2026-12-18/`。
