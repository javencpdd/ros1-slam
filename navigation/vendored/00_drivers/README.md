# 00_drivers · 设备驱动（第三方原件）

> R4-07I-1 自 `ws/src/00_drivers/` 同字节迁入。

| 包 | 版本 | 许可 | 导入/补丁 |
| --- | --- | --- | --- |
| `livox_ros_driver2` | 1.0.0 | MIT | 导入 `13746ff6`（v4.1 雷达链+SDK2 副本） |
| `lslidar_driver` | 1.0.0 | BSD | 导入 `f09a2ccd` |
| `lslidar_msgs` | 1.2.0 | GPL-3.0 | 导入 `f09a2ccd`；`4cd26c36` 仅清构建缓存 |
| `message_transformer` | 1.0.0 | 随原件（TODO） | 导入 `f09a2ccd`；补丁 `5836fe4c`（ros2qnx 底盘守护，默认关闭） |

每包明细见各目录 `PROVENANCE.md`。改动上游源码须登记为显式补丁；纯迁移不改字节。