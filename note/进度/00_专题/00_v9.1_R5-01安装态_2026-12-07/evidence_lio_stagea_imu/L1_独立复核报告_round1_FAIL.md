# T-20261208-48 · 独立 L1 复核报告（只读，纯离线）

> 复核单元：`T-20261208-48` L1（Stage A 转向 IMU 输入正确性：陀螺坐标口径订正 + 加速度补测）
> 复核者：独立 L1 新 session（Qoder，只读，非施工者）
> 会话：本轮独立复核 session，2026-12-08 17:44–18:00 CST
> 被审提交（完整 40 位）：`79252062031f6bd12047f048738b81468c6e67c4`
> （diag(T-20261208-48): 陀螺口径订正 + Stage A 加速度实测（相位速度阶跃脉冲可重复））
> 前置提交：`61645576f67c9dfdf7f2c5807fc4750a3c01edad`（同卡陀螺订正；被审范围 f67401de..79252062 含此两笔）
> 卡基线父：`f67401de9adca6262298d50524a2861ffc9b8dd3`
> 日期：2026-12-08（CST）
> 临时目录：`/tmp/l1_t48/`（`gyro_frame_readings.json`、`run{1,2,3}_imu_readings.json`、`indep_check.py`）
> 唯一仓内写入：本文件。未 `git add`/`commit`/`push`；未改判据/配置/数据；未重跑 Stage A 仿真
> （只跑离线脚本复跑与独立自查）。
> 复核时刻：HEAD=`79252062`；`origin/main=5b84bc33dd57ec78aa87e98c37bdc0a012b0da71`（未推进；领先 23 未推送）

## 0. 总评

**FAIL（6 个复核单元：第 3 单元 FAIL，其余 5 单元 PASS）。**

施工者主结论的**核心数值全部自产复现**：陀螺新口径 +0.114%/+0.144%（内部窗 +0.152%/+0.201%）；
三跑相位切换单帧脉冲（run1 4 次、run2/run3 各 4 次＋生成落地 186）；init bundle 569/520 帧、
G/|mean_acc|=0.9998/0.9996；run2 比力模型逐相位残差；真机 23707 帧统计；时序「输入脉冲最早」。
两个脚本 `--selftest` 全 PASS；gyro 读数重跑**逐字段 0 差异**，run1/run2 差分读数重跑**逐字段 0 差异**
（run3 仅 `ordering` 由在册 null 变重跑已算出，见 §2）。

FAIL 集中在**证据文档与在册机读件的自洽**（均可一行级订正、不需任何重跑）：
1. README §4.1 表 5 个单元格与 `run*/imu_readings.json` 不符（run3 偏移 41/2/6/2 实为 30/4/4/6 ms；
   run2 back Δv_gt 0.487 实为 0.462）；
2. 脉冲范围/跑数口径三处不一致（README §0「3–80」、§4.1「2–79」、LIO_CAUSE「2–79」；机读件实为
   **3–79 ms**；README §0「四跑均复现」实为**三跑**）；
3. 「落地冲击只影响均值末位、不影响最终 G 归一化」与机读件不符（去除落地帧 |mean| 9.5016/9.4741，
   G/|mean| 将变 1.0325/1.0355；方向 ±0.001° 内不变）；
4. 「gyro 无对应」与 run1 数据不符（back/post 的 ω_y 同步 100 Hz 交替：中位 |ω_y| 0.083/0.079 vs
   基线 0.0067 rad/s，与 acc_x 相关 0.969/0.951）；
5. README §2「`/mapping/imu_topic=/livox/imu`」参数路径有误（meta 记录 null；实为 yaml
   `common.imu_topic`，见 `faster_lio_outdoor.yaml:2-3`）。

本报告不构成正式出口，不代签 done，不代发许可结论。

## 1. 范围与禁改 — PASS

- `git diff f67401de..7925206 --stat`：**54 件，+66420/−2**；`--name-status`：1 M（`LIO_CAUSE.md`）
  + 2 A（`evidence_lio_simreal/real_imu_all.jsonl`、`real_odom_all.jsonl`）
  + 45 A（`evidence_lio_stagea_imu/`：README/GYRO/gyro_frame_readings 3 件 + run{1,2,3} 各 13 件
  + 3 个 console.out）+ **6 件** `scripts/verify/*`。
