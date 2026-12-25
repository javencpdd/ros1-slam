# message_transformer · 来源与补丁

- 上游：QNX↔ROS 遥测/底盘桥厂商件；package 版本 1.0.0，许可字段为 TODO（随原件保留，不代填）。
- 本仓导入提交：`f09a2ccd`。
- 本仓补丁：`5836fe4c` — `ros2qnx` 增加默认关闭的底盘守护（心跳/退出 AI/移动模式/步态）；
  变更面见该提交；行为默认不启用。
- 迁移：R4-07I-1 自 `ws/src/00_drivers/message_transformer` 同字节迁入；本文件为唯一新增件。
- 2026-12-26：随活动第三方源码去特殊分类迁入 `navigation/robots/drivers/message_transformer`；源码字节未改。
