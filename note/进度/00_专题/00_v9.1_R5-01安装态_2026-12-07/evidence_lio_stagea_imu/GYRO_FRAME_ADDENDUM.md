# T-47 陀螺比较订正：rslidar→base_link 坐标口径（T-20261208-48）

> 纯离线；复用 `../evidence_lio_turn/run1_default、run2_slow` 原始记录；不改任何配置。
> T-47 报告（`../evidence_lio_simreal/README.md`）原样保留作追溯；本页并列给出旧/新口径。
> 读数文件：`gyro_frame_readings.json`；脚本：`scripts/verify/lio_gyro_frame_correct.py`（含 `--selftest`）。

## 1. 运行时变换方向（两条独立证据 + 已知旋转验证）

| 证据 | 读数 |
|---|---|
| URDF 固定关节 | `base_to_rslidar`：`xyz="0 0 ${lidar_z}"`、`rpy="0 ${radians(lidar_pitch_deg)} 0"`，`lidar_pitch_deg=15` ⇒ **R_base←rslidar = Ry(+15°)**（`lite3_planar.urdf.xacro:21,59-62`） |
| IMU 安装 | `sensor imu` 挂 `rslidar`，`xyzOffset/rpyOffset` 全零，`frameName=rslidar`、`/livox/imu`、200 Hz（同文件 123–136） |
| 数据复核 q_mount | `q_base←rslidar = conj(q_gt) ⊗ q_imu` 均值：run1 **15.00°**（轴 Y，n=5918）、run2 **14.98°**（n=7042）——与 URDF 差 0.00/−0.02° |
| 数据复核陀螺 | 转向窗发布陀螺 `x/z = −0.2672`（run1）≈ **−tan15° = −0.2679**：纯 base-yaw 在 rslidar 系的投影特征 |
| 已知旋转正反控（selftest） | 正确方向 `Ry(+15°)·(Ry(−15°)·[0,0,0.6]) = [0,0,0.6]`；**反方向误差 30.000°**；四元数角度/轴正控 15.000°/Y |

结论（读数级）：`/livox/imu` 的角速度在 **rslidar 帧**；T-47 直接用其 z 分量对 GT（base_link 体轴）比较，
少乘 `cos15°`，必然出现约 −3.4% 的投影差。

## 2. 新旧口径并列（按原生时间戳积分；GT yaw 在窗边界插值）

| 跑 | 窗（s） | GT Δyaw | 旧口径（rslidar z） | 新口径（Ry(+15°)→base z） | 内部窗新口径（去两端 0.5 s） |
|---|---|---|---|---|---|
| run1_default | 28.229–33.545 | 177.30° | **−3.280%** | **+0.114%** | +0.152% |
| run2_slow | 25.014–36.048 | 178.44° | **−3.264%** | **+0.144%** | +0.201% |

- 新口径 base 系横向残余：run1 `mean ωx=0.0004 rad/s`、`ωy=−0.0002`；run2 `ωx≈0.00005`、`ωy≈0.00017` ⇒ 方向正确。
- **残差 ≈ +0.1%~+0.2%**（内部窗 +0.15%/+0.20%），与“坐标口径订正后近零”的预期一致；
  剩余量级属边界插值/噪声（发布端 gaussianNoise 0.01），不构成可重复的输入错误读数。
- T-47 的 −3.2%（及 run2 重采样口径 −5.9%）是**坐标投影伪差**，不是陀螺尺度差。

## 3. 对候选排序的影响（T-47 → 本卡）

- 删除 T-47 候选①“陀螺尺度偏低 −3.2%”（订正为投影伪差，新口径 +0.1~0.2%）；
- 其余候选保持：②加速度单位/噪声 → ①转向形态 → ③外参/est_en（算法线）→ ④点云契约；
  deskew 仍排除；sim_adapter 滤波假设仍不适用。

## 4. 边界

- 只属仿真域；未改 launch/yaml/sim_adapter/faster_lio/判据/代际；未动 T-47 原报告。
- 本页只给读数与口径订正，不写因果；加速度补测见同目录后续证据（`README.md`）。