- `scripts/verify/*` 实为 **6 件 = 5 A + 1 M**：`lio_gyro_frame_correct.py`、`lio_stagea_imu_diff.py`、
  `lio_stagea_imu_hook.sh`、`lio_stagea_imu_probe.py`、`lio_stagea_imu_run.sh`（A）；
  `lio_real_bag_extract.py`（M，+9 行：新增 `--full` 参数，另写 `real_imu_all/real_odom_all.jsonl`）。
  复核简报写「5 件」应指 5 个新增件；这个 M 仍在卡面 `scripts/verify` 白名单内，且是产出两件
  real_*_all 的必要改动，旧行为不变（diff 仅增行）。
- 禁改面：`git diff f67401de..7925206 -- subprojects navigation/vendored
  navigation/robots/drivers/lite3_drivers/scripts/sim_adapter.py
  navigation/algorithms/mapping/lite3_slam/config scripts/verify/gate_chain.txt` **输出 0 字节**。
- `LIO_CAUSE.md`：两笔共 +41/−2。前置提交 `61645576` 仅 1 个修改 hunk——§12 候选排序指针行
  （原 2 行 → 改写为 3 行：加括注「经 T-48 订正为坐标投影伪差，见 §13；原读数保留」并重排）；
  核对原文：候选①–⑤、deskew 排除、步③授权等**逐字保留**，无任何原读数被改；
  其余为纯追加 §13。`7925206` 对 LIO_CAUSE 为 **23 行纯追加、0 删除**（§14）。
  两处均为「§12 指针行除外」的允许面。
- 证据目录 45 件全部为 md/json/jsonl/csv/txt/log/pid，无 `*.py/*.sh/*.launch` 代码副本；
  T-47 原报告 `evidence_lio_simreal/README.md` 未被改动（仅新增两个 real_*_all.jsonl）。

## 2. 脚本可复跑与自检 — PASS

- `python3 scripts/verify/lio_gyro_frame_correct.py --selftest`：**3/3 PASS**
  （正方向恢复 base=[0,0,0.600000]；反方向误差 **30.000°**=2·pitch；四元数角度/轴正控 15.000°/Y）。
- `python3 scripts/verify/lio_stagea_imu_diff.py --selftest`：**PASS**
  （静止比力 f=[−2.539,0,9.476]；四元数正控 15.00°/Y）。
- 陀螺重跑（输出 `/tmp/l1_t48/gyro_frame_readings.json`，sim 源 `evidence_lio_turn/run1_default、run2_slow`）：
  run1 旧 **−3.280%** → 新 **+0.114%**（内部 +0.152%）；run2 旧 **−3.264%** → 新 **+0.144%**（内部 +0.201%）；
  mount 数据复核 **15.00°/14.98°（轴 Y）**；与在册 `gyro_frame_readings.json` **递归逐字段 0 差异**
  （含 urdf 块、窗口、n、published 均值、横向残余）。四元数口径自查：`conj(q_gt)⊗q_imu` 方向正确；
  ω_z 真值 **0.58/0.28 rad/s** 量级正常（非几十）；发布陀螺 x/z = **−0.2672/−0.2678 ≈ −tan15°**。
- 三跑差分重跑（`lio_stagea_imu_diff.py --run runN --out /tmp/l1_t48/runN_imu_readings.json
  --real-dir evidence_lio_simreal`）：
  - run1、run2：与在册 `imu_readings.json` **递归逐字段 0 差异**（含 spikes、init_bundle、force_model、
    tf、ordering、real 块）。
  - run3：除 `ordering` 外 0 差异。在册 `run3/imu_readings.json` 的 `ordering=null`，重跑（现有
    `analysis/state_analysis.json` 在场）已算出与 README §5 一致的 ordering（turn_start 25.5、
    state 口径偏移 0.0 ms、cov_ba1 26.351=+0.851 s、局部 0.15 m +0.061 s）。成因：该 JSON 生成时
    analysis 尚未落盘（run1/run2 JSON 均含 ordering）。属可解释的再生成时序差，不推翻任何读数；
    建议重生成一次以自含（见 §7 订正 9）。
