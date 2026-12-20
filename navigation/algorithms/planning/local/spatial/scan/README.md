# scan · SCAN 装配与到达观测

> 最新更新时间：2026-12-21 CST。现行规划见仓库[计划书 v9.1](../../../../../../note/计划书v9.1/README.md)，能力状态见[进度入口](../../../../../../note/进度/README.md)。

本包提供 SCAN 上游五包的自有 launch、参数外化、消息适配与验证入口；
上游五包已内迁至 `navigation/algorithms/planning/local/spatial/scan_planner/` 并保持 49 件基线，
当前包无算法编译目标。

## 上游来源

- 上游项目：SCAN-Planner <https://github.com/wuyi2121/SCAN-Planner>
- 本仓上游核心：`navigation/algorithms/planning/local/spatial/scan_planner/`（T-20261217-05 自
  `external://third_party/navigation/vendored/30_3rd/` 整体内迁；各包 `PROVENANCE.md` 登记）的
  `plan_manage`（ROS 包名 `scan_planner`，`version 0.0.0`）、`plan_env`、`bspline_opt`、
  `path_searching`、`traj_utils`；仓外 `30_3rd/` 仅剩可选依赖 `elevation_mapping`、`message_logger`。
- 上游源码原样保留、不修改；本包只承载项目侧 launch、参数、桥接与验证入口。

| 入口 | 实际职责 |
| --- | --- |
| `launch/70_scan.launch` | include 壳包内上游 `advanced_param.xml` 逐字节副本（`scan_advanced_param_base.xml`，随安装树分发）并装配自有参数/到达观测 |
| `bringup: launch/scan_bt_nav.launch` | SCAN 接进 BT：BT 的 RequestPath 直发 `/scan_planner/goal`，桥把 `/planning/bspline` 回填 `/global_path`，到达走 `/robot/scan/arrived` |
| `bringup: launch/scan_nav_sim.launch` | SCAN 导航仿真单入口：`profile:=flat`（m1_world+A*）或 `profile:=ramp`（ramp_scan10+参考路径+地面分割+坡面参数），整链一次起完 |
| `bringup: launch/scan_nav_real.launch` | SCAN 导航真机装配（**真机物理运行 L2**；bringup/LIO/safety 由操作员先起；见 note/进度/v8/M5/26-11-12/SCAN真机接入清单.md） |
| `launch/lio_relay_sim.launch` | LIO 话题/TF 中继，消费模式由源话题与上层装配决定，不启动 Gazebo |
| `scripts/scan_arrival_monitor.py` | 我方请求目标的 J1 到达与距离观测，不为上游 FSM 合成失败事件 |
| `scripts/scan_local_bridge.py` | 平台 local 角色契约桥（`/nav/local/{pose,goal,cmd_vel_3d,trajectory,status,cancel}` ↔ SCAN `navi_mode=3`/`/scan_local/*`）；只翻译，规划与跟踪留在 SCAN；真机执行 NOT_RUN |
| `scripts/scan_bt_bridge.py` | SCAN ↔ BT 契约桥（bspline→Path/status、goal 重置、arrival 转发、odom→pose；只翻译不规划） |
| `scripts/far_scan_bridge.py` | FAR→SCAN 参考路径桥（`/nav/3d/global/path` → `/initial_path` 与 `/scan_planner/goal`；供 navi_mode=3 局部重规划/跟踪；`~frame` 默认空=继承入站 FAR 路径 `header.frame_id`（缺省 map），显式设置才覆盖；复制 Header 不改入站消息） |
| `scripts/scan_cloud_ground_segment.py` | 壳侧地面平面分割（RANSAC + 自车圆柱 + 贴地障碍基座保留；A*/通用场景） |
| `scripts/scan_cloud_ground_filter.py` | 壳侧固定 `min_z` 过滤（坡面 P4 用；保留贴地障碍点） |
| `verify/v_scan_p1.sh`…`v_scan_p4.sh`、`v_scan_p3_triple.sh` | 占据/目标规划/跟踪/重规划与三次运行验证入口 |
| `verify/v_scan_bt.sh`、`bt_scan_probe.py` | BT 编排经 SCAN 规划/跟踪的冷启动全链验收（2026-11-12 PASS：120 点、reached 86.33 s、终点 0.141 m）；`SCAN_BT_PROFILE` 单入口模式 |
| `verify/v_scan_far.sh` | FAR 全局 + SCAN 局部组合的 M1 仿真试跑入口（需 `map_pcd`/目标安装前缀；`FAR_SCAN_ESTIMATOR=super_lio|faster_lio` 透传 `scan_far_sim.launch` 的建图角色；真机/ARM NOT_RUN） |
| `verify/test_far_scan_bridge.py` | FAR→SCAN 桥纯函数单测（16 项：路径/节流/`resolve_frame`/`copy_header`） |
| `verify/p4_bt_probe.py` | BT 版 P4 动态重规划探针（注入箱、避让/3D 净距/物理/到达/BT 五门；2026-11-12 平地和 10°/1.4° 斜坡 PASS） |
| `verify/test_scan_cloud_ground_segment.py` | 地面分割纯函数单测（22 项） |
| `verify/test_scan_bt_bridge.py` | 契约桥纯函数单测（12 项） |
| `verify/test_scan_local_bridge.py` | 平台 local 契约桥纯函数单测（姿态旋转/参考路径/坐标变换/参考路径裁剪） |
| `verify/v_scan_launch_expand.sh`、`v_scan_relay_equiv.sh`、`v_tf_edge_conflict.sh`、`v_scan_o1.sh` | launch、基线、TF 和到达接口合同 |

调整 SCAN 行为应使用本包参数、relay 与编排，不修改上游五包。
命令进入 M6 的 `scan_planner` 源，保持 `/cmd_vel` 唯一仲裁输出。
引用 P4 等历史结果须同时说明载体代际与实际构建件；文件数量或目录在位不是运行验收。

普通运行依赖包含 SCAN、SLAM 壳、消息、`topic_tools` 与 `tf2_ros`。
`gazebo_sim` 和 `gazebo_msgs` 仅供 `verify/` 的仿真回归使用，声明为测试依赖；机器人目标不选入这些测试依赖。
安装时保留 `launch/`、`scripts/`，`verify/` 仅在 `CATKIN_ENABLE_TESTING=ON` 时安装；目标构建入口关闭测试安装。已移除原安装清单中不存在的 `sink/` 引用。
源码内仍保留原验证脚本和历史兼容路径，真实仿真测试须在具备全部测试依赖的 x86 环境执行。构建目标范围及尚未验证的目标环境见[构建说明](../../../../tooling/build/README.md)。
