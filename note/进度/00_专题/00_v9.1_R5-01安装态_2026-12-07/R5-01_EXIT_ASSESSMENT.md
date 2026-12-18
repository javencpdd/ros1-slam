# R5-01 正式出口评估（2026-12-08）

> 最新更新时间：2026-12-15

- 任务：`T-20261208-13`；安装代际 `ee805c11…`（identity `fb36267d…`）。
- 依据：`R5-01_RESULT_MATRIX.md`、各 L1 报告与 `evidence_*` 原始日志。
- **2026-12-10 同步**：并入外参修复链与 under 口径裁定，见 §2b；§1/§2/§4 原文不回改，以 §2b 为准读；**出口判定仍为「未达」**。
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
| SCAN 取消（T-45 诊断代际） | **PASS（legacy/new 双口径）** | 代际 `05f0d710…`/identity `983aa134…`、提交 `a4b492b6`；GT 前置 **0.2713/0.2505 m**、归零 **0.101/0.101 s**、停稳 **0.0/0.0 m**；矩阵 §8；旧 `2d8b2700…` 两跑 0.5097/0.015 m FAIL、`1c678d77…` 三跑 0.0746/0.1656/0.6605 m FAIL（§8 T-43）原件保留，正式换代另裁 |
| TF | localization.tf_negctl/extrinsics 等安装套件 PASS | 12 计划矩阵 |
| lite3 | x86_64 构建目标登记；ARM 实载 NOT_RUN | `README.md` §3 |

- 2026-12-08 补记：B0-4 缺省重复中 Stage A 单次判据 PASS（A④ 0.0021），但
  `lio_loop=15.8 m`、分析口径末端 24.5 m；**该 PASS 不是 LIO 稳定，也不改变本评估的出口判定**。

## 2. 未闭合项与阻塞

| 项 | 当前 | 阻塞 / 责任 / 退出 |
| --- | --- | --- |
| LIO / Stage A | 两轮 A④ 2.23%/10.23%；T-20 补采（`2d8b2700…`）raw 0/1,782,894、锚点正确；B0 陀螺契约成立（差≤1.19°），但逐点 `time` 全 0、C16 `curvature=0`；B0-4 缺省重复 A④ 0.0021 PASS 但 `lio_loop=15.8 m`、末端 24.5 m；结论降级为“转向触发、机制未定”；T-26 输入侧 time 已修（代际 `6e2319fc…`，294/294 帧非零），T-27 消费侧 C16 仍 `curvature=0`，同轮 A④ 0.1220/`lio_loop=114.714 m`；T-29 Velodyne 诊断 A④ 0.1213/`lio_loop=54.064 m` 仍发散，B 证伪；T-33 C16 消费 time（vendored 第二例外）后三跑 A④ 0.1182/0.1398/0.1515 FAIL、分析末端 383.6–663.1 m ⇒ **A 不足**；T-38 卡 B 只读 dump（`1c678d77…`）三跑 1 PASS/2 FAIL、A④ 0/0.0882/0.3656，15.977 s 无内部异常，turn 后 `cov_ba`/`cov_grav` 先越界（三跑一致） | 逐点 time 链已修至消费端仍不收敛；零偏/重力协方差先异常但机制未定；T-52 逐帧：首持续异常均在 GT 转起后 **0.145–0.232 s**（yaw −0.54..−1.01°、位置 0.051–0.094 m），最早直接证据在扫描-地图更新侧，IMU/deskew/丢帧/饥饿/状态先兆均排除；T-53 2.4 m：首秒亏损放大 3.6–5.6×、首异常 +0.085..+0.179 s，但地图/历史混杂，仅证敏感；T-54 直接 pre/post：pre 随 IMU（复演 ≤0.22°/扫描），首秒 Σd_yaw **−2.92°**；T-55 time 清零：Σd −2.06°（仅减约 **29%**）且 lio_loop 54.2 m/A④ 31%，非修复；T-56 对应面 GN：corr **0.941**、同号 23/24、Σgn 占 **58%**（首秒 73%）⇒ 对应几何，滤波跟随；T-57 阈值 0.05：Σd −3.36 vs −2.23、effect −59.8、loop 20.4→80.5 ⇒ 更差，转选项 2；T-58 门控分解：首秒 Σd −3.974°、valid −1.705°、stale（valid_corr 拒绝仍入选）−2.060°、平面拒绝若入选 −75.4°（矩阵 §18）；调参/进一步输入对照另裁；退出：修后 A④<1% **且** LIO 轨迹与 GT 一致可重复；A④ 单独不足 |
| P4 HDL 四工况 | 安装链 `/hdl_odom` 10 Hz 可起；`place` est_gt 11.8/31.9 m；对齐探针 t+3 接近、t+10/-49 m、t+20/-382 m | HDL 仿真定位发散（同 LIO 族）+ `hdl_gate` 缺失；责任算法/运行门禁；退出：HDL 稳定且 gate 可注入后跑四工况 |
| SCAN 正常 | FAIL：重规划段漂移、dist_end 3872.659 | 与 LIO 同族；责任算法/建图线；退出：稳定到点 |
| SCAN 取消换代 | 行为 **PASS**（T-45，见 §1）；`05f0d710…` 非 57/2/2 在册代际 | 正式换代须另裁；`2d8b2700…` 两跑与 `1c678d77…` 三跑 FAIL 原件保留（§8 T-43）；不影响其余安装态验证 |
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
- T-45 `a4b492b6`（代际 `05f0d710…`、identity `983aa134…`）：SCAN 取消修正（cancel mux priority 2 + 桥 20 Hz 零速 + hover 不自解锁）；warmup 两跑 GT 前置 **0.2713/0.2505 m**、归零 **0.101/0.101 s**、停稳 **0.0/0.0 m**，legacy/new 双口径 PASS；阈值 5 s/0.01 m 未改；`../00_v9.1_SCAN取消修正_2026-12-08/README.md`、矩阵 §8。旧代际 `2d8b2700…` 两跑、`1c678d77…` 三跑 FAIL 原件保留（§8 T-43）。
- T-52 `57853066`（B1–B3、T52 补录、deskew-off 天然对照）：首持续异常均在 GT 转起后 **0.145–0.232 s**（yaw −0.54..−1.01°、位置 0.051–0.094 m），最早直接证据在扫描-地图更新侧；IMU/deskew/丢帧/匹配饥饿/状态先兆均排除；`evidence_lio_turnwindow/`、矩阵 §12。
- T-53（2.4 m 转向点三跑）：首秒亏损放大 3.6–5.6×、首异常 +0.085..+0.179 s，但缩短直行同时改变地图范围/运动历史，仅证“敏感”；矩阵 §13。
- T-54 `5255055d`（第四例外，默认关）：直接 pre/post 显示 pre 随 IMU（复演 ≤0.22°/扫描），首秒 Σd_yaw **−2.92°**、effect ~400、残差 ~0.05 m ⇒ 更新侧；`evidence_update_probe/`、矩阵 §14。
- T-55 `0fdc3fb1`：time 清零 relay 使首秒 Σd −2.92→**−2.06°（仅减约 29%）** 且整段更差（`lio_loop=54.195 m`、A④ 0.3112）⇒ 时间基线/deskew 为次，非修复；矩阵 §15。
- T-56 `c6620317`（第五例外，默认关）：对应面 GN 垂直偏航与 d_yaw **corr 0.941、同号 23/24、Σgn 占 58%（首秒 73%）** ⇒ 对应几何本身带负航向、滤波跟随；矩阵 §16。
- T-57 `45244abe`/`1955bb44`：`esti_plane_threshold` 0.05 更差（Σd −3.21/−3.80/−3.07 vs A −1.42/−2.77/−2.51；effect −59.8；`lio_loop` 均值 20.4→80.5 m）⇒ 0.05 不是修复，转选项 2；矩阵 §17。
- T-58 `d62fc541`/`71ee161e`（第六例外，默认关）：门控分解首秒 Σd −3.974°、valid −1.705°、stale（`valid_corr` 拒绝仍入选）−2.060°、平面拒绝若入选 −75.4°（门控在排除负贡献）；修复 A（清选择位）仅提案、须裁定；矩阵 §18。
- 这些批次只改判读/阻塞/证据，不改判据、阈值、生产件；不改变本评估“未达正式出口”。

## 5. 边界

- 仿真结果不构成真机许可；ARM 实载 NOT_RUN。
- 未 push；后续只在本评估解除对应阻塞后重评正式出口。

## 2b. 2026-12-10 状态刷新（§1/§2/§4 原文不回改，以本节为准读）

**出口判定不变：R5-01 未达正式出口。** 本节只把 2026-12-08 之后的外参修复链、口径裁定与复跑读数并入评估。

### 2b.1 外参根因与修复（T-20261209-12/13/14）

- 根因：仿真 mapping launch 的 `<param value="[…]">` 被 roslaunch 存成字符串；节点
  `nh.param<std::vector<double>>` 回退空 vector，`MatFromArray` 越界读 ⇒ 外参为堆残留未定义值
  （回放诊断：整包点云塌成 1 点；敏感度：零外参 under 1.26° vs 工厂外参 2.45°；提交 25ea2fdb/8092ad4e，
  证据 `evidence_offline_bag/`）。
- 修复：`m1/m2_mapping.launch` 改 `<rosparam>` YAML 列表（提交 9d592c57；代际
  `05314210…`，identity `f6c4941c…`；证据 `evidence_extrinsic_fix/`，L1 PASS）。
- 干净代际 3+3（提交 41605602，`evidence_baseline_clean/`）：结构 6/6 稳（0 Too few/No Effective、
  fly 0.0001、`lio_gt_delta` 0.049–0.120 m）；under 1.493–2.424°（极差 0.931°）。

### 2b.2 航向欠转口径裁定（T-20261210-01，矩阵 §26）

- 相位锁定版 `under_locked` 6 跑 1.611–2.434°、极差 **0.824°**（预锁定门 FAIL）；波动在 LIO 首秒转向响应
  （Δlio 极差 0.740° vs Δgt 0.128°）。
- 裁定：**under（legacy/locked）不得作机制判据**；§10–§25 的 under 判定降为历史读数（提交 47c9bb31；
  证据 `evidence_under_locked/`）。

### 2b.3 节点侧外参校验（T-20261210-02，note/04 第十例外）

- 外参类型/长度(T=3、R=9)/有限值任一不符 ⇒ `LOG(ERROR)`+rc=1 退出；`mapping/allow_fallback_extrinsic`
  默认 false，仅显式 true 回退 R=I、T=0（WARNING）；启动打印实值；YAML 路径同校验（提交 00052334；
  诊断代际 `8139fc47…`、identity `39cb9f21…`；正反控 5/5，证据 `evidence_extrinsic_guard/`）。

### 2b.4 最终代际 Stage A 回归（T-20261210-03，矩阵 §27）

- 代际 `8139fc47…` 上 3 次独立启动：结构门 3/3 全过（fly 0.0001×3、`lio_gt_delta` 0.045/0.097/0.116 m、
  RTF 0.433–0.449、0 Too few/0 No Effective、pcd sha 起停一致、退净零新增）；对照 3+3 无显著退化
  （effect 均值 417.8、res 0.0197）⇒ **LIO 转向发散前置解除**（提交 e3fbe2a6；证据 `evidence_final_baseline_guard/`）。

### 2b.5 SCAN 障碍（T-20261208-07 解阻复跑，提交 55cffc40）——口径已裁定

- **原判据 PASS**：`raw_pts_near=50`、`occ_pts_near=134`（≥20）、避让 0.76≥0.40、breach 0.00、
  到达 0.129≤0.35、还原 `restored=True`；世界件/样张 sha 起停一致；退净零残留。
- **`cloud_pts_near=0` 是分层诊断读数，不是原判据的第三层硬门**：`/cloud_registered` 为 `camera_init`
  系降采样云，诊断半径 `SEE_RADIUS=0.55`，源码注「分层诊断（不改判定）」；**不得把 cloud=0 洗成 >0**。
