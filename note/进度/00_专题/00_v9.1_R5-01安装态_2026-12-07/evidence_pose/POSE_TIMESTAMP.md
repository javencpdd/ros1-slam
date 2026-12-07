# LIO pose 轨迹与时戳量化（方案 4，2026-12-08）

- 任务：`T-20261208-08`；数据：`evidence_flypoint_raw/run1`（295 云帧、294 对齐 LIO 样本，
  代际 `ee805c11…`，A④ 0.0768、RTF 0.453）。
- 只做量化，不写 PASS/FAIL；未改 LIO 参数、生产代码、阈值或外参。

## 1. pose 偏离读数（`pose_summary.json`、`pose_alignment.csv`）

- 对齐窗：sim 14.977–44.280 s；GT 50 Hz、LIO 10 Hz。
- 相对轨迹误差（LIO−GT，起点对齐）：

| 阈值 | 首次达到 | 相位 | 持续达到 | 方向（dx,dy,dz） |
| --- | --- | --- | --- | --- |
| 0.15 m | **15.977 s** | out | 15.977 s | (-0.041, +0.029, **+0.161**) |
| 0.50 m | 18.374 s | out | 18.374 s | (-0.077, +0.007, **+0.502**) |
| 1.00 m | 22.374 s | out | 22.374 s | (-0.212, +0.002, **+0.993**) |
| 5.00 m | 33.473 s | back | 33.473 s | (+4.143, +1.160, +2.680) |

- 15.98 s 起误差开始持续，**以竖直 dz 为主**（0.15 m 读数的 95% 是 z）；到 33.5 s
  的 5 m 档转为 x/y 主导（方位 15.6°）。
- 末端误差 **173.925 m**；首超后 262 次增、21 次减，**非单调**；最大单步跳变
  3.379 m（44.28 s，post）。
- 轨迹图：`pose_trajectory.svg`（蓝 GT/红 LIO，标首超点）。

## 2. 时戳域（`time_domain.json`）

- `/clock` 1 ms；`/livox/imu` 5 ms（200 Hz）；`/rslidar_points` 100.5 ms（10 Hz）。
- 三者均为 **仿真时域**（采样时 clock≈2.5 s，wall≈1.796e9 s），无 wall 时间戳泄漏。
- IMU−clock 中位 **-0.001 s**、最大 0.001 s；扫描−clock 中位 **-0.146 s**、
  最大 0.169 s（约 1.5 个扫描周期，固定接收滞后）。
- `time_sync_en: true` 的自同步触发门是 |Δt|>1 s；本样本 0.146 s **不触发**
  自同步。因此不是“域错配”，但存在固定扫描滞后；本批只量化，不据此归因。
- 早期交叉核对：`poses.jsonl` 的 GT/LIO stamp 均为 sim 域；双录云
  `raw_stamp` 与 `cloud stamp` 差值 0.0。

## 3. 对前批 B 判读的更正

- 前批用 raw 传感器系 `|z|>10` 计数得 `raw_fly=0`，据此判
  `B_registration_only`。该判读**不成立**：`|z|>10` 在传感器系由坐标系姿态决定，
  恒为 0 不能证明输入无野值。
- 本批不以 raw 计数作证据；以 LIO/GT pose 轨迹为准则。前批 README 保留原文，
  在此登记更正；输入野值问题仍未证，后续若做需先把 raw 经 TF 变换到 map 系。

## 4. 文件

- `pose_summary.json`、`pose_alignment.csv`、`pose_trajectory.svg`、`pose_stdout.txt`。
- `time_domain.json`、`time_domain_stdout.txt`。
- 数据源：`evidence_flypoint_raw/run1/poses.jsonl`、`frames.jsonl`。