- 复跑命令全部 `timeout 300`、纯离线、只读仓内件；未启动 ROS、未碰容器。

## 3. 数据完整与自洽 — FAIL（文档 vs 机读件 5 格 + 4 处表述）

### 3.1 通过项（我自算）

- `meta.json` counts ↔ 文件行数全部一致：
  | 跑 | imu | gt | odom | cmd | tf_static | state | state 窗（s） | state 中位 dt |
  |---|---|---|---|---|---|---|---|---|
  | run1 | 5923/5923 | 1480/1480 | 297/297 | 1085/1085 | 4/4 | 418 | 3.041–45.258 | 0.1006 |
  | run2 | 9078/9078 | 2270/2270 | 420/420 | 1064/1064 | 4/4 | 420 | 2.891–45.255 | 0.0999 |
  | run3 | 9070/9070 | 2268/2268 | 423/423 | 1069/1069 | 4/4 | 423 | 2.657–45.240 | 0.1007 |
  `analysis/state_analysis.json#frames` = 418/420/423，与 state.jsonl 行数一致；10 Hz × ~42 s 合理。
  run1 imu 首帧 15.716（out 相位前 21 ms）↔「探针晚启、缺初始化窗」（init status=missing）；
  run2/run3 imu 首帧 0.042/0.049（captured）——与 README §2 一致。IMU 帧名三跑全部 `rslidar`。
- init bundle（脚本路径：首帧 state stamp 前全部 IMU，与 `IMUInit` 逐帧累积语义一致；state dump 只在
  初始化完成后逐帧写，`laser_mapping.cc:349`）：
  run2 n=**569**、mean=[−2.540,−0.0006,9.4775]、|mean|=**9.8120**、G/|mean|=**0.999796**、cov_diag=[3.85,0.0001,53.67]；
  run3 n=**520**、|mean|=**9.8138**、G/|mean|=**0.999617**、cov_diag=[4.22,0.0001,58.72]。
  `imu_processing.hpp:307-312` 实读：`init_iter_num_>MAX_INI_COUNT(20)` 时 `cov_acc_` 先乘
  `(G/|mean|)^2`、随即被 `cov_acc_ = cov_acc_scale_` **覆盖**——「G 归一化不进入最终协方差」的
  代码事实成立。
- 相位统计（我自算 |acc| 均值±std，含尖峰，与 README §3.4 逐格一致）：run1 直行 9.85±2.04、转向
  10.00±2.61、回程 14.93±2.18、停车 14.81±2.94；run2 9.85±2.04 / 9.88±2.76 / 9.85±2.16 / 9.88±2.69；
  run3 9.85±2.05 / 9.89±2.78 / 9.85±2.14 / 9.88±2.69。
- run2 比力模型（`f=R_rs^T(a_w+[0,0,9.81])`，剔除尖峰）逐相位残差**与 README §3.3 逐格一致**：
  out [−0.046,0,−0.023]/std[0.600,0.010,0.161]；turn [0.089,−0.002,0.014]/[0.806,0.028,0.217]；
  back [−0.051,0,−0.024]/[0.622,0.010,0.167]；post [0.085,0,0.013]/[0.742,0.010,0.200]。
  「均值 ≤0.09、x 向 std ≤0.81」成立。
- 真机复算（`real_imu_all/real_odom_all`，×9.81）：n=**23707**、118.5 s；|a| p50 **9.74**、p99 **20.17**、
  max **36.00**；|Δa| p50 **2.74**/p90 **9.33**/p99 **18.54**/max **32.40**；>6MAD **91/23707=0.384%**；
  相位 static 9.7965±1.1174（max 21.16）、straight 10.0851±3.0719（31.75）、turn 10.2058±3.422（30.22）；
  91 个 >6MAD 中 30.8% 落在 turn、static 0 个，时间分布跨 88% bag——「无相位锁定 100 级脉冲」成立。
- bag：`real_meta.json` 记 bag=`/tmp/lio_simreal/lite3_turn_20261208.bag`（**仓外**）、
  sha256=`9706535e74ef4edaa131d271c3aef86d65bd2115002f7c3d9095db65feeb1bd8`，与 README/前一份 L1 报告一致；
  主题计数 /livox/imu 23707、/Odometry 1100、/rslidar_points 1184。