- **口径已裁定：按原判据 PASS，cloud=0 作诊断限定**（主理人 2026-12-10）。
- 证据 `evidence_scan_obs/run9_clean/`（READING/p4.json/L1 报告）；旧失败轮 run3–run8 原件保留，历史读数不改。

### 2b.6 P4 HDL 三工况（T-20261208-12 复跑，提交 0da0bacb/89ae2637）

- 渲染入口修复生效（`p4_nav_hdl.sh` 改 `src/nav_platform/assembly/cli.py`，render ok:true×3）。
- 三工况仍 **INVALID**：place `est_gt_offset` 32.404/9.999/9.999 m（限 0.15）⇒ 定位未收敛拒绝；
  装配就绪 FAIL（`tooling/far_overlay/env.sh` 同时 source `ws/devel` 与 `ws/.profiles/x86_sim/src` 并前置，旧视图混入；4 节点 cannot launch）。
- **§2「P4 HDL 四工况」阻塞未变**：退出条件仍为「HDL 稳定且 gate 可注入后跑四工况」；locloss 缺
  `hdl_gate` 单独登记、不混算（证据 `evidence_p4_install/rerun2_2026-12-10/`，L1 两轮 round2 PASS）。

### 2b.7 §2 阻塞行读法更新

| §2 行 | 2026-12-10 读法 |
| --- | --- |
| LIO / Stage A | 外参根因已修复；干净代际 3+3 与最终代际 3/3 结构稳定；under 不再作机制判据（§26）。该阻塞项的退出条件（A④<1% 且轨迹与 GT 一致可重复）在外参修复后的跑次上成立；**整体出口仍「未达」**（其余项与出口口径另计） |
| SCAN 正常 | **最终干净代际 PASS**（`8139fc47…`/identity `39cb9f21…`、提交 `c52b5ca0`：`verdict=PASS`、`dist_end_m=0.072`、`arrived=true`、`reached_s=31.29`，矩阵 §29、`evidence_scan/normal_clean_2026-12-10/`）；旧 FAIL（`10644a56…`、`dist_end_m=3872.659`）作历史限定保留，原件不改；**单项 PASS 不构成整体出口** |
| P4 HDL 四工况 | 仿真 IMU 预测路径已固化 `use_imu=false` 且指数发散消除（§2b.11）；安装态 `hdl_gate`/locloss 链已补齐、locloss 可判定=FAIL（rearm 未解锁，§2b.12）；P4 HDL 仍受地图/评测口径限制，出口未达。 |
| SCAN 障碍 | **原判据 PASS**（raw=50、occ=134、避让/breach/到达/还原均满足）；`cloud_pts_near=0` 为分层诊断限定（camera_init 系降采样云 + SEE_RADIUS=0.55，非第三层硬门，不得洗成 >0）；**口径已裁定**（2026-12-10） |
| 独立多层（two_floor） | 离线面已收口（五例 rc0、test_scene 15/15，矩阵 §31）；运行级仍 NOT_RUN，规划待裁；出口判定不变 |
| 其余行（SCAN 取消/FAR/Safety/OPN-03） | 未变 |

### 2b.8 边界

- 出口判定仍「未达正式出口」；本节不将任何阻塞项写成「已解决」。
- 仿真结果不构成真机许可；ARM 实载 NOT_RUN。
- 历史失败记录（run1–run8、nav1/nav2、align_probe、旧代际读数）全部保留、不回改。

### 2b.9 P4 HDL 装配旧视图修复同步（T-20261210-10）

- 提交：施工 `238afe59`、code_ref `6678ecff`、L1 `93a9f30a`（L1 PASS）；证据
  `evidence_p4_install/assembly_fix_2026-12-10/`。
- 修复：install-only 下 `far_overlay/env.sh` 不再 source `ws/devel`、不再前置
  `ws/.profiles/x86_sim/src`；按前缀剔除五变量中 `/opt/ros1-slam/ws/` 旧视图条目，
  并补回 install 前缀；开发态新旧脚本对照 diff 为空（逐字节等价）。
- 复验：容器实测四个 Python 节点 `find_node` 全部解析到 `<gen>/install/lib`；
  三工况 `v8_nodes=9/9`、`cannot launch=0`、NODE 检查 9× ok；`render.json` 三例 `ok:true`。
- 仍阻塞：HDL 发散未解——readiness 唯一红 `/v8/local/pose window=0`；place
  `31.544/9.999/9.999 m`（限 0.15）；nav INVALID、obstacle FAIL（offline
  A/A2/B/C/D 5/5 PASS、online 缺）、cancel INVALID；locloss 缺 `hdl_gate` 单独登记。
- 口径：**装配旧视图问题已修，HDL 发散仍阻塞，R5-01 出口仍未达。** 单项修复不构成整体出口。
- 历史：§2b.6 原文不改（rerun2 三例 INVALID 与失败读数全部保留），本节为更新读法；
  本节只回答「装配旧视图是否修好」，不回答「HDL 发散是否解决」。

### 2b.10 two_floor 离线路径收口同步（T-20261210-12）

- 提交：施工 `06bda6a5`、code_ref `a5dc60e9`、L1 `2b65f501`（L1 PASS）；证据
  `evidence_two_floor_offline/closure_2026-12-10/`；运行级规划 `TWO_FLOOR_RUNTIME_PLAN_2026-12-10.md`（待裁定）。
- 离线面：五例（默认/upstairs/downstairs/upper_detour/blocked）在宿主无 `PYTHONPATH`/`V8_*` 覆盖下
  rc0、`ok:true`（blocked `expected_refusal=E_PLAN_NO_ROUTE`）；`test_scene.py` 15/15；
  工件重生成仅路径元数据/manifest 变（15 件内容逐字节不变，31/31 前缀替换零例外）。
- 运行级：仍 **NOT_RUN**（容器 E_EXEC_BACKEND 未解）；规划件列候选方向待裁定；
  原卡 `T-20261208-25` 保持 human/blocked。
- 口径：离线收口不构成运行级通过；出口判定不变（仍「未达」）。

### 2b.11 HDL 仿真域 use_imu=false 固化同步（T-20261211-01）

- 提交：施工见本次提交（T-20261211-01，launch 默认 true→false、note/04 登记）；证据
  `evidence_hdl_use_imu_false/`。
- 代际：build_key `01c4bf83…`、identity `dd1b3317…`；安装 launch 与源逐字节一致（`02b626b9…`）；
  实载 `/hdl_localization_nodelet/use_imu=false`（三跑 rosparam 实读）。
- 三跑：无指数发散（20 s 探针中位 2.70/2.70/3.58 m，对照基线 6.7→568 m）；`/hdl_odom` 存活
  9.39–10.02 Hz；readiness PASS ×3；三工况不因定位前置 ABORT（行为可 FAIL：nav FAIL ×3、
  obstacle FAIL/PASS/FAIL、cancel PASS/INVALID（行为前置）/PASS）。
- place 7.36–19.23 m 全 >0.15 ⇒ **仿真地图/评测口径问题，已另案**；不宣称 HDL 全修好。
- 口径：IMU 发散已消除；地图/评测口径与 `hdl_gate`/locloss 缺口仍限制 P4 HDL；**出口仍「未达」**。

### 2b.12 安装态 hdl_gate 与 locloss 链补齐同步（T-20261210-16）

- 提交：施工见本次提交（T-20261210-16）；证据 `evidence_hdl_gate_locloss/`。
- 接线：attach 口径 `/hdl_odom → /hdl_odom_gated`（节点 `hdl_gate`，nav_platform 组件）；正式注入面 =
  服务 `/hdl_gate/set_enabled`；`rosnode kill /hdl_gate` 仅旧记录/反控（反控实测 9.993 Hz → 0 帧 →
  10.000 Hz 恢复）。
- locloss（原判据）：服务注入 `stop_delay 0.710 s`、`coast 0.109 m`、`after_v 0`；恢复后 pose 复流且
  零复动；**新任务未解锁**（BT rejected；local `E_LOCAL_POSE_STALE`）⇒ 机器判定 **FAIL**——
  **不再是「缺 gate 的 INVALID」**。
- 口径：判据/阈值/HDL 估计器未改；地图/评测口径另案不动；**R5-01 出口仍未达**。

### 2b.13 HDL place 地图/评测口径诊断同步（T-20261211-03）

- 只诊断：place 7.36–7.39 m **非单一原因**——配对口径（先验差 5.75 m；lite3+5.2/2.45 稳定跑
  0.22 m）、NDT 弱配准滑动（同一配对 0.22↔7.37；Arm C 4.13/终值 4.71/max 9.81）、地图选择
  （lite3 4728 NDT 点 vs sim_venue 40132；两图弱刚性对齐）。裁定表见矩阵 §35；建议 L2
  「判据/工具默认映射」先、L2「仿真地图/评测口径」次、估计器滑动另线。
- 判据/阈值/launch 默认/估计器/gate/rearm 未改；**出口仍「未达」**。

## 附：独立 L1 复核记录（qoder-L1 独立子会话）

- 被审卡/提交：`T-20261210-06` / `0e041142043fec9a6fd5386d9b5602c5cfd077bb`（12 位 `0e041142043f`）。
- 复核日期：2026-12-10；方式：只读 + 抽核源值；未跑仿真；未 push。

| 项 | 结果 | 依据/读数 |
| --- | --- | --- |
| 1 改动面 | PASS | `git show --stat 0e041142`：1 file changed，+69/−1；`git diff 0e041142^ 0e041142` 仅 2 个 hunk：头部新增 1 行指针（L5）与文末追加 §2b；§1/§2/§4 逐字未动；唯一 −1 为 §5 末行（原文件无行尾换行，重加同文并补换行）。 |
| 2 数字可追溯 | PASS | 抽核 10 处，见下，全部与源值一致。 |
| 3 提交与代际 | PASS | 10 个 SHA 均 `git log --oneline -1` 命中（25ea2fdb、8092ad4e、9d592c57、41605602、47c9bb31、00052334、e3fbe2a6、55cffc40、0da0bacb、89ae2637）；identity 实读一致：`workspaces/navigation/x86_sim/x86_64/05314210…/identity.json` sha256=`f6c4941c…`、`…/8139fc47…/identity.json` sha256=`39cb9f21…`；`.ai/state.json`：T-20261210-06 status=in_progress、owner=qoder、session=qoder@t5801-20261210-exitsync、generation=1。 |
| 4 判定口径 | PASS | 全文「已解决/已达标」仅 §2b.8 否定句一处；头部 L5、§2b 抬头与 §2b.8 明写「未达」；SCAN 障碍 cloud=0 待裁表述与 `run9_clean/READING.md` §2（cloud 逐字要求未过、计入与否主理人裁定）一致；HDL「阻塞未变」与 `rerun2_2026-12-10/READING.md` L39 一致；LIO 行按卡面「退出条件如实更新」判定为成立，经核 A④（飞点）0.01%×3<1% 且 `lio_gt_delta`≤0.116 m 可重复（`summary.json` structural_gates.all_pass=true），有据。 |
| 5 卫生 | PASS | `git status` 仅既有未跟踪项 `evidence_p4_install/rerun_2026-12-10/L1_独立复核报告.md`（会话开始即存在）；`git rev-list --count origin/main..main`=88（未 push）；`python3 scripts/dev/dev.py docs --check` 仅既有「04 段数 548≠537」；`lint` rc=5 为既有面（断链 40/孤儿 468/戳失真 24/同名 10 组），本文件不在其列。 |

