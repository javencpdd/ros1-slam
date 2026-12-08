# Stage A 转向 IMU 输入正确性：陀螺口径订正与加速度补测（T-20261208-48）

> 纯离线分析＋既有 Stage A 工况的同窗只读补测；不改算法参数/外参开关/判据/安装代际。
> 脚本可复跑（`scripts/verify/lio_gyro_frame_correct.py`、`lio_stagea_imu_probe.py`、
> `lio_stagea_imu_run.sh`、`lio_stagea_imu_diff.py`）；读数 JSON 与原始件在本目录 `run{1,2,3}/`。
> 第 1 步（陀螺订正）见 `GYRO_FRAME_ADDENDUM.md`；本页聚焦第 2 步加速度补测与决策。

## 0. 结论摘要（只给读数与候选，不写因果）

| 问题 | 读数 | 判定 |
|---|---|---|
| 陀螺是否偏低 −3.2%？ | 旧口径 −3.280%/−3.264%；按运行时 `base_link→rslidar=Ry(15°)` 转 base 后 **+0.114%/+0.144%**（内部窗 +0.152%/+0.201%） | **投影伪差，撤销**（§1） |
| 插件加速度是否可信？ | run2 干净段逐相位与 GT 比力模型残差均值 ≤0.09 m/s²、std ≤0.81（x） | **契约成立**（§3.3） |
| 初始化 `G/|mean_acc|`？ | 首 bundle 569 帧，mean=[−2.54,0,9.478]、norm 9.812、**G/norm=0.9998**；`MAX_INI_COUNT=20` 后经验协方差被配置值覆盖 | **契约成立**（§3.2） |
| 是否有可重复输入异常？ | **每个相位切换后 3–79 ms 单帧 ~100 m/s²（10g）脉冲，Δv≈0.50 m/s，三跑均复现（每跑 4 个相位切换）**；与 GT 速度阶跃一致 | 可重复的**载体速度阶跃伪迹**（§4.1） |
| 偶发异常？ | run1 后段 100 Hz 交替振荡：acc ±11 m/s² 且 ω_y ±0.087 rad/s（相关 0.94），run2/run3 未复现 | 候选机制（接触/速度控制振荡），**监控项**（§4.2） |
| 时序 | 转向脉冲 +3/+8/+4 ms → 协方差首持续异常 +0.83/+0.87/+0.85 s | 输入脉冲最早（§5） |
| 决策 | 无「传感器数据错误」；可复现缺陷＝载体瞬时速度阶跃。**提交单变量对照方案（加速度限幅斜坡），待裁后每臂 ≥3 跑** | §7 |

## 1. 陀螺订正（摘要）

- 运行时 TF/URDF：`base_to_rslidar` = `rpy(0,+15°,0)`、`z=0.34`；数据 `conj(q_gt)⊗q_imu`=15.00°/14.98°（轴 Y）；
  转向窗发布陀螺 `x/z=−0.2672≈−tan15°`；selftest 正反控（正确方向恢复 [0,0,0.6]，反方向误差 30.000°）。
- 新旧口径：run1 旧 −3.280% → 新 +0.114%（内部 +0.152%）；run2 旧 −3.264% → 新 +0.144%（内部 +0.201%）。
  读数与脚本：`gyro_frame_readings.json`、`scripts/verify/lio_gyro_frame_correct.py`；详见 `GYRO_FRAME_ADDENDUM.md`。

## 2. 方法与运行

三跑 Stage A 结论：**A④ 0.1535 / 0.1334 / 0.1377（均 FAIL，≥1%），fly 13–15%**；`lio_loop` 92.9 m（run2）。

- 代际 `1c678d77…`（identity `edebd4c1…`，含 state dump），容器 `ros1-slam-sim`，
  入口 `scripts/verify/lio_stagea_imu_run.sh` → `lio_state_dump_diag.sh`（/tmp launch 副本只加两行 dump 参数）。
- 探针（`lio_stagea_imu_probe.py`）在 roscore 就绪即启动（覆盖初始化），记录：
  `/livox/imu`（源时间戳、frame、三轴 acc/gyro、姿态、协方差首元）、`/tf_static`、`/sim/odom_gt`、`/Odometry`、`/cmd_vel`、meta（`/mapping/*` 读取；`/mapping/imu_topic` 为 null，消费话题取自 yaml `common.imu_topic`）。
