# Localization · 定位组件与后端

本目录承载项目定位适配、监控与现役定位后端。第三方包可按项目需要直接修改，每次修改登记在对应包 `PROVENANCE.md`。

| 包 | 作用 | 来源/许可 |
| --- | --- | --- |
| [`localization`](localization/README.md) | HDL/NDT 包装与状态适配 | 项目源码 |
| [`mcl_3dl`](mcl_3dl/PROVENANCE.md) | MCL 3DL 粒子滤波定位 | 第三方源码 |
| [`mcl_3dl_adapter`](mcl_3dl_adapter/README.md) | MCL 适配层 | 项目源码 |
| [`mcl_3dl_msgs`](mcl_3dl_msgs/PROVENANCE.md) | MCL 消息包 | 第三方源码 |
| [`ndt_odom_monitor`](ndt_odom_monitor/README.md) | NDT 延迟与状态监控 | 项目源码 |
| [`hdl_localization`](hdl_localization/PROVENANCE.md) | HDL 局部定位后端 | BSD |
| [`hdl_global_localization`](hdl_global_localization/PROVENANCE.md) | HDL 全局重定位后端 | BSD |
| [`ndt_omp`](ndt_omp/PROVENANCE.md) | NDT-OMP 配准后端 | BSD |
| [`fast_gicp`](fast_gicp/PROVENANCE.md) | Fast-GICP/GICP 配准后端 | BSD |

HDL 地图实物位于 `data/maps/hdl_localization_map.pcd`；`hdl_localization/data/map.pcd` 是指向数据面的相对指针。2026-12-26 的目录迁移只改变路径，没有改变包内源码字节。