- 抽核源值（10 处，均与原文一致）：
  1. `evidence_offline_bag/README.md` L45/L129：外参敏感度零外参 1.265° vs 工厂 2.451°（原文 1.26/2.45）。
  2. `evidence_baseline_clean/summary.json`：6 跑 under 1.493–2.424°、极差 0.931°；`lio_gt_delta` 0.049–0.120 m；fly 0.0001×6、too_few/no_eff 全 0。
  3. `evidence_under_locked/summary.json`：under_locked 1.610749–2.434317°、range 0.823568°；复算 Δlio 极差 0.740°、Δgt 极差 0.128°（与矩阵 §26 同值）。
  4. `evidence_final_baseline_guard/summary.json`：`lio_gt_delta` 0.116/0.045/0.097 m、effect_mean 417.8333、res_mean 0.019733、RTF 0.433–0.449、structural_gates 全 true。
  5. `evidence_scan_obs/run9_clean/p4.json`：`occ_pts_near=134`、`raw_pts_near=50`、`cloud_pts_near=0`；READING 判据行 avoid@0.40=0.76、breach@0.10=0.00、到达 0.129≤0.35、restored=True；`pcd_before/after.sha` 同 `047c7257…`。
  6. `evidence_p4_install/rerun2_2026-12-10/{nav,cancel,obstacle}.stdout`：est_gt_offset 32.404/9.999/9.999 m（限 0.15）；render ok:true×3。
  7. `R5-01_RESULT_MATRIX.md` §26/§27 与 §2b.2/§2b.4 逐项一致（含预锁定门 FAIL、对照 420.1/0.0178 无显著退化）。
  8. `note/04` 第十例外登记与 §2b.3 的 T=3/R=9/有限值/`allow_fallback_extrinsic` 默认 false/YAML 同校验一致。
  9. `evidence_extrinsic_guard/README.md`：正反控 pos/neg_string/neg_len/neg_nan/fallback 5/5 PASS。
  10. `evidence_extrinsic_fix/L1_独立复核报告.md`：L1 PASS（无 blocking）。

- 发现 N：
  - N1（成立，非阻断·笔误）：头部 L5 指针写「见 §2b/§4b」，全文无 §4b（本提交只新增 §2b 及 2b.1–2b.8；全目录该串仅此一处）。建议后续批量修正，不回改历史。
  - N2（部分成立，非阻断·跨件口径）：§2b.6「退出条件仍为…跑四工况」忠实于本文 §2 原文，但 `rerun2_2026-12-10/READING.md` L39–40 与首跑 READING 均写「退出条件不变：HDL 稳定且 gate 可注入后跑三工况」；四/三字面差异在 rerun2 自述侧，不影响「阻塞未变」结论，建议后续另卡统一。
  - N3（观察，非阻断）：§2b.6「混入 `ws/.profiles` 旧视图」省略 rerun2 READING 同句的 `ws/devel`，不改变归因结论。

- 结论：`L1 PASS`（无 blocking；N1–N3 非阻断，N1 建议下一批顺手修）。
- 边界：除本节外未改任何文件；本节落盘后按坑17补本文件 ACL（`u:ros1-slam:rwx`）。

> 2026-12-10 补注（T-20261210-07）：本附录第 4 项「SCAN 障碍 cloud=0 待裁表述」是当日复核时的状态记录；
> 其裁定已由 §2b.5 与矩阵 §28 落地（按原判据 PASS、cloud=0 作诊断限定）。历史复核记录原文不改。

## 附：独立 L1 复核记录（T-20261210-07，qoder-L1 独立子会话）

- 被审卡/提交：`T-20261210-07` / `9de2ddbb2a3c84bad4d67eea56ae5eb172c6ad6f`（12 位 `9de2ddbb2a3c`）
- 复核日期：2026-12-10；方式：只读 + 抽核源值；未跑仿真；未 push。
- 身份抽核：`.ai/state.json` 该卡 `status=in_progress`、`owner=qoder`、`session=qoder@t5801-20261210-cloudruling`、`generation=1`、`needs_l1=true`，`scope` 仅矩阵与本文件两件，与实际改动面一致。

| 项 | 结果 | 依据/读数 |
| --- | --- | --- |
| 1 裁定文本与证据一致 | PASS | `evidence_scan_obs/run9_clean/p4.json`（sha256 `67885376…`）机读 `inject.raw_pts_near=50`、`inject.occ_pts_near=134`、`inject.cloud_pts_near=0`（`cloud_frame=camera_init`、`cloud_stamp=15.459`）；判据行 `avoid@0.40=0.76／breach@0.10=0.00／到达偏差 0.129m≤0.35m／还原=restored(True)`，`grade=PASS`、`pass=true`、`fail=false`、`invalid=false`。矩阵 §28 L459–460 与本文件 §2b.5 L115–116 逐项同值；§2b.7 L137 写 `raw=50、occ=134、避让/breach/到达/还原均满足`，与上两处无冲突。`world_before/after.sha` 同 `6da40073…`、`pcd_before/after.sha` 同 `047c7257…`（起停一致）。 |
| 2 cloud 限定口径成立 | PASS | `navigation/algorithms/planning/local/spatial/scan/verify/p4_replan.py`：L48 `SEE_RADIUS = 0.55`、L445 `# 分层诊断（不改判定）：map 看不见时…`、L452–457 cloud 层 `dist <= SEE_RADIUS` 且 `z∈[-0.05,0.95]`、L458 `cloud_frame` 取消息 `header.frame_id`、L284 订阅 `/cloud_registered`。「降采样云」不只 READING §2 有据：`vendored/10_slam/faster_lio/src/laser_mapping.cc` L1050–1072 `PublishFrameWorld()` 在 `dense_pub_en_` 为假时发 `scan_down_world_`、`header.frame_id="camera_init"`；本跑 `mapping.log` L1702 `/publish/dense_publish_en: False`、L1706 `/publish/scan_publish_en: True`（`filter_size_surf=0.3`）。两份文档均明写「不得把 cloud=0 洗成 >0」。 |
| 3 待裁字样清除 | PASS | `grep -c "待主理人裁定"`：本文件父提交 `9de2ddbb^`=1 → 现 0；矩阵父/现均 0。结果面三处均已写裁定：矩阵 §28 L462 整句、§2b.5 L119 整句、§2b.7 L137 简写。残留「待裁」只在本项之外（本文件 L36／矩阵 L138 的 FAR/Safety/OPN-03、矩阵 L152 的 T-27 A/B）；本文件 L156「附录第 4 项」为裁定前的复核记录，L179–180 补注在位并指回 §2b.5 与矩阵 §28。 |
| 4 历史未改 | PASS | `git diff -U0 9de2ddbb^ 9de2ddbb`：矩阵仅 `@@ -451,0 +452,14 @@`（纯增 §28）；本文件 4 个 hunk＝`@@ -113 +113 @@`（§2b.5 标题）、`@@ -115,6 +115,6 @@`（§2b.5 正文）、`@@ -137 +137 @@`（§2b.7 SCAN 障碍行）、`@@ -177,0 +178,3 @@`（附录补注）。前缀哈希：矩阵 L1–449 父/现同为 `3418833d…`；本文件 L1–109 父/现同为 `e9d1d86d…` ⇒ §1/§2（含 L34 SCAN 障碍原行）/§4/§5 与矩阵 §4（L102–111）、§7（L156「T-07 P4」）逐字未动。`git diff --stat … -- evidence_scan_obs/` 为空 ⇒ run3–run8 原件未触碰。 |
| 5 边界 | PASS | `git show --stat` 仅 2 个 md（+25/−8），无新证据/日志提交；`p4_replan.py` 末次改动 `946b7e7a`（2026-12-08 05:26，早于 run9 的 12-10 02:21）、`v_scan_p4.sh` 末次 `5c4261f4`（12-08 03:45），两者工作树干净（blob `11fe35f4…`/`b503072e…`）⇒ 未改判据/阈值；证据绑定 `evidence_scan_obs/run9_clean/`，§28 引的 `32c3b764` 实为只补 READING +4 行的口径注记；`git status --porcelain` 空；`git rev-list --count origin/main..main`=1（仅被审提交未 push）。 |
| 6 反证 | PASS | 全文 cloud 句（矩阵 L461–462、§2b.5 L117–119、§2b.7 L137）一律写「分层诊断读数／不是第三层硬门／不得洗成 >0」，无一处写 cloud「满足」或 `>0`；PASS 只落在 SCAN 障碍行，§2b.6 HDL 三工况仍 INVALID（L125–128）、locloss 未混算（L127–128）、出口判定仍「未达」（L5/L6/L81/L142）；§28 边界行如实保留红线见证 INVALID（12≠6），未被洗成 PASS。准读关系见 N1/N2。 |

- 抽核命令（可复算）：
  `git show --stat 9de2ddbb`；`git diff -U0 9de2ddbb^ 9de2ddbb -- <两文件>`；
  `git show 9de2ddbb^:<md> | head -N | sha256sum` 对照现件同段；
  `python3 -c` 读 `p4.json` 的 `inject.*`/`verdict`/`grade`；`grep -n 'SEE_RADIUS\|分层诊断\|cloud_registered' …/p4_replan.py`；
  `grep -a -n 'dense_publish_en\|scan_publish_en' …/run9_clean/mapping.log`；`grep -c '待主理人裁定' <两文件>`；
  `git status --porcelain`；`git rev-list --count origin/main..main`。

- 发现 N：
  - N1（成立，非阻断·指针错位）：矩阵 §28 L455 写「§4「SCAN 障碍」行…原文不改，以本节为准读」，但实查标名「SCAN 障碍」的历史行在 **§6 出口判定与阻塞**（L137），§4（L102–111）只有「障碍 **NOT_RUN**（未证注入进入栅格）」工况句；§7「T-07 P4」行（L156）指对。同文件 §27 L450 已写「§6 出口表中…；§6 原文不改」，可见 §28 的「§4」是笔误而非另有所指。
  - N2（成立，非阻断·准读覆盖缺口）：带「退出：B0/输入修复后同点 raw>0→cloud>0→occ≥20 再判行为」的正是 §6 L137 行，而 §28 的准读指针只点名 §4/§7、未点名 §6；裁定实质上把该退出条件里的 cloud 段降为诊断层，建议下一批把指针订正为 §6（或 §4/§6/§7）并明示该段按裁定读作诊断层。本文件侧 §2b.7 已正确映射 §2 行（L34→L137），故结论不受影响。
  - N3（部分成立，非阻断·措辞简写）：§2b.7 L137 写「**口径已裁定**（2026-12-10）」而非整句；整句「口径已裁定：按原判据 PASS，cloud=0 作诊断限定」在 §2b.5 L119 与矩阵 §28 L462。三分量（原判据 PASS／cloud=0 作诊断限定／已裁定）齐全，无实质缺口。
  - N4（成立·既有，非阻断）：判据行到达偏差 0.129 与机读 `arrive.dist_end=0.133` 为同一循环两次现取，已由 READING 口径注记（`32c3b764`，L1 N1）记录，两值均 ≤0.35；本次未改、非本提交引入。
  - N5（观察，非阻断）：裁定的可溯源载体目前只有任务卡目标段（`.ai/tasks/T-20261210-07.md`／`state.json.goal`）与提交说明，`note/` 未另立裁定记录；本次按卡面执行，结果面即落点。

- 结论：`L1 PASS`（无 blocking；N1/N2 建议下一批顺手订正 §28 准读指针，N3–N5 非阻断）。
- 边界：除本节外未改任何文件；本节落盘后按坑17补本文件 ACL（`u:ros1-slam:rwx`）。

## 附：独立 L1 复核记录（T-20261210-09，qoder-L1 独立子会话）

- 被审卡/提交：`T-20261210-09` / `27ac4275f60f6a9bf86c3d06d28c69add3effda1`（12 位 `27ac4275f60f`）
- 复核日期：2026-12-10；方式：只读 + 抽核源值；未跑仿真；未 push。
- 身份抽核：`.ai/state.json` 该卡 `status=in_progress`、`owner=qoder`、`session=qoder@t5801-20261210-scansync`、
  `generation=1`、`needs_l1=true`、`baseline=c8ae7a62`；`scope` 恰为被改三份 md，与实际改动面一致。