- 活动发布端＝`/livox/imu`（Gazebo IMU 插件，frame `rslidar`）；`sim_adapter` 以 `--no-imu` 运行（S1），
  LIO 消费同一话题（`common.imu_topic=/livox/imu`，`faster_lio_outdoor.yaml:2-3`），全链无第二发布者（源码核查：livox 点云插件不发 IMU）。
- 三跑：run1（探针晚启，缺初始化窗）、run2/run3（提前启动，覆盖初始化）；每跑另跑 `lio_state_dump_analysis.py`。
- 真机：只读既有 bag（sha256 `9706535e…feeb1bd8`），全量 IMU/odom 抽取（`--full`）后按同单位（×9.81）同相位对照。

## 3. 加速度契约读数

### 3.1 运行时坐标系

`tf_static`：`base_link→rslidar` t=[0,0,0.34]、q=[0,0.130526,0,0.991445]（15.0°，轴 Y）；
四个 IMU 行 `frame=rslidar`；插件 `gaussianNoise=0.01`、`updateRateHZ=200`（URDF 123–136）。

### 3.2 初始化 `G/|mean_acc|`（run2/run3）

| 跑 | 首帧 stamp | bundle n | mean_acc | \|mean\| | G/\|mean\| | cov_diag（含首帧落地冲击） |
|---|---|---|---|---|---|---|
| run2 | 2.891 | 569 | [−2.540, −0.001, 9.478] | 9.812 | **0.9998** | [3.85, 0.0001, 53.67] |
| run3 | 2.657 | 520 | [−2.540, −0.001, 9.479] | 9.8138 | **0.9996** | [4.22, 0.0001, 58.72] |

- `MAX_INI_COUNT=20`：初始化跑满 21 帧后（`imu_processing.hpp:307-312`）经验 `cov_acc_` 被配置 `cov_acc_scale_` **覆盖**，
  均值/重力方向保留。落地帧使 \|mean\| 由 9.5016/9.4741 抬到 9.812/9.814（约 3%；不计则 G/\|mean\|=1.0325/1.0355），
  方向不变（≤0.001°）；因 `cov_acc_` 最终被 `cov_acc_scale_` 覆盖，G 归一化不进入最终协方差（契约仍成立）。
- 归一化后的比力残差与未归一化同量级（scale≈1），见 §3.3。

### 3.3 比力模型对照（GT→期望 f，指数：插件 acc 与 GT 比力一致性）

| 相位 | run2 残差均值 [x,y,z] | run2 残差 std [x,y,z] |
|---|---|---|
| out | [−0.046, 0.000, −0.023] | [0.600, 0.010, 0.161] |
| turn | [0.089, −0.002, 0.014] | [0.806, 0.028, 0.217] |
| back | [−0.051, 0.000, −0.024] | [0.622, 0.010, 0.167] |
| post | [0.085, 0.000, 0.013] | [0.742, 0.010, 0.200] |

（已剔除尖峰样本；模型：`f = R_world_rslidar^T (a_world_gt + [0,0,9.81])`，`R_world_rslidar = R_gt(q) @ Ry(15°)`。）

### 3.4 相位统计（\|acc\|，m/s²）

| 相位 | run1 | run2 | run3 | 真机（×9.81） |
|---|---|---|---|---|
| 静止/初始化 | 缺（探针晚启） | 9.81（首 bundle） | 9.81（首 bundle） | static 9.80±1.12（max 21.2） |
| 直行 | 9.85±2.04 | 9.85±2.04 | 9.85±2.05 | straight 10.09±3.07（max 31.7） |
| 转向 | 10.00±2.61 | 9.88±2.76 | 9.89±2.78 | turn 10.21±3.42（max 30.2） |
| 回程 | 14.93±2.18* | 9.85±2.16 | 9.85±2.14 | —（真机无回程相位） |
| 停车 | 14.81±2.94* | 9.88±2.69 | 9.88±2.69 | stop 含于 static |

\* run1 back/post 的 14.9/14.8 源于 §4.2 的偶发交替振荡；run2/run3 无此振荡。

## 4. 输入异常

### 4.1 相位切换单帧脉冲（可重复；距相位起 3–79 ms）

