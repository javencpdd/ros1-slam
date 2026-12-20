# bringup · 传统 ROS 顶层编排

> 最新更新时间：2026-12-21 CST。现行规划见仓库[计划书 v9.1](../../../note/计划书v9.1/README.md)，能力状态见[进度入口](../../../note/进度/README.md)。

本包按 mode include 驱动、建图/定位、BT 与 SUP，提供传统 ROS 顶层装配。

| 入口 | 组合/职责 |
| --- | --- |
| `launch/mode_mapping.launch` | SUP + 传感器 + LIO（默认 estimator=super_lio；显式 faster_lio 可对比） |
| `launch/mode_localize.launch` | SUP + 传感器 + HDL + M6 |
| `launch/mode_sim_hdl.launch` | Gazebo M2 定位测试台 |
| `launch/mode_sim_bt.launch` | 平地仿真 BT + 自研导航链（3D 主链入口） |
| `launch/scan_nav_sim.launch`、`scan_bt_nav.launch`、`scan_nav_real.launch` | SCAN 规划/跟踪接入 BT 的仿真、编排与真机装配 |
| `launch/scan_local_graph.launch` | 平台 local 角色（`nav.fw.scan_local`）适配：桥 + SCAN `navi_mode=3` + 到达观测；仿真与真机装配选择共用，真机执行 NOT_RUN |
| `launch/sim_nav_slope.launch` | 斜坡场景仿真导航栈 |
| `launch/mapping_viz.launch` | LIO 快照和机体可视化伴侣，不是 GT 点云记录器 |

2D 导航入口（`mode_navigation`、`mode_nav_stub`、`mode_nav_sim`、`mode_sim_teb`、`interactive_2d`）已随 R3-06F 退役删除；历史操作见证据目录 `note/进度/00_专题/00_v9.1_R3-06F_2D导航退役_2026-12-05/`。

仿真地图/位姿桥在 `scripts/`，简化模型在 `urdf/Lite3_prim.urdf`；
`config/elevation_costmap.yaml` 是 M3 自研高程节点的私有 `~elevation/...` 参数规范位。
TOP 可以下行组合各模块，其他平级壳包的互 include 仍受隔离规则约束。

仿真 GT 键盘建图及 app 导航入口在 `gazebo_sim` 与 `nav_platform`，不在本包。
真机导航仍须单项窗口、现场条件与作业单前置；
默认关闭运动桥和静态配置存在均不能作为真机验收结论。
