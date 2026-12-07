# livox_ros_driver2 · 来源与补丁

- 上游：Livox ROS Driver 2（ROS1 分支），package 版本 1.0.0，许可 MIT（见包内 `LICENSE.txt`）。
- 本仓导入提交：`13746ff6`（v4.1 雷达翻案补丁施工：mid360 驱动链 + SDK2 副本 + launch 勘误）。
- 本仓补丁：无后续上游源码改动提交；仿真适配不在本包（见 `faster_lio` 的补丁登记）。
- 清单选择：ROS1 构建使用 `package_ROS1.xml`，经
  `tooling/build/profiles.json` 的 `manifest_overrides` 指向；本地 `package.xml` 为等价副本（被 Git 忽略），干净检出不依赖它。
- 迁移：R4-07I-1 自 `ws/src/00_drivers/livox_ros_driver2` 同字节迁入；本文件为唯一新增件。