### 3.2 FAIL 项（证据文档 vs 在册机读件）

1) **README §4.1 表 5 格不符**（`run*/imu_readings.json` 为唯一机读件；与我的 /tmp 重跑同）：
   - run3 out：README **41 ms** ↔ JSON **30 ms**（尖峰 15.760 − 相位界 15.730）；
   - run3 turn：**2** ↔ **4 ms**；run3 back：**6** ↔ **4 ms**；run3 post：**2** ↔ **6 ms**；
   - run2 back：Δv_gt **0.487** ↔ **0.462 m/s**（run2 turn/post 的 0.487/0.387 正确）。
   其余 9 行（相位、|a|、Δv_imu、其余 Δv_gt）一致；run2 back |a| 100.285 属 0.005 半位舍入，
   不计错（README 100.29 / JSON 100.285）。
2) **脉冲范围三处不一致**：README §0「3–80 ms」、§4.1「2–79」、LIO_CAUSE §14「2–79」、简报亦写
   「2–79」；在册机读件实算范围 **3–79 ms**（run1 {44,3,5,3}、run2 {79,8,6,6}、run3 {30,4,4,6}）。
3) **跑数口径**：README §0「**四跑**均复现」——证据只有三跑（run1/2/3）；应写「三跑（每跑 4 个
   相位切换）」。LIO_CAUSE §14「各 4 次 + 生成落地 186」——生成落地 186 只在 run2/run3（run1 探针
   晚启未录到），且「Δv_imu=0.501–0.502」只对 run2/3 成立（run1 尖峰 0.419–0.558，README §4.1 表
   本身是诚实的）。
4) **README §3.2「首帧落地冲击只影响均值末位……不影响最终 G 归一化（0.9998）」**：机读件
   `init_bundle.mean_excl_spikes` 显示剔除落地帧后 |mean|=**9.5016/9.4741**（run2/run3），
   对应 G/|mean|=**1.0325/1.0355**；落地帧贡献 |mean| ≈ +0.31 m/s²（~3.2%），不是「末位」。
   方向差 ≤0.0008°，且 `cov_acc_` 被配置值覆盖，故「契约成立」结论仍立，但这句解释需按 §7 订正 6 改写。
5) **「gyro 无对应」不成立**（README §0/§4.2、LIO_CAUSE §14）：run1 back/post 的 **ω_y 同步 100 Hz
   交替**——中位 |ω_y| **0.0825/0.0787 rad/s**（run2/3 基线 0.0067），逐帧符号翻转率 **0.99/0.99**
   （run2/3 0.48/0.49），corr(ω_y, acc_x)=**0.969/0.951**；q 逐帧增量中位与 run2 相同（0.0257 vs 0.0256，
   噪声掩盖了 ~0.0002 rad 的角振荡）。即存在**对应的俯仰角速度振荡**，「线性加速度振荡而非刚体转动」
   的表述不成立（「偶发、run1 专属」本身成立）。
6) **README §2「`/mapping/imu_topic=/livox/imu`」路径有误**：meta.json 该键为 **null**；
   `faster_lio_outdoor.yaml:2-3` 为 `common: imu_topic: /livox/imu`（mapping 段只有 extrinsic_*，
   `m2_mapping.launch:22-25`）。LIO 消费 /livox/imu 的实质结论仍成立（yaml 装载路径）。

## 4. 可重复性与时序 — PASS

- 三跑均在**全部四个相位切换**出现单帧脉冲（邻域 |a| 例：9.8/9.8/**100.3**/9.8/9.8：
  - run1：out 44 ms、turn 3 ms、back 5 ms、post 3 ms；|a| 100.29/83.76/104.31/111.69；Δv_imu 0.501/0.419/0.522/0.558；
  - run2：out 79、turn 8、back 6、post 6 ms；|a| 100.29/100.29/100.28/100.29；Δv_imu 均 0.501；另生成落地 t=0.132 s、186.12、Δv 0.931；
  - run3：out 30、turn 4、back 4、post 6 ms；|a| 100.30/100.28/100.28/100.28；Δv_imu 0.502/0.501/0.501/0.501；另生成落地 t=0.139 s、186.12。
  脉冲为单帧（5 ms）成立；run1 back/post 邻帧因振荡抬高（8.6/11.9、15.2/14.9），但 ~100 尖峰仍单帧。
