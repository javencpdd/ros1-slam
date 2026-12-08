# 仿真-真机 LIO 输入契约差分（T-20261208-47，纯离线）

- 卡：`.ai/tasks/T-20261208-47.md`｜负责人 `qoder`｜generation=1
- 性质：**只列差异与读数、只给候选排序；不写因果结论，不重跑仿真，不改任何配置/判据/代际。**
- 数据：仿真 `../evidence_lio_turn/run1_default/`、`run2_slow/`（2d8b2700 代际采集，帧 `rslidar`）；
  真机 bag 仓外 `/home/jack/ros1-slam-archive/real_bag_turn_2026-12-08/lite3_turn_20261208.bag`
  （sha256 `9706535e74ef4edaa131d271c3aef86d65bd2115002f7c3d9095db65feeb1bd8`，118.6 s，1184 云帧/23707 IMU/1100 odom）。
- 读数 JSON：`readings.json`（R1–R20 编号）；本页表格均引用该编号。

## 0. 方法与自检

- 脚本：
  - `scripts/verify/lio_real_bag_extract.py`：容器内 `rosbag` 只读抽取真机 IMU/点云/odom；
  - `scripts/verify/lio_simreal_diff.py`：D1–D5 差分 + 静态契约读数（S1–S4）+ `--selftest`。
- 自检（`--selftest` 全过）：平滑旋转 D3 p90 **0.348°**；注入 50 ms 时滞后 p90 **1.489°**（>3×）；
  `world_gyro_w` 正控（已知 0.7 rad/s 绕 z）回 **[0, 0, 0.7]**。
- 防假阳性：全部用逐帧差分（`np.diff(..., axis=0)`）；轨迹比较只用增量/速率，不比较绝对 XY；
  仿真 `imu.jsonl` 不含加速度（见 D1 注）。
- 时钟：仿真时间戳与真机 bag 均为各自域；所有速率/时差都在同侧内部计算，不跨侧做绝对对齐。

## 1. D1–D5 读数（R1–R16）

| 项 | 仿真 run1_default | 仿真 run2_slow | 真机 | 编号 |
|---|---|---|---|---|
| D1 加速度模长 | 重构 \|a\| 均值 **9.834**、σ 0.277（转向 9.842/0.320）m/s² | 9.830/0.251（转向 9.826/0.227）m/s² | 均值 **1.0279**、σ 0.3085（转向 1.0308/0.3308）**g**；min 0.053 / max 3.67 | R1/R6/R11 |
| D2 点云 | 252 帧，均值 **6293** 点，`time` float32 字段在但 **nonzero=0**，step 32 | 348 帧，**6270** 点，`time` 全零 | 1184 帧，均值 **19976** 点；字段 x,y,z,intensity,tag,line,**timestamp(float64)**，**无 time**；timestamp 跨度中位 **0.10003 s**，step 26 | R2/R7/R12 |
| D3 陀螺-重力一致性 | 中位 0.863°、p90 0.878°（**退化**，见下） | 0.418°/0.441°（退化） | raw 16.8°/34.2°；odom 去平移 17.9°/35.1°（**受平移加速度污染**） | R3/R8/R13/R14 |
| D4 陀螺尺度/时滞 | turn 内陀螺 z 均值 **0.5633** vs GT **0.5821**（比值 **0.9676**，原生采样 0.5636 ⇒ −3.2%）；p10–p90 0.019 vs 0.0035；零滞后相关 −0.046；**时滞不可辨识（INVALID）** | 脚本 50 Hz 重采样口径 0.2656 vs 0.2823（0.9407）；**原生长口径 0.2733 vs 0.2823 ⇒ −3.2%**（−5.9% 为 50 Hz 栅格混叠，不作物理解释；L1 O1）；相关 0.145；时滞 INVALID | N/A（bag 无外部真值；Livox 原始 IMU 无合成滤波链） | R4/R9/R15 |
| D5 转向形态 | 原地纯 yaw：5.315 s，wz 命令均值 0.5975，vx=0；pitch/roll≈0；yaw 0.53→176.78° | 原地：11.034 s，wz 0.2994，vx=0；pitch/roll≈0；yaw 0.27→178.26° | 移动转：窗口 19.699 s、路径 **7.928 m**、速度中位 **0.446**/p90 0.521/max 0.645 m/s；yaw 峰值 **−1.144 rad/s**；roll −3.33..1.65°、pitch −0.99..**9.14°**；陀螺 z 均值 −0.2064、\|ω\|max 1.36 | R5/R10/R16 |

D1 注：仿真 `imu.jsonl` 只采集 gyro/q/rpy，**不含加速度**；表内仿真值为按 `sim_adapter` 同式
（`G_VEC=-9.81`、5 点 SG 二阶差分、`R^T(a−g)`）从 `gt.jsonl` 重构的参考值。活动 `/livox/imu`
来自 Gazebo IMU 插件（S1），其标准语义亦为 m/s²。

D3 注（两侧都只作参考，不进候选排序）：
- 仿真转向为**纯 yaw 且 pitch/roll≈0**（R5/R10）⇒ 重力方向不随 yaw 变化，该指标对 yaw **退化**；
  0.86°/0.42° 主要来自插值/数值，不是有效判据。
- 真机转向窗内为移动转（R16），加速度含平移项；odom 10 Hz 二阶差分去平移后未改善（17.9° vs 16.8°），
  不能作为有效校正。

## 2. 静态契约读数（S1–S4，R17–R20）

