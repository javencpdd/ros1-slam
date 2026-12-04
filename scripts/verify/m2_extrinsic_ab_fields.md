# `m2_extrinsic_ab` 字段定义

对同一份 `m2_est_chain_probe` 原始留档做离线复算，只回答一件事：把 LIO 的
`body` 口径换成生产/仿真两个标定 profile 后，位姿与 GT 的差里哪一部分是固定
标定常量、哪一部分不是。脚本不接运动链，不修改任何判据。

## 输入

- `--probe`：探针主 JSON。必须含 `tf_chain["map->camera_init"]` 的 `xyz` 与
  `rpy_deg`（现场 T1）；`raw_readings` 只作证据旁证，不参与定位复算。
- `--raw`：探针 raw JSONL。只用 `kind=odom` 的 `pos/quat`、`kind=gt` 的
  `pos`、`kind=pair` 的 `est/gt/odom` 三时间戳。
- `--extrinsics`：schema v2 单源多 Profile 文件。脚本用 `navigation_localization.extrinsics`
  的 `parse`/`select`/`body_to_base` 选择并派生，不自行重算外参。
- 选择面：`--robot-model`（默认 `lite3`）、`--sensor-set`（`mid360`）、
  `--estimator-mode`（`faster_lio`）、`--production-robot-id`（`lite3`）、
  `--simulation-robot-id`（`generic_sim`）。生产组固定
  `execution_mode=real_robot/extrinsic_est_en=true`，仿真组固定
  `execution_mode=simulation/extrinsic_est_en=false`；任一组选不中即报错退出，
  不会回退到其它 profile。
- `--est-profile`（`production`｜`sim_zero_body`，默认 `production`）：实测 EST
  的不变式比对对象。跑生产链留档用默认值；跑仿真 Profile 链留档必须显式传
  `sim_zero_body`，否则会把"链已切到仿真外参"误报成复算不一致。

## 复算

对每个 `pair`：

```
O       = pose_to_matrix(odom.pos, odom.quat)      # body 在 camera_init
T1      = matrix_from_xyz_rpy_deg(tf_chain["map->camera_init"])
T2_p    = body_to_base(select(real_robot, lite3, mid360, faster_lio, est_en=true))
T2_s    = body_to_base(select(simulation, lite3, mid360, faster_lio, est_en=false))
est_p   = T1 ∘ O ∘ T2_p
est_s   = T1 ∘ O ∘ T2_s
```

`T1` 保留现场全姿态（含 pitch），不做重力对齐；`O` 是原始 Odom 四元数，
不做平滑。GT 只参与误差统计，不进入任何一侧位姿。仿真 profile 的
`body_from_sensor=identity` 只表示 body 与雷达同点，不表示 T2 是单位变换：
基座仍由 `base_from_sensor` 对 `body_from_sensor` 求逆派生。

## 输出

- `profiles.<name>.calibration_id` / `estimator.mode` / `estimator.extrinsic_est_en`
  / `t2_status`：实际选中的 Profile 身份，用于核对与装配注入值同源。
- `profiles.*.t2_body_to_base_xyz/rpy`：两组实际使用的 T2 派生值，用于核对
  与 TF/状态面同源。
- `per_profile_error.{production,sim_zero_body}.{dx,dy,dz,dxy,norm}`：各轴
  误差的 `n/mean/std/min/max`；总体 `std` 是 LIO 漂移与标定误差在该轮内的
  混合，不能单独当作标定精度。
- `paired_delta_first_minus_second.axes.*`：同帧 `est_prod - est_sim`。两组
  共用同一 `T1/O/GT`，所以差值的均值是标定常量在 map 系的投影，`std` 只来自
  帧间姿态变化（静止轮次应接近 0）。
- `invariant_against_first_profile`：把 `--est-profile` 指定组的复算位姿与探针实测
  EST 比对，残差超过 `1e-3 m` 判 FAIL；用于证明复算用的是同一条链、不是另起一套。
  `profile` 字段记录本次比对的是哪一组。
- `verdict`：`PASS`＝有一致配对且指定组复算与实测 EST 一致；`FAIL`＝复算与
  实测不一致；`INVALID`＝没有可用配对、原始 est 行或 profile 选择失败。

## 限制

静止轮次只能隔离**标定常量**；不能据此断言移动工况的定位精度、长期漂移或
地图质量。后者仍需移动轨迹与覆盖证据，另立判据。