| 项 | 结果 | 依据 / 命令 / 读数 |
| --- | --- | --- |
| 1 四条验收逐条 | PASS | 验收1：矩阵 §29（L471–484）照 §28 写法新增，绑定代际 `8139fc47…`／identity `39cb9f21…`／提交 `c52b5ca0`，记 `verdict=PASS`、`outcome=reached`、`path_points=120`、`ready_s=0.16`、`reached_s=31.29`、`dist_end_m=0.072`、`arrived=true`（七项齐）。验收2：矩阵 §4 L112–115 与 SCAN_INSTALL §2 L35–37 各加「以 §29／§5 为准读」指针；旧 FAIL 四读数（`10644a56…`／`3872.659`／`arrived=false`／`reached_s=176.4`）在 §29「与旧 FAIL 差别」行与 SCAN_INSTALL §5 逐项在册，且均写「差别来自外参修复后的最终代际」。验收3：本文件 §2b.7 L135 同步为最终代际 PASS＋旧 FAIL 历史限定，并明写「单项 PASS 不构成整体出口」。验收4：见第 5 项（**lint 面有新增红 1 条**，见 N1）。 |
| 2 读数与证据一致 | PASS | 抽核源值 9 处全部一致：①`normal_clean_2026-12-10/probe.json`＝`verdict=PASS`/`reason=outcome=reached`/`goal=[-0.474,3.598]`/`path_points=120`/`ready_s=0.16`/`reached_s=31.29`/`dist_end_m=0.072`/`arrived=true`/`outcome=reached`/`outcome_seq=1`/`planner_mode=signal`/events 末项 `["dwell","reached",120]`；②`harness.log`/`stdout.log` 内嵌同一 JSON 逐字一致，尾行 `节点: 7/7`、`SCAN-BT 结论 = PASS`、`残留进程: (空=净)`、`11313 监听: 0`、`harness_rc=0`；③`scan.log:115` `arrived: dist=0.089m held <= 0.20m for 1.12sec`（§29/§5 写 `dist=0.089 m held ≤0.20 m/1.12 s`）；④`scan.log` replan 规划块 5 段（index 0–4），`final_plan_success=1` 5/5，起点 `-0.00108,0.000371,-0.00208` → `-0.0864,0.683,-0.00347` → `-0.277,1.37,-0.0711` → `-0.465,2.01,-0.117` → `-0.505,2.66,-0.129`（§29 写 z 下行至 -0.129 m）；⑤`fsm_transitions.log` 32 行、`to REPLAN_TRAJ` 4 次（§29「5 段／FSM 实际重规划 4 次」成立）；⑥`gazebo.log:6` livox csv 来自 `…/8139fc4786570d10…/install/share/…`，`grep -c c2e0fac6` 四日志均 0；⑦`mapping.log:1` `[extrinsic] T(3)=[0, 0, 0] R(9)=[1, 0, 0, 0, 1, 0, 0, 0, 1]`；⑧`git log --oneline -1 c52b5ca0`＝`c52b5ca0cb6d…`（`Thu Dec 10 15:14:46 2026`）、`c8ae7a62`＝`c8ae7a62767a…` 均命中；⑨identity 实读：容器 `sha256sum …/8139fc47…/identity.json`＝`39cb9f2149badacf815586a37bfc0c589e858fd91d3579e124a58bc02413a64b`，与归档 `identity.sha256` 逐字一致（`ros1-slam-sim`／`ros1-slam-dev` 两容器同值；宿主 `/opt/ros1-slam` 不存在，该路径仅容器内可达）。 |
| 3 历史保留 | PASS | `git show 27ac4275` 逐 hunk：矩阵 0 删除行（纯增 19 行＝§4 指针 4＋§29 15）；SCAN_INSTALL 仅 1 删除行且为末行重加（原文 `- 仿真结果不构成真机许可。` 无行尾换行，本次同文补换行，`git show 27ac4275^:…｜tail -1` 与现 L54 逐字相同）；本文件仅 1 行替换（§2b.7 SCAN 正常行）。前缀/后缀哈希：矩阵父 L1–111＝现 L1–111（`ead8a867…`）、父 L112–465＝现 L116–469（`253f43f0…`）；SCAN_INSTALL 父 L1–34＝现 L1–34（`159802ed…`）、父 L35–50＝现 L38–53（`86669386…`）⇒ §4「工况：正常 **FAIL**（重规划段持续漂移、dist_end 3872.659）」L107 与 §2「`probe.json` **FAIL**…`dist_end_m=3872.659`」L28–31 逐字未动。`git show --stat 27ac4275` 不含 `evidence_scan/`；`git log -1 -- …/evidence_scan/normal/` 仍为 `b638d61a`（2026-12-08 00:47），旧 FAIL 原件 12 件未触碰。 |
| 4 口径 | PASS | 三处准读齐：矩阵 §4 L112「**2026-12-10 复跑以 §29 为准读**…原文保留不改」、SCAN_INSTALL §2 L35「**2026-12-10 复跑以 §5 为准读**…原文保留不改」、§29 引言与 §5 标题「以本节为准读」；§2b.7 L135 写「旧 FAIL…作历史限定保留，原件不改；**单项 PASS 不构成整体出口**」。出口口径：抬头 L5「出口判定仍为「未达」」、L6「判定：R5-01 未达正式出口」、§2b.8 L142「出口判定仍「未达正式出口」；本节不将任何阻塞项写成「已解决」」均在。`grep -n "已解决\|已达标\|已闭合\|整体通过"` 三份文档仅命中 §2b.8 否定句与前次 L1 记录引文，无越界表述。 |
| 5 边界与卫生 | **FAIL** | 改动面：`git show --stat 27ac4275` 仅 3 份 md（+41/−2），无代码/判据/阈值/生产/世界件 diff；`v_scan_bt.sh` 与 `bt_scan_probe.py` 末次提交均为 `8e9d92e0`（2026-12-07 18:22，早于 12-10 07:12 跑次）。卫生：复核开始时 `git status --porcelain` 空；`git rev-list --count origin/main..main`＝**5**（未 push）。`dev.py docs --check` 仅既有「04 段数 548 ≠ 期望 537」（rc=9，本提交未触 note/04）。`dev.py lint` rc=5：断链 40（父/现同）、孤儿 471（父/现同）、空件 0、同名 10 组——按 `scripts/ops/lint_notes.py` 同逻辑对父提交与 HEAD 逐件复算，两项均无新增；**戳失真 24（父）→25（现），新增唯一一条＝`SCAN_INSTALL.md 文内 2026-12-08 < 提交 2026-12-10`**，即本提交引入的新增红（详见 N1）。三份文档另按同逻辑复算：本提交新增行中 markdown 链接语法命中 0（无新链接），三件孤儿状态与父提交一致（未被引用，属既有）。 |

- 抽核命令（可复算）：
  `git show --stat 27ac4275`；`git show 27ac4275 | grep "^-[^-]"`（逐文件删除行）；
  `git show 27ac4275^:<md> | sed -n 'a,bp' | sha256sum` 对照现件同段；
  `cat …/normal_clean_2026-12-10/{probe.json,identity.sha256,harness.log,stdout.log,fsm_transitions.log}`；
  `grep -n "^start:\|final_plan_success\|arrived" …/scan.log`；`grep -c "to REPLAN_TRAJ" …/fsm_transitions.log`；
  `grep -n "8139fc47\|c2e0fac6" …/gazebo.log`；`grep -n "extrinsic" …/mapping.log`；
  `docker exec ros1-slam-sim sha256sum …/8139fc47…/identity.json`；
  `git log --oneline -1 c52b5ca0`／`c8ae7a62`；`git log -1 --format=%ad --date=short -- <md>`；
  `python3 scripts/dev/dev.py lint`；`python3 scripts/dev/dev.py docs --check`；
  `git status --porcelain`；`git rev-list --count origin/main..main`。

- 发现 N：
  - **N1（成立，blocking）**：`SCAN_INSTALL.md` 抬头时间戳字段（原文值 `2026-12-08`）未随本次提交同步，而该件末次提交已变为 2026-12-10 ⇒ `dev.py lint` 戳失真由父提交 24 条增至 25 条，新增唯一一条即本件（`scripts/ops/lint_notes.py` L109–118：文内 `最新更新时间` 早于该件最后一次提交即判失真）。卡面验收 4 明写「docs/lint 无新增红」，故判 blocking。修复面＝该文件抬头一行改 `2026-12-10`，不触及任何读数、判定、历史与证据；矩阵抬头「2026-12-09」的戳失真自父提交 `470943f6` 起已存在，不计入本次。
  - N2（成立，非阻断·准读覆盖缺口）：矩阵 §6「出口判定与阻塞」L139 仍有「| SCAN 正常 | FAIL（登记缺口） | 里程计/规划发散；修复属 SCAN 行为决策 |」，本次只给 §4 加了准读指针、未点名 §6；卡面验收 2 只点名 §4，故非阻断。建议下一批照 §27「§6 原文不改，以本节为准读」补指针。
  - N3（成立，非阻断·准读覆盖缺口）：`SCAN_INSTALL.md` §4「诚实边界」L53 仍写「SCAN 正常未达成，不把“链路起来/资源可解析”当工况 PASS。」，与 §5 PASS 并存且无准读指针；该句为旧文不改，但缺指针易被单读。
  - N4（成立，非阻断·日期标签不一致）：同一旧轮在矩阵 §4 指针写「2026-12-08 历史读数」、在 SCAN_INSTALL §2 指针写「2026-12-07 历史读数」；旧证据提交 `b638d61a` 为 2026-12-08 00:47、文件 mtime 12-08 00:35，而 SCAN_INSTALL 抬头与 READING §3 写 12-07。两处指向同一跑次，标签差 1 天。
  - N5（部分成立，非阻断·读数舍入）：§29/§5 的 replan 首段起点写 `(0,0)`，源值 `scan.log:25` 为 `start: -0.00108 0.000371 -0.00208`（READING 写 `(-0.001,0.000)`）；后 4 段与源值逐位一致。1 mm 级舍入，不影响「无旧轮式漂移」结论。
  - N6（观察，非阻断）：identity.json 位于容器内 `/opt/ros1-slam/...`，宿主不可达；本次已在两容器内实读并与归档 `identity.sha256` 逐字一致，未采信前次 L1 转述。

- 结论：`L1 FAIL`（blocking 1 条＝N1；第 1–4 项与验收 1–3 全部 PASS，第 5 项因 lint 戳失真 24→25 判 FAIL）。
  N1 修复面仅 `SCAN_INSTALL.md` 抬头一行，修毕重跑 `python3 scripts/dev/dev.py lint` 确认戳失真回到 24 即可转 PASS。
  若主理人裁定「戳失真」不计入卡面「红」口径（`lint` 退出码 5 仅由断链/空件触发），则 N1 降为非阻断、本件可改判 PASS——该口径属裁定面，本复核不代裁。
- 边界：除本节外未改任何文件；未跑仿真、未 push、未 commit；本节落盘后按坑17补本文件 ACL（`u:ros1-slam:rwx`）。

## 附：独立 L1 复核记录（T-20261210-09，qoder-L1 独立子会话）

- 被审卡/提交：`T-20261210-09` / `27ac4275f60f6a9bf86c3d06d28c69add3effda1`（12 位 `27ac4275f60f`）
- 复核日期：2026-12-10；方式：只读 + 抽核源值；未跑仿真；未 push。
- 题注：本文件其上已存在一份未提交的同卡复核草稿（先于本会话存在，非本会话产出）；本记录为本次独立复核落盘，读数以本记录为准，并订正草稿三处小误：①旧 `evidence_scan/normal/` 原件 **11 件**（非 12 件）；②宿主 `/opt/ros1-slam` 目录实际存在（仅空 `workspaces/`），不可达的是容器内 identity 本体；③矩阵抬头 2026-12-09 的戳失真早于 `470943f6`、自 `9de2ddbb`（2026-12-10 首个触矩阵提交）起已存在（均为父提交前既有，不计本次）。