| 项 | 读数 | 来源 |
|---|---|---|
| S1 sim_adapter | 以 **`--no-imu`** 运行（不发布 IMU）；捕获 `/livox/imu` 帧名 `rslidar` ⇒ IMU 由 **Gazebo IMU 插件**发布 | `m2_gazebo.launch:46`、`imu.jsonl` |
| S2 外参/估计开关 | 仿真：`sim_extrinsic_zero=true`（T=0、R=I）且 `extrinsic_est_en=false`；生产 yaml：`extrinsic_T=[-0.011,-0.02329,0.04412]`、R=I、`extrinsic_est_en=true` | `m2_mapping.launch:21-25`、`faster_lio_outdoor.yaml:22-24` |
| S3 速率 | 仿真 IMU **200.03 Hz**、云 **8.51 Hz**；真机 IMU **199.88 Hz**、云 **9.98 Hz** | 两侧计数/时长 |
| S4 帧名 | 仿真 IMU/云均 `rslidar`；真机 IMU `livox_frame`、云 `rslidar` | 两侧数据 |

## 3. deskew 不是判别量（两侧读数）

| 侧 | 读数 |
|---|---|
| 仿真·本两跑（无 deskew） | `time` 字段存在但 **time_nonzero=0**（R2/R7）；同代际转向发散见 T-20/B0（`run2_slow` 锚点 15° 末端 618.1 m、`lio_loop` 175.557 m） |
| 仿真·T-33（有 deskew） | 代际 `f54652f5…`，C16 消费逐点 time（290–297/290–297 帧非零），三跑 A④ **0.1182/0.1398/0.1515 FAIL**、`lio_loop` 113.2/148.7/199.7 m |
| 真机·无 deskew | 云无 `time` 字段（R12），点级 `timestamp` 绝对纳秒；回放轨迹逐帧平滑：mean 0.0361/0.0372 m、max 0.0680/0.0677 m；转向段 mean 0.0415/0.0175、max 0.0618/0.0609 m（仓外 `00_真机录包LIO转向_2026-12-08/REPLAY_2026-12-08.md`） |

⇒ 有 deskew（T-33）与无 deskew（T-20/B0）的仿真都发散；真机无 deskew 且平滑。deskew 不能区分两侧。

## 4. 候选排序（只按差异读数与转向窗作用排序；不写因果）

| 序 | 候选 | 支持读数 | 说明（读数级） |
|---|---|---|---|
| 1 | 陀螺尺度偏低（转向窗 −3.2% / −5.9%） | R4、R9 | 仿真 IMU 陀螺 z 均值持续低于 GT 同窗真值；连续作用于整个转向；时滞不可辨识（INVALID），本项只报尺度 |
| 2 | 加速度计量级/单位与噪声 | R1、R6、R11 | 仿真 ≈9.83 m/s² vs 真机 ≈1.03 g（单位差 9.55×）；转向窗 σ：0.32 m/s²（0.033 g）vs 0.33 g（噪声差 ~10×） |
| 3 | 转向激励形态不同 | R5、R10、R16 | 仿真=原地纯 yaw、零倾角、ω 0.60/0.30；真机=移动转（0.45 m/s、路径 7.9 m）、峰值 1.14 rad/s、pitch 9.1°/roll 3.3°；仿真从未覆盖该工况（B0-3 仅原地降速） |
| 4 | 外参与在线外参估计开关 | R18 | 仿真 T=0/R=I 且 est_en=false；真机工厂 T（4.4 cm 量级）+ est_en=true；属**算法线开关**（步③授权范围），此处仅登记 |
| 5 | 点云密度与时间字段契约 | R2/R7/R12 | 6.3k vs 20k 点/帧；仿真 `time` 两跑全零；真机无 `time`、`timestamp` 为 float64 绝对纳秒（跨度 100.03 ms）；deskew 判别见 §3（排除） |
| — | sim_adapter 中值+LPF 时滞（交接 §3 假设） | R17 | **不适用**：`--no-imu`，活动 IMU 为 Gazebo 插件；该滤波链不在输入路径 |
| — | D3 陀螺-重力一致性 | R3/R8/R13/R14 | **两侧均不作判据**：仿真退化（纯 yaw/零倾角）；真机受平移加速度污染 |

## 5. 复跑命令

```bash
# 1) 真机 bag 只读抽取（容器内；bag 已在仓外）
docker cp /home/jack/ros1-slam-archive/real_bag_turn_2026-12-08/lite3_turn_20261208.bag \
  ros1-slam-sim:/tmp/lio_simreal/
docker exec ros1-slam-sim bash -lc 'source /opt/ros/noetic/setup.bash; \
  python3 /opt/ros1-slam/scripts/verify/lio_real_bag_extract.py \
    --bag /tmp/lio_simreal/lite3_turn_20261208.bag \
    --out /opt/ros1-slam/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_lio_simreal'

# 2) 差分与自检（宿主，numpy 即可）
python3 scripts/verify/lio_simreal_diff.py --selftest
python3 scripts/verify/lio_simreal_diff.py \
  --sim-dir note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_lio_turn/run1_default \
  --sim-dir note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_lio_turn/run2_slow \
  --real-dir note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_lio_simreal \
  --out note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_lio_simreal/readings.json
```

## 6. 边界

- 真机 bag 无外部真值：真机侧只有内部一致性/形态读数，不量化漂移；`REPLAY` 的相关 0.9942 只证回放忠实。
- 本卡不重跑仿真、不改 launch/yaml/sim_adapter/faster_lio/判据/安装代际；不调参、不真机实载。
- 候选表是**读数排序**，不是因果结论，也不构成正式出口；后续修哪一层由主理人裁定。