- run1 交替振荡（我自算）：back/post 相邻帧 |Δacc|/2 中位 **11.252/11.057 m/s²**、符号翻转率
  **0.99/1.00**（100 Hz 交替）；run2/run3 全相位中位 **0.010–0.011**、翻转率 0.49–0.51（无）；
  q 范数 0.958–1.041（README「0.96–1.04」）。「run1 专属、run2/run3 无」成立（ω_y 对应问题见 §3.2-5）。
- 时序（`run*/analysis/state_analysis.json`；sustain=3 为「连续 3 帧超阈」首持续）：
  | 跑 | turn 起点 | 转向脉冲（state 口径/相位口径） | 局部 0.15 m | 首持续内部异常 | cov_ba1 首持续 |
  |---|---|---|---|---|---|
  | run1 | 25.533 | +3.0/+3 ms | 25.557（+0.025 s） | grav0/grav2 26.143（+0.610 s） | 26.360（**+0.827 s**） |
  | run2 | 25.683 | +0.0/+8 ms | 25.763（+0.088 s） | ba_norm 26.351（+0.668 s） | 26.552（**+0.869 s**） |
  | run3 | 25.500 | +0.0/+4 ms | 25.557（+0.061 s） | bg2 25.652（+0.152 s） | 26.351（**+0.851 s**） |
  锚点口径：run1 26.051（+0.518 s）；run2 3.096（dz=0.193，初始化污染）；run3 2.989（dz=−0.4705，
  README §4.2 已注明）。三跑一致排序：**输入脉冲（≤8 ms）→ 局部 0.15 m（+0.03~0.09 s）→
  cov_ba/grav（+0.83~0.87 s）**，「输入脉冲最早」成立。

## 5. 只写读数不写因果 — PASS（含 2 条 O 级口径注意）

- 「速度阶跃」作为**发散/协方差异常的因果**没有被写成已证实：README §7 明确「若限幅后发散消失，
  才可把速度阶跃列为已证实输入缺陷」；LIO_CAUSE §14 候选排序仍把「相位切换速度阶跃脉冲」列候选①，
  决策为「提交单变量对照方案待裁」。
- 决策方案合规：单变量（载体/cmd 入口加速度限幅斜坡，a_max≈1.0 m/s²、ω_max≈1.0 rad/s²），
  臂 A=既有 run1–3，臂 B≥3 跑；**未执行**（仓内仅 run1–3，无臂 B 目录/新代际）；不改 LIO 算法参数/
  外参开关/判据（见 §1 禁改面 0 字节；run 用 /tmp launch 副本仅 +2 行 `debug/state_dump_*`，
  `run*/temp_diff.txt` 逐跑留痕；m2_smoke 副本仅改包根与 launch 路径）。
- Stage A 出口条件保持：README §9「A④<1% + LIO/GT 回环一致且连续三轮可重复 + M2 四工况复验通过」；
  `STAGE_A_INSTALL.md:47` 原文未被本卡改动，判据/阈值/代际选择规则均未进 diff。
- O1：README §4.1「Δv≈0.5 m/s＝命令速度阶跃」与 LIO_CAUSE「载体以 SetLinear/SetAngularVel 瞬时改速，
  IMU 如实测到阶跃」是机制性表述；有 `lite3_planar_drive.cpp:103-104`（SetLinearVel/SetAngularVel）
  与 Δv_imu≈Δv_gt 支撑，但不属纯读数，建议改成「读数与命令速度跃变一致」。
- O2：README §4.2 的「⇒ 线性加速度振荡而非刚体转动」为错误机制句（见 §3.2-5），建议删除或改写。

## 6. 边界 — PASS

- `origin/main=5b84bc33…` 未推进（HEAD 领先 23 未 push）；分支 main 无远端跟踪更新。
- 工作树唯一改动为**未暂存**的 `evidence_scan_obs/run8_diag/scan.log`（复核开始时即存在）；
  被审两笔提交对其 0 次触碰（`git log f67401de..7925206 --name-only | grep scan.log`=0）；暂存区 0 件。
