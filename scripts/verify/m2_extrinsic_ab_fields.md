# `m2_extrinsic_ab` 字段定义

对同一份 `m2_est_chain_probe` 原始留档做离线复算，只回答一件事：把 LIO 的
`body` 口径换成生产/仿真两个标定 profile 后，位姿与 GT 的差里哪一部分是固定
标定常量、哪一部分不是。脚本不接运动链，不修改任何判据。

## 输入

- `--probe`：探针主 JSON。必须含 `tf_chain["map->camera_init"]` 的 `xyz` 与
  `rpy_deg`（现场 T1），以及 `raw_readings.path` 所在原始 JSONL 的旁证。
- `--raw`：探针 raw JSONL。只用 `kind=odom` 的 `pos/quat`、`kind=gt` 的
  `pos`、`kind=pair` 的 `est/gt/odom` 三时间戳。
- `--extrinsics`：v1 单源外参文件（`schema_version: 1`）。A 组取文件里的
  `body_from_sensor`；B 组取 `body_from_sensor=identity`（仿真 profile 的
  `extrinsic_est_en=false` 语义），两组的 `base_from_sensor` 相同。

## 复算

对每个 `pair`：

```
O      = pose_to_matrix(odom.pos, odom.quat)     # body 在 camera_init
T1     = matrix_from_xyz_rpy_deg(tf_chain["map->camera_init"])
T2_p   = body_to_base_from_pair(base, body_prod) # 生产
T2_s   = body_to_base_from_pair(base, identity)  # 仿真零 body
est_p  = T1 ∘ O ∘ T2_p
est_s  = T1 ∘ O ∘ T2_s
```

`T1` 保留现场全姿态（含 pitch），不做重力对齐；`O` 是原始 Odom 四元数，
不做平滑。GT 只参与误差统计，不进入任何一侧位姿。

## 输出

- `profiles.*.t2_body_to_base_xyz/rpy`：两组实际使用的 T2 派生值，用于核对
  与 TF/状态面同源。
- `per_profile_error.{production,sim_zero_body}.{dx,dy,dz,dxy,norm}`：各轴
  误差的 `n/mean/std/min/max`；总体 `std` 是 LIO 漂移与标定误差在该轮内的
  混合，不能单独当作标定精度。
- `paired_delta_first_minus_second.axes.*`：同帧 `est_prod - est_sim`。两组
  共用同一 `T1/O/GT`，所以差值的均值是标定常量在 map 系的投影，`std` 只来自
  帧间姿态变化（静止轮次应接近 0）。
- `invariant_against_first_profile`：把 A 组复算位姿与探针实测 EST 比对，
  残差超过 `1e-3 m` 判 FAIL；用于证明复算用的是同一条链、不是另起一套。
- `verdict`：`PASS`＝有一致配对且 A 组复算与实测 EST 一致；`FAIL`＝复算与
  实测不一致；`INVALID`＝没有可用配对或原始 est 行。

## 限制

静止轮次只能隔离**标定常量**；不能据此断言移动工况的定位精度、长期漂移或
地图质量。后者仍需移动轨迹与覆盖证据，另立判据。
