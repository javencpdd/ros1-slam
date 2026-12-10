# R5-01 正式出口评估（2026-12-08）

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
| P4 HDL 四工况 | 阻塞未变（HDL 估计器发散 + `hdl_gate` 缺失）；渲染入口与安装态装配缺陷已定位（后者 out of scope） |
| SCAN 障碍 | **原判据 PASS**（raw=50、occ=134、避让/breach/到达/还原均满足）；`cloud_pts_near=0` 为分层诊断限定（camera_init 系降采样云 + SEE_RADIUS=0.55，非第三层硬门，不得洗成 >0）；**口径已裁定**（2026-12-10） |
| 其余行（SCAN 取消/独立多层/FAR/Safety/OPN-03） | 未变 |

### 2b.8 边界

- 出口判定仍「未达正式出口」；本节不将任何阻塞项写成「已解决」。
- 仿真结果不构成真机许可；ARM 实载 NOT_RUN。
- 历史失败记录（run1–run8、nav1/nav2、align_probe、旧代际读数）全部保留、不回改。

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
