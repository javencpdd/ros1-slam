# super_lio_adapter 建立与 super_lio 可用化（T-20261215-02，2026-12-15）

> 总说明书 §4。本卡只做 super_lio 的启动适配与契约输出；默认 estimator 仍 faster_lio，
> 不切默认、不真机实载、不改算法逻辑（无新补丁）。

## 0. 结论

- 新包 `navigation/algorithms/mapping/super_lio_adapter/`：package.xml/CMakeLists（安装
  launch 与两个 Python 节点）/README/launch；参数契约与 faster_lio_adapter 一致
  （config/use_sim_time/liveness/pcd_save/name，另 input_cloud/relay_cloud）。
- 机器/仿真 yaml 落位；`lidar_type=4`、`gravity_norm=9.81`、`save_map=false`；
  机器 `lidar_imu` 与 `robot_extrinsics.json` 生产 Profile 对齐（仿真全零），JSON 仍唯一真源。
- 仿真实跑（`m2_mapping estimator:=super_lio`，round4＝重基版）：**/Odometry 8.403 Hz**、
  **/cloud_registered 507 点 frame=camera_init**、**TF camera_init→body 起点近单位位姿**、
  参数 `/lio/ros/lidar_topic=/rslidar_points_velo`、`lidar_type=4`、`gravity_norm=9.81`、
  `save_map=false`；节点含 super_lio_online/super_lio_output/velodyne_relay。
- liveness 独立跑：`/lite3/liveness/m1_slam` **1.001 Hz**（旧名，T-04 统一改），停后仅 /rosout。
- 默认不变：`m2_mapping`/`lio_sim` 不加 estimator 时仍是 `/faster_lio_online`。
- 构建：x86_sim 全量 `-j4 --install` **rc=0**（544 targets/0 error）；plan lite3 33/x86 46。

## 1. 验收表

| 判据 | 读数 |
| --- | --- |
| adapter 骨架与参数契约同 faster_lio_adapter | 6 件齐；launch args 同契＋input_cloud/relay_cloud；`--nodes` 4 节点（liveness true）/3（false） |
| 机器/仿真 yaml 落位、外参单源 | `bringup/config/mapping/super_lio.yaml`、`gazebo_sim/config/super_lio_sim.yaml`；lidar_imu 对齐 JSON；无第二真源 |
| 输入接缝实跑 | relay 消费 /rslidar_points→/rslidar_points_velo（仿真透传）；lidar_type=4/gravity 9.81 已 dump；时间戳来自 sim（帧内秒） |
| 输出契约 | /Odometry camera_init→body、/cloud_registered、TF 三项实跑读数见 §0；语义差 README 写明 |
| liveness | true→/lite3/liveness/m1_slam 1.001 Hz；仿真默认 false；profiles 两 target＋registry 登记完成 |
| estimator:=super_lio 实跑 | 见 §0 读数；默认仍 faster_lio（静态 nodes） |
| 上游改动 | 无（super_lio/PROVENANCE §2 不变）；旧证据零回改；04 追加；只 commit |

## 2. 语义与边界（必须同时引用）

- `/Odometry` 位姿 = 首条 /lio/odom 锁定 T0=(R0,p0) 后的 **T0^-1·T**；TF 与点云同变换，
  使 camera_init＝首帧 body 系（raw），与 faster_lio 同义；不是"只换帧名"。
  `/cloud_registered` 是把 world 系点云按 T0^-1 变换后的结果（首条 odom 前的云丢弃）。
  若下游要 lidar 系点云，需按 `lio.extrinsic.lidar_imu` 另变换。
- super_lio `save_map` 路径由编译期 ROOT（源码视图）拼接，机器不可控 → 两 yaml 均 `save_map:false`，
  建图存盘仍走 faster_lio；本卡不宣称 super_lio 可出图。
- 未切默认 estimator、未真机/ARM 实载、未做性能判据；仿真通过不等于真机许可。
- registry 新增 `manifest_odometry_super_lio.json`（id `v8.odometry.super_lio`，T-04 再改名）；
  registry 套件 3F+1E→**2F+1E**（新增 manifest 修复计数项，无新增红）。

## 2.0 L1 F1 订正（审 db3dd8b4 后）

- F1：super_lio 的 world 是重力对齐水平系，原适配只换帧名，与 faster_lio 首帧 body 系
  （camera_init raw）不等价；m2 锚点会双重倾斜。
- 订正：`output_adapter.py` 在首条 /lio/odom 锁定 T0，输出 T0^-1·T 与同变换后的点云
  （`rebase_first_frame` 默认 true）；yaml 保持上游默认 `kf_align_gravity=true`。
- 复核：round4/round5 实跑（round5 为最终：twist 同旋转、点云向量化）**/Odometry 10.239 Hz**、
  TF 起点近单位（quat [-0.004,-0.005,-0.001,1.000]）、cloud 496 点 camera_init；README 语义改写。
  另修安装脚本可执行位与 `python3-numpy` 依赖声明。

## 2.1 披露

- 新镜像未重建：`ros1-slam:noetic-sim`（a1a86ddd199a）内不含 super_lio_adapter；本卡实跑用
  `--install` 临时工作区（/home/sl02_ws）。镜像重建留给 T-03/04 或另卡。
- `liveness` 话题仍是旧名 `/lite3/liveness/m1_slam`（T-04 统一改 `/robot/...`）。
- registry 新增一条新 id（v8.odometry.super_lio），既有 id 未动；T-04 再改名。

## 3. 证据

`static_launch.txt`（adapter 节点/参数/覆盖）、`sim_smoke.txt`（首轮，含 6.579Hz 读数）、
`sim_smoke2/3`（F1 订正过程中的对照跑，非最终读数）、`sim_smoke4/5.txt`（重基后最终，round5 为定稿）、
`liveness_defaults.txt`（liveness 与默认 estimator）、`x86_build.log`/`x86_build.rc`。
