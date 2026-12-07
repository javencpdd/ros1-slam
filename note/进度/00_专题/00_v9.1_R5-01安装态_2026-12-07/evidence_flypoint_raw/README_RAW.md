# LIO raw/cloud 双录分叉（方案 1 扩展，2026-12-08）

- 任务：`T-20261208-06`；安装代际 `ee805c11…`；场景 `m1_world`。
- 目的：同代际同场景同时录 `/rslidar_points` 与 `/cloud_registered`，判定
  `|z|>10 m` 野值是否在传感器输入已存在。
- 唯一新增变量：录制器新增一个原始点云订阅；LIO/插件/CSV/外参/阈值均未改。

## 1. 本次运行

- Stage A：rc=1，A0–A③ PASS；**A④ 0.0768**（≥1%）；RTF 0.453、
  点云 10.0 Hz、IMU 200 Hz、GT drift 0.488；`lio_loop=40.363`。
- 录制：295 帧，原始帧与配准帧全部匹配（`raw_missing_frames=0`）。
- 退净：零残留、四端口零新增监听（`run1_console.out`）。

## 2. 双录读数（`attribution.json`）

| 层 | 总点 | |z|>10 飞点 | 飞点率 |
| --- | --- | --- | --- |
| `/rslidar_points`（输入） | 1,857,224 | **0** | **0.0** |
| `/cloud_registered`（配准后） | 135,011 | 35,617 | 0.2638 |

| 相位 | 输入飞点率 | 配准后飞点率 |
| --- | --- | --- |
| out | 0.0% | 0.08% |
| turn | 0.0% | 0.13% |
| back | 0.0% | 6.81% |
| post | 0.0% | 98.91% |

- `input_branch = **B_registration_only**`：输入 1.86 M 点无一个 `|z|>10`；
  飞点只在 `/cloud_registered` 出现，且仍是 back 末段/post 集中。
- 结论：野值不是雷达输入/插件/CSV 产生，而是**配准/位姿链之后**产生；
  “输入点云成片野值”假设不成立。

## 3. 边界

- 原始帧为传感器坐标系，未做 world 变换；只按同一 `|z|>10` 计数。
  原始帧每帧约 6.3k 点、配准后约 460 点，绝对率不可互算；分叉依据是
  **输入飞点为 0**，不是两率相等。
- 本批不改生产代码、LIO 参数、插件、CSV、外参或判据；不写 PASS/真机许可。
- 下一步候选：方案 4（位姿/时戳断言）或转入 LIO 内部状态诊断，待裁定。

## 4. 文件

- `run1/`：`frames.jsonl`（raw/cloud 匹配字段）、`fly/*.npy`、`raw_fly/`（本跑空）、
  `poses.jsonl`、`cmd.jsonl`、`tf_static.json`、`meta.json`。
- `raw_run1/`：Gazebo/LIO 原始日志。
- `run1_console.out`、`attribution.json`、`attribution_stdout.txt`。

## 5. 更正（2026-12-08，T-20261208-08）

- 本文 §2 的 `B_registration_only` **撤回**：raw 的 `|z|>10` 是在传感器系计数，
  恒为 0 由坐标系姿态决定，不能证明输入无野值。
- 输入野值问题仍未证；若续查，须先把 raw 经 TF 变换到 map 系再判。
- pose 轨迹量化见 `evidence_pose/POSE_TIMESTAMP.md`（0.15 m 偏离始于 15.977 s、
  以 dz 为主）。