| 项 | 结果 | 依据 / 命令 / 读数 |
| --- | --- | --- |
| 1 四条验收逐条 | **FAIL**（1–3 过；4 未过） | 验收1 PASS：矩阵 §29（L471–484）绑定代际 `8139fc47…`/identity `39cb9f21…`/提交 `c52b5ca0`，六项读数齐（`verdict=PASS`、`outcome=reached`、`path_points=120`、`reached_s=31.29`、`dist_end_m=0.072`、`arrived=true`，另 `ready_s=0.16`、`planner_mode=signal`）。验收2 PASS：矩阵 §4 L112–115 与 SCAN_INSTALL §2 L35–37 均加「以 §29/§5 为准读」，旧 FAIL 四读数（`10644a56…`/`3872.659`/`arrived=false`/`reached_s=176.4`）在 §29/§5 在册并写明「差别来自外参修复后的最终代际」，旧证据未动。验收3 PASS：本文件 §2b.7 L135 已同步并明写「单项 PASS 不构成整体出口」；L5/L6 与 §2b.8 仍「未达」。验收4 **未过**：改动面/证据保留/未 push 合规，但 lint 戳失真 24→25，唯一新增项即 `SCAN_INSTALL.md`（见 N1）。 |
| 2 读数与证据一致 | **PASS**（9 处抽核） | ①`evidence_scan/normal_clean_2026-12-10/probe.json`：`verdict=PASS`、`outcome=reached`、`path_points=120`、`ready_s=0.16`、`reached_s=31.29`、`dist_end_m=0.072`、`arrived=true`、`planner_mode=signal`、events 末项 `["dwell","reached",120]`；`harness.log`/`stdout.log` 内嵌 JSON 与 probe.json 解析后全等。②`scan.log:115` `arrived: dist=0.089m held <= 0.20m for 1.12s`（三处文档写 `dist=0.089 m held ≤0.20 m/1.12 s`）。③`scan.log` L25/40/53/67/80 五个 `start:`，`final_plan_success=1` 5/5；起点 `-0.00108/0.000371/-0.00208` → `-0.0864/0.683/-0.00347` → `-0.277/1.37/-0.0711` → `-0.465/2.01/-0.117` → `-0.505/2.66/-0.129`（z 至 −0.129 ✓；首段文档简写 `(0,0)`，见 N5）。④`fsm_transitions.log` 32 行、`to REPLAN_TRAJ` 4 次。⑤`gazebo.log:6` livox csv 来自 `…/8139fc47…/install/share/…`；运行日志 `grep -c c2e0fac6` 全 0。⑥`mapping.log:1` `[extrinsic] T(3)=[0, 0, 0] R(9)=[1, 0, 0, 0, 1, 0, 0, 0, 1]`。⑦`harness.log:9`/`stdout.log:10` 节点 7/7，尾行 `残留进程: (空=净)`、`11313 监听: 0`。⑧`git log --oneline -1 c52b5ca0`＝`c52b5ca0cb6d…`（2026-12-10 15:14:46）、`c8ae7a62`＝`c8ae7a62767a…` 均命中。⑨identity 实读：`ros1-slam-sim`、`ros1-slam-dev` 两容器内 `sha256sum …/8139fc47…/identity.json` 均为 `39cb9f2149badacf815586a37bfc0c589e858fd91d3579e124a58bc02413a64b`，与归档 `identity.sha256` 逐字一致。 |
| 3 历史保留 | **PASS** | `git show --stat 27ac4275` 仅 3 份 md（+41/−2），无 `evidence_scan/` 路径。逐 hunk：矩阵 0 删除行（纯增 19＝§4 指针 4＋§29 15）；SCAN_INSTALL 唯一删除行为末行同文重加（父件该行无行尾换行，本次仅补换行，文本逐字不变）；本文件仅 §2b.7 一行替换。段哈希：矩阵父/现 L107–109 同 `bb2d0ded…`、SCAN_INSTALL 父/现 L28–31 同 `529decfc…` ⇒「正常 **FAIL**…dist_end 3872.659」与 §2 FAIL 四读数逐字未改。旧 `evidence_scan/normal/`（11 件）自 `b638d61a`（2026-12-08 00:47）后无提交触碰，mtime 2026-12-08 00:31–00:35。 |
| 4 口径 | **PASS** | 三处准读齐：矩阵 §4 L112「**2026-12-10 复跑以 §29 为准读**…原文保留不改」、SCAN_INSTALL §2 L35「**2026-12-10 复跑以 §5 为准读**…原文保留不改」、§29 引言/§5 标题「以本节为准读」；§2b.7 L135 写「旧 FAIL…作历史限定保留，原件不改；**单项 PASS 不构成整体出口**」。出口口径：L5「出口判定仍为「未达」」、L6「R5-01 未达正式出口」、§2b.8 L142 未达句均在。`grep 已解决/已达标/已闭合/整体通过` 仅命中 §2b.8 否定句与既往 L1 记录引文，无越界表述。 |
| 5 边界与卫生 | **FAIL**（N1 所致；其余干净） | 边界：`git show --stat 27ac4275` 仅三份 md，无代码/判据/阈值/生产/世界件；`v_scan_bt.sh` 与 `bt_scan_probe.py` 末次提交均 `8e9d92e0`（2026-12-07 18:22，早于跑次）。卫生：`docs --check` 仅既有「04 段数 548≠537」（rc=9）；`lint` rc=5：断链 40（父/现同，0 新增）、孤儿 471（同）、空件 0、同名 10 组（同）、**戳失真 24→25，唯一新增＝`SCAN_INSTALL.md` 文内 2026-12-08 < 提交 2026-12-10**（按 `scripts/ops/lint_notes.py` 同逻辑对父/现全量复算；打印面 8 条抽样未列本件，全量集在册）；三份文档断链 0、新增行 0 条链接语法、孤儿态父/现一致。`git rev-list --count origin/main..main`＝5（未 push）。`git status`：仅本文件（本复核记录自身），无其它脏件/未跟踪件。 |

- 发现 N：
  - **N1（成立，blocking）**：`SCAN_INSTALL.md` 抬头 `最新更新时间：2026-12-08` 未随本次提交更新（该件末次提交已变为 2026-12-10）⇒ lint 戳失真 24→25，唯一新增项即本件；卡面验收 4 明写「docs/lint 无新增红」，判 blocking。修复面＝该抬头一行改 `2026-12-10`，不触任何读数/判定/历史/证据。
  - N2（成立，非阻断）：矩阵 §6 L139「SCAN 正常 | FAIL（登记缺口）」仍在、无准读指针；卡面验收 2 只点名 §4，故非阻断；建议下批照 §27 补指针。
  - N3（成立，非阻断）：SCAN_INSTALL §4 L53「SCAN 正常未达成…」与 §5 PASS 并存且无指针；建议下批在同句补「以 §5 为准读」。
  - N4（成立，非阻断）：同一旧轮日期标签不一致——矩阵 §4 指针写「2026-12-08 历史读数」、SCAN_INSTALL §2 指针写「2026-12-07 历史读数」；旧证据归档于 2026-12-08 00:35–00:47（跑次为 12-07 晚），两标签指同一跑次，差 1 天。
  - N5（部分成立，非阻断）：§29/§5 首段 replan 起点写 `(0,0)`，源值 `scan.log:25` 为 `-0.00108 0.000371 -0.00208`（READING 写 `(-0.001,0.000)`）；毫米级舍入，后 4 段与 z 值逐位一致，不影响「无旧轮式漂移」。
  - N6（观察，非阻断）：身份以容器实读为准（两容器同值）；宿主 `/opt/ros1-slam` 目录存在但仅空 `workspaces/`，identity 本体仅容器内可达——复算时勿以宿主路径作缺失证据。
  - N7（观察，非阻断·措辞风险）：矩阵 §4 新句「取消/定位失效/障碍各行读数未变」中「障碍」已由 §28（原判据 PASS）覆盖 §6/§7，但 §28 指针未点名 §4；建议下批在句末补「障碍以 §28 为准读」，以免单读成 NOT_RUN 仍现行。

- 结论：`L1 FAIL`（blocking＝N1；第 1–4 项与验收 1–3 全 PASS；第 5 项与验收 4 因 lint 戳失真新增 24→25 判 FAIL）。
  N1 修复仅一行抬头，修毕重跑 `python3 scripts/dev/dev.py lint` 确认戳失真回 24 即可转 PASS。若主理人裁定「戳失真」不计入卡面「红」口径（lint rc=5 仅由断链/空件驱动，本提交 rc 前后同为 5），则 N1 降为非阻断、可改判 PASS——该口径属裁定面，本复核不代裁。
- 边界：除本节外未改任何文件；未跑仿真、未 push、未 commit；本节落盘后按坑17补本文件 ACL（`u:ros1-slam:rwx`）。

## 附：独立 L1 复核记录（T-20261210-09 第二轮，qoder-L1 独立子会话）

- 被审卡/提交：`T-20261210-09` / `21612260786a2e0879b4d1ec589c306010e7ccf1`（12 位 `21612260786a`）
- 复核日期：2026-12-10；方式：只读 + 抽核 + lint 全量复算；未跑仿真；未 commit、未 push。
- 背景：第一轮审 `27ac4275f60f…` FAIL（唯一 blocking=N1）；本提交为 N1 修复+记录归档。

| 项 | 结果 | 依据 / 命令 / 读数 |
| --- | --- | --- |
| 1 N1 闭环 | PASS | `python3 scripts/dev/dev.py lint` 实跑：戳失真 **24**（父 `27ac4275`＝25、基线 `c8ae7a62`＝24）。按 `scripts/ops/lint_notes.py` L109–118 同逻辑对三个提交逐件复算**全量集**（非只信打印前 8 条）：HEAD 集与 `c8ae7a62` 集逐条相同（`diff` 空），父→HEAD 差集唯一＝`SCAN_INSTALL.md 文内 2026-12-08 < 提交 2026-12-10`。两件均不在断链/戳失真/空件红榜（全量枚举核过）；孤儿盘点为存量在册（见 N1）。`SCAN_INSTALL.md` 现抬头 `2026-12-10`＝该件末次提交日（2026-12-10）。 |
| 2 修复提交改动面 | PASS | `git show --stat 21612260786a`：仅 2 份 md（`R5-01_EXIT_ASSESSMENT.md` +68/−0、`SCAN_INSTALL.md` +1/−1）；`git show … \| grep '^-[^-]'` 唯一删除行＝SCAN_INSTALL 抬头 `> 最新更新时间：2026-12-08`。逐 hunk：SCAN_INSTALL 恰好一行替换（2026-12-08→2026-12-10）；出口评估纯增 68 行＝顶部 2 行（新戳＋空行）＋尾部 66 行（两轮既有记录归档），全部为 `+` 行、上下文原样，无任何读数/判定/历史行删改；`git diff 27ac4275 HEAD --name-only` 仅此两件；新增行 markdown 链接语法命中 0；无代码/判据/阈值/生产/世界件。 |
| 3 验收 1–3 状态 | PASS | ①矩阵 §29（L471–484）读数与 `evidence_scan/normal_clean_2026-12-10/probe.json` 抽核一致：`dist_end_m=0.072`、`arrived=true`、`reached_s=31.29`（另核 `verdict=PASS`/`outcome=reached`/`path_points=120` 亦同，events 末项 `["dwell","reached",120]`）。②准读指针在：矩阵 §4 L112「2026-12-10 复跑以 §29 为准读…原文保留不改」、SCAN_INSTALL §2 L35「…以 §5 为准读…原文保留不改」。③§2b.7 L135 SCAN 正常＝最终干净代际 PASS（`8139fc47…`/`39cb9f21…`/`c52b5ca0`）＋旧 FAIL 历史限定「原件不改；**单项 PASS 不构成整体出口**」。④旧 FAIL 历史读数逐字未改：矩阵 L107 与 SCAN_INSTALL L26–31 对 `git show c8ae7a62:<md>` 同段 sha256 相同（`86a6e18f…`／`1de35331…`）。⑤L5/L6、§2b.8 L144 仍「未达」；`grep 已解决｜已达标｜已闭合｜整体通过` 三件仅命中 §2b.8 否定句与既往 L1 记录引文，无越界表述。 |
| 4 顶部时间戳与失真机制 | PASS | 本件末次提交即本提交（2026-12-10），`> 最新更新时间：2026-12-10` 属实。`STAMP_RE.search` 全文匹配仅 2 处：L3＝2026-12-10（**首匹配**＝末提交日，不判失真）、L270＝记录正文引用的旧抬头字面串 `最新更新时间：2026-12-08`；做「去掉顶部戳块」模拟后首匹配退为 L270 的 2026-12-08 ⇒ 会判失真（12-08 < 12-10）。即 24 回落的机制成立且该行必要。 |
| 5 归档记录本身 | PASS | 本提交对本件 +68/−0，两轮记录均为尾部追加、未删改原文（全提交唯一删除行为 SCAN_INSTALL 戳行）。第二轮题注三处订正实查为真：①旧 `evidence_scan/normal/` 原件 **11 件**（`git ls-tree -r b638d61a`／HEAD 均 11，盘上亦 11）；②宿主 `/opt/ros1-slam` 目录存在、仅空 `workspaces/`（identity 本体容器内可达，宿主不可达）；③矩阵抬头 2026-12-09 的戳失真自 `9de2ddbb` 起（2026-12-10 首个触矩阵提交，早于 `470943f6`；三提交 9de2ddbb/470943f6/HEAD 抬头均 2026-12-09），属父提交前既有。 |
| 6 卫生 | PASS | 复核开始时 `git status --porcelain` 为空；`git rev-list --count origin/main..main`＝**6**（只 commit 不 push）；`dev.py docs --check` rc=9，仅既有「04 段数 548 ≠ 期望 537」，无其它红；`dev.py lint` rc=5：断链 40／孤儿 471／戳失真 24／空件 0／同名 10 组，除戳失真 25→24 外与第一轮父提交读数一致。 |

