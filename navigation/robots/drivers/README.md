# Drivers · 机器人驱动与传感/底盘桥

本目录同时承载项目驱动壳和现役第三方驱动包。第三方来源与修改记录保存在各包 `PROVENANCE.md`；包内代码可按项目需要直接适配。

| 包 | 作用 | 来源/许可 |
| --- | --- | --- |
| [`drivers`](drivers/README.md) | 自研驱动壳与统一启动入口 | [PROVENANCE](drivers/PROVENANCE.md) |
| [`livox_ros_driver2`](livox_ros_driver2/PROVENANCE.md) | Livox Mid-360 ROS1 驱动 | MIT |
| [`lslidar_driver`](lslidar_driver/PROVENANCE.md) | 镭神 C16 驱动 | BSD |
| [`lslidar_msgs`](lslidar_msgs/PROVENANCE.md) | 镭神消息定义 | GPL-3.0 |
| [`message_transformer`](message_transformer/PROVENANCE.md) | QNX↔ROS 遥测与底盘桥 | 许可证字段随原件保留 |

`livox_ros_driver2` 的 ROS1 清单由 `tooling/build/profiles.json` 的 manifest override 选择 `package_ROS1.xml`。