| 跑 | 相位 | 距相位起 (ms) | \|a\| (m/s²) | Δv_imu (m/s) | Δv_gt (m/s) |
|---|---|---|---|---|---|
| run1 | out | 44 | 100.29 | 0.501 | 0.449 |
| run1 | turn | 3 | 83.76 | 0.419 | 0.474 |
| run1 | back | 5 | 104.31 | 0.522 | 0.411 |
| run1 | post | 3 | 111.69 | 0.558 | 0.448 |
| run2 | pre（生成落地） | — | 186.12 | 0.931 | 0.566 |
| run2 | out | 79 | 100.29 | 0.501 | 0.487 |
| run2 | turn | 8 | 100.29 | 0.501 | 0.487 |
| run2 | back | 6 | 100.29 | 0.501 | 0.462 |
| run2 | post | 6 | 100.29 | 0.501 | 0.387 |
| run3 | pre（生成落地） | — | 186.12 | 0.931 | 0.566 |
| run3 | out | 30 | 100.30 | 0.502 | 0.412 |
| run3 | turn | 4 | 100.28 | 0.501 | 0.412 |
| run3 | back | 4 | 100.28 | 0.501 | 0.412 |
| run3 | post | 6 | 100.28 | 0.501 | 0.337 |

- 判读（读数级）：脉冲为**单帧（5 ms）**，Δv_imu 与 GT 同刻速度变化同量级（0.34–0.49 m/s）；
  `lite3_planar_drive` 以 SetLinear/SetAngularVel 瞬时改速（配置/源码读数）与脉冲同相位出现，
  列为**候选机制**（待 §7 臂 B 验证）；传感器读数在脉冲处与物理一致，故本卡不称其为「传感器数据错误」。
  真机无此形态（见 §4.3）。

### 4.2 偶发 100 Hz 交替振荡（run1 专属）

- run1 back/post：相邻帧 acc 差/2 中位 **11.25/11.06 m/s²**，q 逐帧增量与 run2 相同（0.0258，插件四元数噪声 σ≈0.01，
  非单位模 0.96–1.04）；ω_y 同步 100 Hz 交替（±0.087 rad/s vs 其余相位 ~0.0067，符号翻转 0.99，与 acc_x 相关 0.94）
  ⇒ 刚体俯仰振动分量（q 增量被噪声掩盖）；run2/run3 全相位无（中位 0.01）。
- 判读（读数级）：run1 专属、**不具可重复性**（run2/run3 全相位 alt 中位 0.01）；机制候选为接触/速度控制振荡，列为监控项，不进入候选排序。
- run3 的锚点口径 `gt_first_exceed_015_anchor15` 在 2.989 s 触发（dz=−0.47 m，属初始化 z 瞬态），
  故 §5 对 run3 只采用转向局部对齐口径；run1/run2 两口径并列。

### 4.3 真机对照（只读 bag）

- 全量 23707 帧：`|a|` p50 9.74、p99 20.17、max 36.00 m/s²；逐帧 `|Δa|` p50 2.74/p90 9.33/p99 18.54/max 32.40。
- 相位：static 9.80±1.12、straight 10.09±3.07、turn 10.21±3.42；>6MAD 样本 91/23707（0.38%），**无相位锁定的 100 级脉冲**。
- 结论（读数级）：真机振动水平不低（p99 Δ18.5 m/s²），但没有仿真那种「每个速度阶跃一帧 10g」的确定性形态。

## 5. 时序（输入 → 轨迹 → 协方差异常）

| 跑 | 转向起点 | 转向脉冲（距相位起） | 轨迹 0.15 m（局部/锚点） | 首持续内部异常 | cov_ba/grav 首持续 |
|---|---|---|---|---|---|
| run1 | 25.533 | **+3 ms** | +0.025 s（局部）/ +0.518 s（锚点） | grav0/grav2 26.143（+0.61 s） | cov_ba1 26.36（**+0.83 s**） |
| run2 | 25.683 | **+8 ms** | +0.088 s（局部） | ba_norm 26.351（+0.67 s） | cov_ba1 26.552（**+0.87 s**） |
| run3 | 25.500 | **+4 ms** | +0.061 s（局部；锚点口径受初始 z 偏 0.47 m 污染，见下） | bg2 25.652（+0.15 s） | cov_ba1 26.351（**+0.85 s**） |

排序（三跑一致）：**输入脉冲最先（距相位起 +3/+8/+4 ms）→ 轨迹偏差 → 协方差首持续异常（+0.8 s 量级）**；
协方差异常不早于输入脉冲，也不早于轨迹偏差。
注：机读 `ordering.first_015m_*` 为锚点口径（run3 受初始 z 瞬态污染），转向局部口径见 `turn_local_015`。

## 6. 候选排序（更新；只按读数，不写因果）