- 发现 N：
  - **N1（成立，非阻断·存量孤儿）**：两目标件在 lint 孤儿盘点中为存量在册（父 `27ac4275` 与基线 `c8ae7a62` 同为孤儿、全仓 471 条成员逐件一致；矩阵等仅以反引号文本提及、无 md 链接指向）。若按「不得出现在任何红名单（含孤儿）」的逐字口径执行，则孤儿一项为存量既定事实、超出本卡修复面（抬头一行），不属本次新增红，非 blocking；建议后续批次补入口链接。
  - **N2（成立，非阻断·表述细节）**：背景描述「纯增 68 行＝1 行顶部戳＋67 行记录」，实为 2 行（戳＋空行）＋66 行记录；总数 68 与「纯增、无删改」结论不受影响。

- 结论：`L1 PASS`（无 blocking；六项全 PASS，N1/N2 均非阻断）。
- 边界：除本节外未改任何文件；未跑仿真、未 commit、未 push；本节落盘后按坑17执行 `setfacl -m u:ros1-slam:rwx` 于本文件。

## 附：独立 L1 复核记录（T-20261210-11，qoder-L1 独立子会话）

- 被审卡/提交：`T-20261210-11` / `c261a40c1f7333c8831ead44922866dca2c9db8b`（12 位 `c261a40c1f73`）
- 复核日期：2026-12-10；方式：只读 + 抽核源值 + 门禁全量复跑；未跑仿真；未 commit、未 push。
- 被审两份：`R5-01_RESULT_MATRIX.md`（§30 新增、§6 P4 HDL 行短指针、抬头戳 2026-12-09→2026-12-10）；`R5-01_EXIT_ASSESSMENT.md`（§2b.9 新增、§2b.7 P4 HDL 行更新）。
- 上游证据抽核面：`evidence_p4_install/assembly_fix_2026-12-10/`（READING.md、env_pre/post_{install,dev}.txt、rerun3/driver.log、rerun3/{nav,obstacle,cancel}.stdout、rerun3/ev/*_graph/{graph.log,readiness.json,render.json}、rerun3/hdl_odom_liveness.txt、code_ref.txt）。

| 项 | 结果 | 依据 / 命令 / 读数 |
| --- | --- | --- |
| 1 验收 1（矩阵 §30） | PASS | 标题 `grep -F` 逐字命中 1 处「## 30. 2026-12-10 T-20261210-10：P4 HDL 安装态装配旧视图修复结果同步」；六点齐：install-only 不再 source `ws/devel`/不前置 profiles（修复行）、五变量按前缀剔除 `/opt/ros1-slam/ws/` 并补回 install 前缀（修复行）、四 py find_node 全解析（包解析行，节点名与 `env_post_install.txt` L15–18 一致）、三工况 `v8_nodes=9/9`+`cannot launch=0`+`NODE 检查 9× ok`（装配复跑行）、开发态 diff 空（修复行）、HDL 阻塞六项（readiness 唯一红 `/v8/local/pose window=0`、place `31.544/9.999/9.999`、nav INVALID、obstacle FAIL（offline A/A2/B/C/D 5/5 PASS、online 缺）、cancel INVALID、locloss 缺 `hdl_gate` 单列）。判定句「装配旧视图问题已修，HDL 发散仍阻塞，R5-01 出口仍未达。」逐字命中 1 处。 |
| 2 验收 2（§6 指针） | PASS | `git show c261a40c -- …RESULT_MATRIX.md` 逐 hunk：仅抬头戳 1 行替换、§6 P4 HDL 行尾追加、§30 纯增。程序化比对：父行全文（去末分隔符）为现行行前缀（`prefix_eq True`），插入恰为「；2026-12-10 装配旧视图修复结果见 §30；HDL 发散阻塞未解除。」；历史数字串 `NOT_RUN（链通、回归前置未对齐）`、`11.829/31.951`、`t+10/-49`、`t+20/-382` 均在现行行内逐字复现。 |
| 3 验收 3（§2b.9/§2b.7/§2b.6） | PASS | §2b.9 标题 `grep -F` 逐字 1 处；正文绑定 `238afe59`/`6678ecff`/`93a9f30a` 与 `evidence_p4_install/assembly_fix_2026-12-10/`，含同口径判定句。§2b.7 P4 HDL 行新文与卡面一致（两反引号标记差异见 N3）。§2b.6 整节父/现行 sha256 相同（`35051007…3366e`，awk 抽取比对）；rerun2 历史 `est_gt_offset 32.404/9.999/9.999`、「4 节点 cannot launch」仍在册（L127–128）。 |
| 4 验收 4（过程备注/避坑指南） | PASS | §30 过程备注两条与卡面一致：timeout+hz SIGTERM 管道块缓冲假阴性→`rostopic echo -n1`/`stdbuf -oL … hz` 实测约 9.85 Hz（源 `hdl_odom_liveness.txt` L21–22 `average rate: 9.852/9.867`）；交互内联 `pkill -f` 自匹配（实测 143 自杀）→文件脚本规避。`git show --stat c261a40c` 仅两份 md，`note/开发避坑指南/` 零改动。 |
| 5 验收 5（范围/卫生/绑定） | PASS | `git show --numstat c261a40c`：仅 `R5-01_EXIT_ASSESSMENT.md` +17/−1、`R5-01_RESULT_MATRIX.md` +18/−2（合计 +35/−3），无 evidence/工装/判据/阈值/gate。读数字段抽核：`rerun3/{nav,obstacle,cancel}.stdout` place `31.544/9.999/9.999`、`v8_nodes=9`、NODE 9× `ok=True`×3、judge 行 nav INVALID（缺 nav_arrival.json）/obstacle FAIL（A2=PASS A=PASS B=PASS C=PASS D=PASS、在线=缺）/cancel INVALID（缺 cancel.json）；三例 `graph.log` `cannot launch` 计数 0；`readiness.json` `/v8/local/pose` `window=0（需≥5）`；`render.json` 3× `ok:true`（digest `243c640a`）；`env_post_install.txt` 五变量 `/opt/ros1-slam/ws/` 残留 0（pre=6）、四 py find_node→`<gen>/install/lib`、`rospack` 三包→`<gen>/install/share`；`code_ref.txt` 绑定 `238afe59b6fc` 且 `git ls-tree 238afe59` blob `f4e55200…`/`a72072f9…` 与父 `3d708ba2` blob `529ab41a…`/`bc7ae5f2…` 逐字命中；`git log --oneline -1` 238afe59/6678ecff/93a9f30a 三 SHA 命中。复核开始 `git status --porcelain` 空；`git rev-list --count origin/main..main`＝11（只 commit 不 push）；`dev.py docs --check` rc=9 仅既有「04 段数 548 ≠ 期望 537」；`dev.py lint` rc=5：断链 40／孤儿 473／戳失真 23／空件 0，无新增红（戳失真 24→23 由矩阵抬头修正所致，其余与预期基线一致）。 |

- 发现 N：
  - N1（部分成立，非阻断·措辞外推）：矩阵 §30「修复」行与出口 §2b.9 写「开发态新旧脚本对照 diff 为空（逐字节等价）」；上游 READING §3 实证据口径为「变量行 diff 为空（DEV_EQUIV_IDENTICAL）」——`env_pre_dev.txt`/`env_post_dev.txt` 仅标签行与 `env_rc` 行序不同，变量行与 rospack 行逐字节相同；脚本文件本体 diff 快照未随证据落盘。语义与 READING §2「默认开发态行为逐字节不变」一致，措辞属小幅外推，不影响结论。
  - N2（部分成立，非阻断·路径精度）：矩阵 §30 证据行将 `hdl_odom_liveness.txt` 与 `rerun3/` 并列为同级清单项，实际文件在 `rerun3/hdl_odom_liveness.txt`（READING §7 同标注）；经 `rerun3/` 列入仍可定位。
  - N3（成立，非阻断·排版标记）：出口 §2b.7 P4 HDL 行按卡面新文更新时 `hdl_gate` 带行内代码标记，与卡面字面相差两个反引号；正文逐字语义一致，属文档既有标记惯例。

- 结论：`L1 PASS`（blocking＝0；验收 1–5 全 PASS；N1–N3 均非阻断）。
- 边界：除本节外未改任何文件；未跑仿真；未 commit、未 push；本节落盘后按坑17执行 `setfacl -m u:ros1-slam:rwx` 于本文件。

## 附：独立 L1 复核记录（T-20261210-13，qoder-L1 独立子会话）

- 被审卡/提交：`T-20261210-13` / `54b71eed11229ddc56da6afdb134fee44af59fe1`（12 位 `54b71eed1122`；父提交 `2b65f501`＝卡面基线）
- 复核日期：2026-12-10；方式：只读 + 抽核源值 + 门禁全量复跑；未跑仿真；未 commit、未 push。
- 被审两份：`R5-01_RESULT_MATRIX.md`（§31 新增、§6「独立多层」行短指针）；`R5-01_EXIT_ASSESSMENT.md`（§2b.10 新增、§2b.7 拆出「独立多层（two_floor）」行）。
- 上游证据抽核面：`evidence_two_floor_offline/closure_2026-12-10/`（READING.md、rc.txt、五例 .out、test_scene.out、content_unchanged.txt、artifact_prefix_only.txt、code_ref.txt、L1_独立复核报告.md）、`TWO_FLOOR_RUNTIME_PLAN_2026-12-10.md`。

| 项 | 结果 | 依据 / 命令 / 读数 |
| --- | --- | --- |
| 1 验收 1（矩阵 §31） | PASS | 标题逐字：`grep -F '## 31. 2026-12-10 T-20261210-12：two_floor 离线路径收口（运行级另案）'` 命中 1 处（L502），`od -c` 核全角「：」「（）」字节无差。五要件齐：①`rc.txt` 五例（default/upstairs/downstairs/upper_detour/blocked）全 `rc=0`，五份 .out 均 `ok:true`，blocked 含 `"expected_refusal":"E_PLAN_NO_ROUTE"`；②`test_scene.out` 尾 `Ran 15 tests in 27.819s`＋`OK`；③④工件行「仅 apps×4/graphs/registry 路径前缀与 manifest sha 变」「15 件内容逐字节不变」——`content_unchanged.txt` 15 行全 `SAME`（`wc -l`=15、` SAME$`=15，含 worlds/maps/geometry/tasks/configs 与 README/test_scene/validation）；⑤`artifact_prefix_only.txt`＝`minus=31 plus=31 bad=0`。绑定：`grep -c` 06bda6a5／a5dc60e9／2b65f501 各 1 处；证据目录实存且与 READING §6 清单吻合；`TWO_FLOOR_RUNTIME_PLAN_2026-12-10.md` 实存。三 SHA `git log --oneline -1` 均命中（a5dc60e9 仅 code_ref.txt +16、2b65f501 仅 L1 报告 +62）。 |
| 2 验收 2（§6 指针） | PASS | `git show 54b71eed -- …R5-01_RESULT_MATRIX.md` 逐 hunk：hunk1（L138）仅行尾追加，旧行全文＝新行前缀（逐字），状态列 `NOT_RUN` 与旧描述「场景执行器未接 install 产品」逐字保留，插入串恰为「；离线面已收口，见 §31；运行级仍 NOT_RUN，规划待裁」；hunk2 为文末纯增 §31（+16 行），无其它删改。 |
| 3 验收 3（§2b.10/§2b.7） | PASS | §2b.10 标题逐字命中 1 处（L165）；正文绑定三提交/证据/规划件，与矩阵 §31 同口径。§2b.7 独立行逐字在册（L140）：「独立多层（two_floor）｜离线面已收口（五例 rc0、test_scene 15/15，矩阵 §31）；运行级仍 NOT_RUN，规划待裁；出口判定不变」；「其余行」同步剔除「独立多层」＝本件唯一删除行。§2b.6 整节父/现行 sha256 相同（`3505100…`，8 行）、§2b.9 同（`5997988…`，16 行），§2b.8 亦同（`40f5478…`）。出口抬头 L7「出口判定仍为「未达」」、L8「R5-01 未达正式出口」与 §2b.8 未达句均在；本提交新增行无「已解决/已达标/已闭合/整体通过」字面（grep 仅命中既有否定句与既往 L1 引文）。 |
| 4 验收 4（状态/范围/卫生） | PASS | `.ai/state.json`：T-20261208-25 `status=blocked`／`owner=human`／updated_at 2026-12-08 05:53:11 未动；T-20261210-13 `in_progress`／`qoder`／generation 1／baseline 2b65f501。`git show --name-status 54b71eed` 仅 2 个 M md（+29/−2），无代码/launch/判据/阈值/运行级入口。上游读数抽核与证据一致（rc.txt、test_scene.out、content_unchanged.txt、artifact_prefix_only.txt，读数见第 1 项）。复核开始 `git status --porcelain` 空；`git rev-list --count origin/main..main`＝16（只 commit 不 push）。`dev.py docs --check` rc=9 仅既有「04 段数 548 ≠ 期望 537」。`dev.py lint` rc=5：断链 40／孤儿 476／戳失真 23／空件 0／同名 10 组；与父一致——提交零文件增删、新增/删除行零 markdown 链接（`LINK_RE`）、两件抬头戳 2026-12-10＝末次提交日（`STAMP_RE` 不判失真）、其余 626 件未动 ⇒ 四项读数与父提交相同，无新增红。 |

- 抽核命令（可复算）：`git show 54b71eed`（逐 hunk）；`grep -c '06bda6a5\|a5dc60e9\|2b65f501' R5-01_RESULT_MATRIX.md`；
  `awk '/^### 2b\.6 /{s=1} /^### 2b\.7 /{s=0} s' <md>`／`/^### 2b\.9 /…/^### 2b\.10 /…|/^## 附/…` 抽段 `sha256sum` 对 `git show 54b71eed^:<md>` 同段；
  `cat …/closure_2026-12-10/{rc.txt,content_unchanged.txt,artifact_prefix_only.txt,test_scene.out}`；
  `python3 -c` 读 `.ai/state.json`；`git status --porcelain`；`git rev-list --count origin/main..main`；
  `python3 scripts/dev/dev.py docs --check`；`python3 scripts/dev/dev.py lint`。

- 发现 N：
  - N1（观察，非阻断）：`default.out` 与 `upstairs.out` sha256 相同（`ddfd9d52…`）、内嵌 `"case":"upstairs"`——缺省即 upstairs，READING §3.1 与上游 L1 报告均已注明；「五例」按跑次计，语义无扩展，后续引用勿把缺省跑次当第六条独立数据。
  - N2（观察，非阻断·口径）：矩阵 §31「工件」行只述生成器产物（apps×4/graphs/registry＋manifest）；施工提交另含 `two_floor_nav.py` +2、`scene.py` +15/−3、`sim_backends.yaml` +1 三处代码面改动，由同节「边界」行与上游证据/报告覆盖，不构成漏记。
  - N3（观察，非阻断·追溯链）：上游 L1（T-12）报告落盘时点 `rev-list`=14、孤儿 475；经 `a5dc60e9`（仅 code_ref）与 `2b65f501`（+L1 报告一件）后为 16/476；本卡「孤儿 476 与父一致」与该链自洽。

- 结论：`L1 PASS`（blocking＝0；验收 1–4 全 PASS；N1–N3 均非阻断）。
- 边界：除本节外未改任何文件；未跑仿真；未 commit、未 push；本节落盘后按坑17执行 `setfacl -m u:ros1-slam:rwx` 于本文件。

### 2b.14 仿真单一路径收敛（C）与 two_floor 运行级尝试同步（T-20261215-08）

- 路径：仿真唯一权威路径 `subprojects/simulation/ws`（容器 `/opt/ros1-slam/subprojects/simulation/ws`）；旧别名挂载与旧路径环境变量退役；活面扫描（7 个活根）`sim_ws` 108→0、`sim_repo` 7→0、`V8_SIM_ROOT` 20→0；two_floor 工件 canonical 重生成，内容目录 12/12 逐字节不变。
- 安装代际：x86_sim build_key `fc001114…`（BUILD_RC=0）；`NAV_INSTALL_PREFIX/share/simulation/config/sim_backends.yaml` 与源同 sha `642375cf…`；容器 `verify_install` rc0 与 `/opt/ros1-slam/sim_ws` 不存在；`docker/.env` 已由旧 c2e0 指向新代际。
- two_floor：离线五例 plan 在新安装前缀下 rc0（blocked `E_PLAN_NO_ROUTE`）；`--execute` 五例均在预检拒窗（rc=2/preflight rc=5：既有冻结 ISO 哈希失配 e1c9984d≠56276460，且旧 ISO 仍用旧布局/包名），未启动 Gazebo/ROS，无到达/拒绝判据 ⇒ 运行级仍 **NOT_RUN**；改预检/判据载体需另行授权，本卡未改。
- 结论：**R5-01 出口判定仍为「未达」**；上述为路径/构建同步与运行级阻塞证据，不构成运行级或出口 PASS。

### 2b.15 T-20261215-10：T-07/T-08/T-09 结果面同步

- **T-20261215-07**：Gazebo 单资产统一为 `test_yard.world`（8 件 2×4 无重叠、716 links、sha `385b57…`），NIST Console 面只留缩放件并删 `sim_nist` 栈（17→16，当时口径）；`world_registry` 8/9/4 全 21 `.world` 分类；L1 r1 FAIL→订正 `28d6e1e6`→r2 PASS，报告 `L1_独立复核报告_T07_r2.md`。该卡无编译源码改动、未重建 x86 安装代际，运行 smoke 为源视图环境，不当作最终安装态（矩阵 §37）。
- **T-20261215-08**：单一路径方案 C 完成（唯一权威路径 `subprojects/simulation/ws`，7 活根旧路径引用清零，历史 note 白名单 363），two_floor 工件 canonical 重生成（内容目录 12/12 字节同）；新代际 `fc001114…`、`verify_install` rc0。但 two_floor 五例 `--execute` 仍被冻结隔离载体预检拒绝（`LEGACY_SHA` 失配 + 旧布局/包名），**运行级仍 NOT_RUN/阻塞**，无到达/拒绝判据，不宣称 PASS（矩阵 §38）。
- **T-20261215-09**：7 个默认 estimator 入口与 Console 主栈（13 栈，删 `*_super`）统一 `super_lio`，`default="faster_lio"` 活面 0 命中；适配层项目侧 PCD 导出接入 `mapping_save` 归档（不依赖上游 `save_map`，不写 `data/maps`，上游未改）；新代际 `c5587021…`，安装态 `m2_smoke` stageA PASS 10/0、stageB PASS 8/0（阶段读数属该代际），Console 运行读数为源视图；显式 `faster_lio` 对照可运行。真机/ARM 实载仍 **NOT_RUN**，不宣称真机已验证（矩阵 §39）。
- **整体出口**：本节仅为结果面同步，未改源码/判据/容差；two_floor 运行阻塞与后续 P4 HDL、SCAN、FAR/Safety/OPN-03、最终全矩阵门禁尚待 T-11–T-15；**R5-01 出口判定仍为「未达」**，按后续卡重评；旧节原文不回改。


### 2b.16 T-20261215-11：冻结隔离载体重基与 two_floor 运行级五例（2026-12-16）

- 冻结隔离载体（`v3_isolation.sh`/`nav_isolation.py`/test/wrappers）已按 canonical 布局/包名/新 hash 重基并按 P8 回写
  `note/05`/`note/07`；正负对照 `10/10`、`5/5`、`2/2`、test `39/39`、容器 `nav_window_preflight rc=0`；门值/阈值/白名单未放宽。
- 新安装代际 `a1916d7a3bd4275383cffb023079231d93a125ef1541a5ccff73a01290981f63`（`verify_install` rc0、登录环境 canonical）。
- two_floor 五例最终代际结果：`upper_detour` PASS、`blocked` PASS（`E_PLAN_NO_ROUTE`）；`default`/`upstairs` FAIL
  （`E_LOCAL_SUPPORT` on v3 disjoint-cell stair transfer），`downstairs` FAIL（app 到达但 trace command-integral Z 校验失败）。
  根因在 `navigation/tracking` 对 v3 互斥支撑 cell 过渡/边界渐近驱动缺陷，该路径不在 T-11 作用域，本卡未改；2/5 PASS，
  阻塞如实登记。待含 `navigation/` 作用域的后续卡修复 tracking 后复跑；**R5-01 正式出口仍为「未达」**，真机/ARM NOT_RUN。
  证据：`note/进度/00_专题/00_v9.1_R5-01_T11_TWO_FLOOR_2026-12-15/`。


### 2b.17 T-20261215-12：P4 HDL 地图/评测口径对齐与四工况（2026-12-16）

- 同一世界/同源采集地图按 `frame-transform 0,0,0.45,0,15.0` 对齐（评测夹具不改受管 data/maps/registry），place 0.029–0.040 m；
  但最终安装代际四工况按原 p4_judge 为 normal FAIL（HDL 运动期 est/gt 发散，est 0.150 vs gt 0.839/BT 未 reached）、
  obstacle PASS、locloss FAIL（服务注入与恢复不自行复动通过，新任务未解锁）、cancel PASS ⇒ 2 PASS / 2 FAIL。
  不改阈值；剩余阻塞归 HDL 运动期估计漂移/估计器线；**R5-01 正式出口仍「未达」**，真机/ARM NOT_RUN。证据目录同上。


### 2b.18 T-20261215-13：SCAN 最终代际四工况回归（2026-12-16）

- 最终安装代际 a1916d7a、单一路径、super_lio 默认：normal PASS；obstacle INVALID（readiness 120s 未成立）；
  cancel 双口径 new PASS（归零 0.101s/5s 停稳 0.0m）而 legacy INVALID（LIO 前置 0.1847<0.25），整体 FAIL；
  locloss FAIL（cmd never zero after LIO loss）。阈值 5s/0.01m 未改，历史 FAIL 保留；不宣称四工况全过。
  **R5-01 正式出口仍「未达」**；真机/ARM NOT_RUN。证据 `00_v9.1_R5-01_T13_SCAN_2026-12-16/`。


### 2b.19 T-20261215-14：FAR / Safety / OPN-03 三项裁定落册（2026-12-16）

- FAR：实验后端，不参与 Support 主线验收、不阻塞 R5-01；HDL 地图对齐后另案重评。
- Safety：仅闭合仿真/安装态安全链授权边界（候选源/唯一写者 /cmd_vel=safety、hold/estop/失联/cancel 证据在册）；
  真机最终授权仍 NOT_RUN，不签真机许可。
- OPN-03：在线 CAP 未授权、离线 `traversability.public` PASS；不新增在线消费者，另裁条件=新主理人授权与在线切片。
- 文档-only，不改判据/阈值/源码；**R5-01 正式出口仍「未达」**；证据 `00_v9.1_R5-01_T14_RULINGS_2026-12-16/`。


### 2b.20 T-20261215-15：R5-01 最终代际全矩阵门禁与出口评估（2026-12-16）

- 最终代际 a1916d7a 冻结（生产面自 77954c9e 无改动、verify_install rc0）；最终代际仍有未闭合适用项：
  P4 HDL normal/locloss 运动期估计漂移（2 PASS/2 FAIL）、two_floor 2/5（tracking 互斥 cell 过渡）、
  SCAN normal PASS/obstacle INVALID/cancel 双口径 FAIL/locloss FAIL、最终全矩阵/门禁未全绿（host dev gate
  sim-viz 未运行 gate_rc=9、docs 04 段数 566≠537 既有基线红、VCC/ISO 等在册）。
- 按卡面“仅当所有适用项在最终代际、原判据下有独立 L1 支持时才可改为达到”，**R5-01 正式出口继续「未达」**；
  真机/ARM 仍 NOT_RUN，不启 R5-02/R5-03。证据 `00_v9.1_R5-01_T15_FINAL_2026-12-16/`。


### 2b.21 T-20261216-03：HDL 定位链恢复（2026-12-16）

- 根因单变量实测：粗 NDT 2.0/降采样 1.0 是 IMU 预测发散主因；细 NDT 1.0/0.3 + `use_imu=true` 稳定（Gazebo
  指令阶跃加速度尖峰在细参数下非根因）；原生 `hdl_global_localization` 接通并对齐地图地图夹具完成 3/3 重定位
  （查询 4.17–5.05 s，dwell 后 xy≤0.0493 m、yaw≤0.0153 rad）。最终代际 `c05e56ba…` verify_install rc0，
  仿真默认固化 `use_imu=true`/细 NDT/global_localization=true 与 BBS ±10 m 参数（3 件源码，第三方未改）。
- P4 四工况原 `p4_judge.py`：基线评测图 2 PASS/2 FAIL，失败仅因 local `goal_tolerance_m=0.15` 与 BT
  `WaitArrival 0.05` 不匹配；按 R4-01C 先例用评测夹具副本（local 0.005，归档 `fixtures/`，生产夹具与判据阈值未改）
  重跑得 **4 PASS/0 未通过**（normal/obstacle/locloss/cancel 全 PASS）；基线及中间失败证据保留不回改。
- 边界：真机/ARM NOT_RUN；mcl_3dl/LIO 仅评估未实装；R5-01 正式出口仍「未达」（other items 未闭合）；
  证据 `00_v9.1_R5-01_HDL_RECOVER_2026-12-16/`。

### 2b.22 2026-12-18 主理人裁定：FAR/PCT 纳入验收

- **裁定**：FAR 与 PCT 均纳入 R5-01 全局规划验收；§2b.19 中“FAR 实验后端、不参与 Support 主线验收”的验收排除口径
  被本裁定覆盖。FAR 仍按其原生 `WaypointStream`/滚动航点语义核验，不把两点滚动段伪装成 CAP-05 完整 `Route`；
  PCT 按洁净室 `Route`/`global_pct` 语义核验。真机/ARM 仍 NOT_RUN，不改变 Safety/OPN-03 边界。
- **在册状态**：PCT：`T-20261217-01` 已收口（`global.pct` 套件、15 项测试、独立 L1 PASS），`T-20261217-03`
  PCT+MCL 组合实跑 PASS；FAR：`T-20261216-05` 已收口（`global.far` 套件、79 项测试、独立 L1 PASS），
  但 `T-20261217-03` FAR 官方案例因地图单格空洞 FAIL、补充直线任务 PASS，仍在册未闭。
- **出口**：纳入验收后两算法均须纳入最终代际全矩阵与 R5-01 复评；当前 R5-01 正式出口仍「未达」，不因本次裁定改判 PASS。
  证据 `00_v9.1_RULING_2026-12-18_FAR_PCT_OPN06/`。

### 2b.23 2026-12-18 主理人裁定：OPN-03 公共通行评估有限在线切片

- **裁定**：OPN-03 剩余子项落册 `00_v9.1_OPN-03_裁定_2026-12-18.md`：采用现行
  `TerrainObservation`/`TraversabilityAssessment` 契约；能力证据来自机器人实测且 Console 允许手动填写（保留
  来源/证据域，仿真统计不自动转为真机 tested）；核心纯库+按需适配/服务；测试任务可按场景搭配建图/定位/全局/局部
  等算法，公共通行评估为可选输入（Console 多角色算法组合另切片）；硬约束优先、迟延保守上界/减速度保守下界；
  超时/旧数据/丢包/版本不符退化为 hold，不复用旧评估；CAP-05 完整 Route 与 FAR WaypointStream/PCT Route 语义不变；
  有限在线切片仅限仿真/测试任务、不接真机/ARM、评估恒 `grants_motion=false`。
- **状态/出口**：离线 `traversability.public` PASS 保持；在线消费者未实现/未验收（**NOT_RUN**），不写 PASS；R5-01 正式出口仍「未达」，
  真机/ARM NOT_RUN，Safety 最终许可与冻结阈值不变。

### 2b.24 T-20261218-08：FAR+SCAN 接入 Console/验收与 far_node 根因修复（2026-12-18）

- **根因闭环**：FAR stale 支路不再覆盖世界系 `frame`（新增 AST 回归）；身份瞬时拒绝由 C++/Python `/clock` 缓存
  数十毫秒正偏差引起，最小修复为 0.05 s 有界容差 + `detail` 诊断 + `valid_from` 钳位，时钟回滚仍严格拒绝，
  既有回滚合同单测不放宽（FAR 82 passed/1 skipped）。`far_scan_bridge` 帧语义改为默继承 incoming + 新 Header
  不篡改输入（16 项 ALL PASS）；`scan_far_sim.launch` 恢复默认 `waypoint_timeout_s=10.0`；新安装代际
  `f2521ea2…` 构建与 `verify_install` 均 rc=0，安装物与源码 sha256 一致。
- **实跑/接线**：Console 场景目录/API/UI 接入 `far_scan`，隔离端口运行 `v_scan_far.sh` 的两次独立 M1 官方案例
  （API 与 UI 各一次）均 PASS；次轮 `gt=0.0897 m`、`est=0.1008 m`、`bt_outcome=reached`、`rejected_results=0`、
  `stale_waypoints=0`，无 `E_FAR_TERRAIN`/`E_FAR_REFERENCE_RESULT`；默认 10 s 下到点后 stale 触发一次
  `invalidations=1`，末帧 `E_FAR_CANCEL_UNACKED`/`points=0`（`path_state=failed`、`outcome=reached`）如实保留。
  Console 宿主 61 unittest + 21 pytest + 7 ops + node 全 PASS；`test_bt_config.py` 2 FAIL 与既有 HEAD baseline
  逐行一致（nav_bt 不在作用域，未改）；旧失败证据、T-07 原件、`scan_planner` 上游与冻结阈值未改。
- **出口**：**R5-01 正式出口仍「未达」**（全矩阵其余适用项未全闭合）；真机/ARM **NOT_RUN**；只 commit 不 push；
  证据 `note/进度/00_专题/00_v9.1_FAR_SCAN_FIX_CONSOLE_2026-12-18/`。

### 2b.25 T-20261218-09：Console 低项、FAR 旧失败作废与手动待办登记（2026-12-18）

- **Console 收口**：`v_scan_far.sh` 无效安装前缀显式 FATAL rc=2；场景状态/日志回显 `install_prefix`
  （环境值或 `container-default`），Console 宿主 61 unittest + node 全 PASS；8780 agent 重启为 PID 850891
  （127.0.0.1 + f252 前缀），`/api/scenarios` 与 `/api/capability/summary` 恢复 200，供用户手动测试/能力表使用。
- **FAR 旧失败作废/复评**：按主理人授权物理删除旧 FAR+mcl_3dl+local_native 官方 goal 单格空洞 FAIL 与默认超时
  失败原件（4 个 `far_mcl_*` JSON + `far_launch.log`），补充直线 PASS 原件保留；旧失败不再作为 R5 未闭项。
  新代际 f252 FAR+SCAN M1 官方 goal 独立复评 **PASS**（GT 0.1062 m、est 0.1476 m、travel 1.4655/1.4192 m、
  `rejected_results=0`、`stale_waypoints=0`，`waypoint_timeout_s=10.0`；到点后 stale 一次与 §2b.24 同口径如实保留）。
- **手动待办/边界**：two_floor、SCAN 残余、OPN-03 在线切片按用户口径移出自动待办，记为“人工通过 Console 任务台
  手动测试待回填”（不写 PASS；OPN-03 在线仍 NOT_RUN）；P4 HDL 保留生产阈值、按 `arrival005` 评测夹具待最终复评；
  机器人能力表延后填写（口头默认 ≤13 cm 楼梯/≤30° 坡，不作 `tested` 证据）；真机/ARM **NOT_RUN**；
  **R5-01 正式出口仍「未达」**；证据 `note/进度/00_专题/00_v9.1_CONSOLE_CLEANUP_2026-12-18/`。

### 2b.26 T-20261218-10：P4 HDL 最新代际 f252 arrival005 四工况复评（2026-12-18）

- 按已登记 `arrival005` 评测夹具（生产阈值/`p4_judge.py` 未改）在 f252 用外部 Gazebo+HDL 链复评：
  **2 PASS / 2 未通过**。obstacle PASS（离线 5/5+在线 pen0/zero 3.36 s/deleted）、cancel PASS（ack 1:cancelled、
  5 s 位移 0.0102 m、replay PASS）；normal FAIL（gt 0.376 m、BT 未 reached）、locloss FAIL（stop/recovery PASS，
  但 rearm `bt_reached=false`/`rearmed=false`）。
- 与 T-20261216-03 c05e56ba 历史 4/0 不同；本次失败原件与历史证据均保留，不造绿；nav/loc 失败原因未定待另诊断。
  首次误在无 GPU 的 sim 容器整组运行（1 PASS/3 未通过）仅作诊断保留；最终判定为 sim-viz 逐项复跑 `p4_viz/`。
  真机/ARM **NOT_RUN**；**R5-01 正式出口仍「未达」**；证据 `note/进度/00_专题/00_v9.1_P4_HDL_FINAL_2026-12-18/`。

### 2b.27 T-20261218-11：Console 多角色算法组合与 BT 接入（2026-12-18）

- `scenarios.json` 为 two_floor/p4_hdl/far_scan 增加 `roles`（mapping/localization/global/local）白名单与默认，
  `scenarios.py` 校验 role 选项/默认唯一/global=algorithm 并兼容旧请求；`far_scan` mapping 经 `FAR_SCAN_ESTIMATOR`
  透传 `v_scan_far.sh`（仅 super_lio|faster_lio，非法 FATAL rc=2）；Console 状态/API 带 `roles`。
- UI 增加 建图/定位/全局规划/局部规划 角色选择并按角色随请求下发（global 同步 algorithm）；测试与静态断言通过
  （Console 61 unittest、node ALL PASS、负控 rc=2）；仅角色编排/透传，未改固定角色链实际算法、未重跑仿真；
  真机/ARM **NOT_RUN**；**R5-01 正式出口仍「未达」**；证据 `note/进度/00_专题/00_v9.1_CONSOLE_MULTIROLE_2026-12-18/`。
