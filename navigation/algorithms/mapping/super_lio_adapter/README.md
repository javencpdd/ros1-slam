# super_lio_adapter · Super-LIO 启动与契约适配

> 最新更新时间：2026-12-15 CST。T-20261215-02：算法本体在 `../super_lio/`，机器参数在
> `robots/bringup/config/mapping/super_lio.yaml`，仿真参数在
> `subprojects/simulation/ws/src/gazebo_sim/config/super_lio_sim.yaml`。
> T-20261215-09 起所有默认 estimator 入口统一 super_lio；faster_lio 仅保留显式对比入口。

## 参数（与 faster_lio_adapter 同契约）

| arg | 默认 | 作用 |
| --- | --- | --- |
| `config` | 必填 | 机器参数 yaml 全路径（本包不猜机器路径） |
| `use_sim_time` | `false` | 真机 false，Gazebo true |
| `liveness` | `true` | 发 `/robot/liveness/m1_slam`（仿真传 false） |
| `pcd_save` | `yaml` | 仅 `true` 时由适配层导出 PCD（`false`/`yaml` 不导出）；不驱动上游 `/lio/map/save_map`（恒 false） |
| `pcd_save_path` | `/tmp/super_lio_map.pcd` | 适配层导出目标；`true` 时 SIGINT/停机写二进制 PCD（x y z intensity），拒绝 `data/maps/` 正式面 |
| `pcd_voxel_size` | `0.0` | 导出前可选体素下采样（m；0=不降采样） |
| `name` | `super_lio_online` | super_lio 节点名 |
| `input_cloud` | `/rslidar_points` | 输入点云话题 |
| `relay_cloud` | `/rslidar_points_velo` | velodyne 布局输出；须与 config 的 `lio.ros.lidar_topic` 一致 |

## 输入接缝（`scripts/velodyne_relay.py`）

super_lio 的 `lidar_type=4`（VELO32）用 `velodyne_ros::Point` 按字段名读
x/y/z/intensity/time/ring。仿真 sim_adapter 的原云已是该 32 字节布局（time=帧内秒、
ring=i%32），relay 检测到后**原样透传**；真机 Mid-360 云缺 time/ring，relay 重建布局：

- `time`：输入有 float 秒 time 则透传；有 `offset_time`（纳秒）则 ×1e-9；都没有则 0
  （该帧不去畸变，行为如实记录）。
- `ring`：输入有 `ring` 用 `ring`，否则有 `line` 用 `line`，都没有则 0；uint16 截断。
- 帧名与时间戳原样保留。

机器/仿真 yaml 的 `lio.sensor.gravity_norm` 均设 9.81（上游默认 9.7946，经参数口覆盖，
未改源码）。

## 输出契约（`scripts/output_adapter.py`）

super_lio 原生：`/lio/odom`（`frame_id=world`，IMU 系位姿，lidar 频率）、
`/lio/cloud_world`（`frame_id=world`，当前帧去畸变云按该位姿变换到 world）。
适配后：

| 输出 | 语义 |
| --- | --- |
| `/Odometry` | `header.frame_id=camera_init`、`child_frame_id=body`；**在首条 /lio/odom 锁定 T0=(R0,p0)，输出 T0^-1·T(t)**，使 camera_init＝首帧 body 系（raw），与 faster_lio 同义（super_lio 的 world 是重力对齐水平系，不能只换帧名） |
| `/cloud_registered` | `/lio/cloud_world` 按同一 T0^-1 变换到 camera_init（首条 odom 前的点云丢弃） |
| TF `camera_init→body` | 随每条 `/Odometry` 广播，位姿同上（首帧为单位位姿） |

与 faster_lio 的已知语义差：
- super_lio 的 odom 是 IMU 系（body），经 T0^-1 重基后与 faster_lio camera_init 同义；
  两者都不做 lidar 系再变换。若下游要 lidar 系点云，需按 `lio.extrinsic.lidar_imu` 另变换，
  本包不隐式做。
- super_lio 的 `save_map` 路径由编译期 `ROOT`（源码视图）拼接，机器上不可控；本包启动面强制
  `/lio/map/save_map=false`。`pcd_save=true` 时由 `output_adapter.py` 项目侧累积并导出二进制 PCD
  到 `pcd_save_path`（Console `mapping_save` 写入 `data/console/saved_maps/mapping_save.pcd`
  并由 agent 归档；不写受管 `data/maps/` 面）；不依赖上游 `save_map` 编译期路径。

## 选择入口

`m1_mapping.launch`、`m2_mapping.launch`、`lio_sim.launch`、`scan_nav_sim.launch` 与真机
`lio_mapping.launch`/`mode_mapping.launch` 均以 `super_lio` 为默认（显式 `estimator:=faster_lio`
可退回 faster_lio 对比入口，非默认）。真机/ARM 实载仍 NOT_RUN，不宣称已验证。