| 序 | 候选 | 支持读数 | 状态 |
|---|---|---|---|
| — | 陀螺尺度偏低 −3.2% | GYRO_FRAME §2 | **撤销**（投影伪差，新口径 +0.1~0.2%） |
| 1 | **相位切换速度阶跃脉冲**（单帧 ~10g、Δv=0.50 m/s，每跑 4 次） | §4.1 全表、§5 | 可重复；仿真保真度缺陷 |
| 2 | 偶发 100 Hz 接触振荡（run1 后段 ±11 m/s²） | §4.2 | 不可重复，监控 |
| 3 | 点云密度/时间字段契约（6.3k vs 20k；time 全零 vs timestamp） | T-47 §D2 | 保留；deskew 已排除 |
| 4 | 外参零+`est_en=false` vs 工厂外参+`est_en=true` | T-47 §S2 | 保留；算法线，须另行授权（步③） |
| — | 初始化 `G/|mean_acc|` 异常 | §3.2（0.9998） | 排除 |
| — | sim_adapter 中值+LPF 时滞 | S1（`--no-imu`） | 不适用 |
| — | deskew 缺失 | T-47 §3（四组读数） | 排除 |

## 7. 决策与待裁：单变量对照方案（不在本卡执行）

**判断**：未发现可重复的「IMU 传感器数据错误」；可重复的输入侧缺陷是**载体瞬时速度阶跃**，
使仿真 IMU 在每个相位切换出现单帧 ~10g 脉冲（真机无此形态）。下一步应以单变量对照验证其与
协方差异常/轨迹发散的关联，而不是调 LIO 参数。

**方案（待主理人批准；每臂 ≥3 跑）**：
- 变量：`lite3_planar_drive`（或 cmd 入口 relay）把瞬时 SetLinear/SetAngularVel 改为**加速度限幅斜坡**
  （建议 `a_max=1.0 m/s²`、`ω_max=1.0 rad/s²`，与实机加减速量级一致）；其余不变。
- 臂 A＝现状（run1/run2/run3 三跑已备）；臂 B＝限幅后三跑（新代际/新构建）。
- 读数：相位脉冲幅度/次数（目标 0）、Δv 与 GT 对齐、首协方差异常时间、A④/飞点/漂移、可重复性三跑。
- 风险：载体运动与 GT 轨迹改变（行为类指标需按新轨迹重基线）；若限幅后发散消失，才可把
  「速度阶跃」列为已证实输入缺陷；若不消失，转监控接触振荡与外参/估计开关（另授权）。
- 不改：LIO 算法参数、外参估计开关、任何判据/阈值、安装代际选择规则。

## 8. 复跑命令

```bash
# 一次 Stage A（提前探针 + state dump；每跑独立目录）
GEN=/opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/1c678d77…/
docker exec ros1-slam-sim bash -lc "NAV_INSTALL_PREFIX=${GEN}install \
  LIO_IMU_OUT=/opt/ros1-slam/<evidence>/runN \
  STATE_DUMP=/opt/ros1-slam/<evidence>/runN/state.jsonl \
  STATE_LAUNCH=/tmp/m2_mapping_state_runN.launch STATE_SMOKE=/tmp/m2_smoke_state_runN.sh \
  STATE_DIFF=/opt/ros1-slam/<evidence>/runN/temp_diff.txt \
  bash /opt/ros1-slam/scripts/verify/lio_stagea_imu_run.sh"
# 分析
python3 scripts/verify/lio_state_dump_analysis.py --dump <runN>/state.jsonl --run <runN> \
  --out <runN>/analysis --turn-start <stamp>
python3 scripts/verify/lio_stagea_imu_diff.py --run <runN> --out <runN>/imu_readings.json \
  --real-dir note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_lio_simreal
python3 scripts/verify/lio_gyro_frame_correct.py --sim-dir <run1_default> --sim-dir <run2_slow> \
  --out <evidence>/gyro_frame_readings.json
```

## 9. 边界

- 只属仿真域；无外部真值的真机侧不量化漂移；不写因果，不构成正式出口。
- Stage A 正式关闭条件不变：**A④<1% + LIO/GT 回环一致且连续三轮可重复 + M2 四工况复验通过**。
- R5-01 出口状态按本卡与 T-47/T-45 证据更新（矩阵 §8/§9），不因本页改变。
- 本卡未改 launch/yaml/sim_adapter/faster_lio/判据/安装代际；失败原件全保留。