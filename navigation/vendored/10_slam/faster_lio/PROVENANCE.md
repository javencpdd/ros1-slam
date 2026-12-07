# faster_lio · 来源与补丁

- 上游：Faster-LIO（RA-L 2022）ROS1 工程；package 版本 0.0.0，许可 BSD（package.xml；与件内 LICENSE 的冲突见 R616 G1，未改）。
- 本仓导入提交：`f09a2ccd` 起的初始化快照链。
- 本仓补丁：
  - `61cc5fe9`（R4-01C）：C16 curvature 去畸变时间归零（`src/pointcloud_preprocess.cc`），属仿真适配，单独登记。
  - `fac341f2` / `d26c7fa1`：PCD 存盘路径可配置（faster-lio 存盘路径为唯一许可的上游改动例外，见 `note/04`）。
  - `a9654d58`：C13＝乙 自遮挡盒（随 R4-07I 裁决登记）。
  - `4cd26c36`：清理误入库构建缓存/备份。
- 包内 `thirdparty/livox_ros_driver` 与 `doc/` 随包保留，不单独改字节。
- 迁移：R4-07I-2 自 `ws/src/10_slam/faster_lio` 同字节迁入；本文件为唯一新增件。