- 仓内无本次真机 bag 副本：bag 在 `/tmp/lio_simreal/`（仓外），sha256 四件一致（§3.1）；
  被审范围无任何 `*.bag` 增件；仓内历史 bag（data/bags、旧专题）与本提交无关。
- 本复核只写本文件；临时件全在 `/tmp/l1_t48/`；未动 .ai/、未动 run8_diag、未跑仿真。

## 7. 一行级订正清单（交施工者，均不需重跑）

1. `README.md` §4.1 run3 四行：偏移 **41/2/6/2 → 30/4/4/6 ms**（与 `run3/imu_readings.json#spikes` 对齐）。
2. `README.md` §4.1 run2 back 行：Δv_gt **0.487 → 0.462**。
3. `README.md` §0「3–80 ms」→「**3–79 ms**」；§4.1 表头范围与 `LIO_CAUSE.md` §14「2–79」→「**3–79 ms**」。
4. `README.md` §0「四跑均复现」→「**三跑**均复现（每跑 4 个相位切换）」。
5. `LIO_CAUSE.md` §14：「Δv_imu=0.501–0.502」→「run2/3 0.501–0.502；run1 0.419–0.558」；
   「各 4 次 + 生成落地 186」→「各 4 次；run2/run3 另有生成落地 186」。
6. `README.md` §3.2 末句改为：「落地帧使 |mean| 由 9.5016/9.4741 抬到 9.812/9.814（~3%；不计则
   G/|mean|=1.0325/1.0355），方向不变（≤0.001°）；因 `cov_acc_` 被 `cov_acc_scale_` 覆盖，
   G 归一化不进入最终协方差（契约仍成立）」。
7. `README.md` §0/§4.2 与 `LIO_CAUSE.md` §14 的「gyro 无对应」→「ω_y 同步 100 Hz 交替
   （0.083/0.079 vs 0.0067 rad/s，与 acc_x 相关 0.97；q 增量被噪声掩盖不变）＝刚体俯仰振动分量，
   非纯线性加速度」。
8. `README.md` §2「`/mapping/imu_topic=/livox/imu`」→「`common.imu_topic=/livox/imu`
   （`faster_lio_outdoor.yaml:2-3`；meta 的 `/mapping/imu_topic` 为 null）」。
9. 建议用现有 analysis 重生成 `run3/imu_readings.json`（`ordering` null → 已算出；读数不变），
   使三跑机读件自含。
10. `README.md` §5 run2 转向脉冲「+8 ms」与 run3「+0 ms」混用两种口径：统一为 state 口径
    （+3/+0/+0 ms）或相位口径（+3/+8/+4 ms），并在表头注明。

## 8. 附：复核命令摘要（全部 timeout 300、只读）

- `git diff f67401de..7925206 --stat|--name-status`；禁改面 `git diff -- <6 类路径>`（0 字节）；
  `git diff f67401de..61645576|61645576..7925206 -- LIO_CAUSE.md`；`git log/numstat/branch -vv/rev-parse`。
- `python3 scripts/verify/lio_gyro_frame_correct.py --selftest`；`... --sim-dir .../run1_default
  --sim-dir .../run2_slow --out /tmp/l1_t48/gyro_frame_readings.json`。
- `python3 scripts/verify/lio_stagea_imu_diff.py --selftest`；`... --run .../run{1,2,3} --out
  /tmp/l1_t48/run{1,2,3}_imu_readings.json --real-dir .../evidence_lio_simreal`。
- 独立自查 `python3 /tmp/l1_t48/indep_check.py`（相位统计/交替/尖峰邻域/比力残差/init bundle/
  state 窗/真机分位数/相位落点）；递归 JSON 深比对脚本（float 容差 1e-3、字符串全等）。
- 源码实读：`imu_processing.hpp:118-175,307-312`、`laser_mapping.cc:349,700-728`、
  `m2_gazebo.launch:45-46`、`m2_mapping.launch:7,21-26`、`lite3_planar.urdf.xacro:21,58-62,123-136`、
  `faster_lio_outdoor.yaml:1-25`、`lite3_planar_drive.cpp:98-104`。

—— 复核结束。总评 FAIL（第 3 单元）；核心数值全部自产复现，订正清单 1–10 为文档级，
不改数据/判据/代码逻辑。