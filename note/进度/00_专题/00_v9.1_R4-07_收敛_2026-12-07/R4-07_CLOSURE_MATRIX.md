# R4-07 收敛矩阵（26 包与债 O 状态）

> **历史口径提示（2026-12-07 R4-07I-5）**：本矩阵生成于 R4-07E，彼时判断为“驱动/第三方等保留 ws/src”；
> 该口径已被 R4-07I 增量迁移取代——第三方入 `navigation/vendored/`、kindr 入 vendored、deeprobotics 退役、
> 主仓 `ws/src` 已物理清空。本件仅作历史快照，现行寻址见 `note/开发避坑指南/04_算法与路径映射.md`。


- 生成：2026-12-07（R4-07E）；数据源 `ws/src/**/package.xml`（递归，26 包）。
- 判定口径：驱动、第三方、SLAM/定位/感知等机器人侧 ROS 包保留在 `ws/src`（catkin 源）；导航应用算法/地图/平台已迁 `navigation/`；保留包不得被导航代码以源码路径反向 import（R4-06 安装导入已验）。

## 1. ws/src 26 包归属

### 00_drivers（5）

| 包 | 归属判定 | 依据 |
| --- | --- | --- |
| `lite3_drivers` | 保留 ws/src | `ws/src/00_drivers/lite3_drivers/`；机器人侧/第三方 ROS 包 |
| `livox_ros_driver2` | 保留 ws/src | `ws/src/00_drivers/livox_ros_driver2/`；机器人侧/第三方 ROS 包 |
| `lslidar_driver` | 保留 ws/src | `ws/src/00_drivers/lslidar_driver/`；机器人侧/第三方 ROS 包 |
| `lslidar_msgs` | 保留 ws/src | `ws/src/00_drivers/lslidar_msgs/`；机器人侧/第三方 ROS 包 |
| `message_transformer` | 保留 ws/src | `ws/src/00_drivers/message_transformer/`；机器人侧/第三方 ROS 包 |

### 10_slam（3）

| 包 | 归属判定 | 依据 |
| --- | --- | --- |
| `faster_lio` | 保留 ws/src | `ws/src/10_slam/faster_lio/`；机器人侧/第三方 ROS 包 |
| `livox_ros_driver` | 保留 ws/src | `ws/src/10_slam/faster_lio/thirdparty/livox_ros_driver/`；机器人侧/第三方 ROS 包 |
| `pcd2grid` | 保留 ws/src | `ws/src/10_slam/pcd2grid/`；机器人侧/第三方 ROS 包 |

### 20_localization（5）

| 包 | 归属判定 | 依据 |
| --- | --- | --- |
| `fast_gicp` | 保留 ws/src | `ws/src/20_localization/fast_gicp/`；机器人侧/第三方 ROS 包 |
| `Sophus` | 保留 ws/src | `ws/src/20_localization/fast_gicp/thirdparty/Sophus/`；机器人侧/第三方 ROS 包 |
| `hdl_global_localization` | 保留 ws/src | `ws/src/20_localization/hdl_global_localization/`；机器人侧/第三方 ROS 包 |
| `hdl_localization` | 保留 ws/src | `ws/src/20_localization/hdl_localization/`；机器人侧/第三方 ROS 包 |
| `ndt_omp` | 保留 ws/src | `ws/src/20_localization/ndt_omp/`；机器人侧/第三方 ROS 包 |

### 30_3rd（7）

| 包 | 归属判定 | 依据 |
| --- | --- | --- |
| `bspline_opt` | 保留 ws/src | `ws/src/30_3rd/bspline_opt/`；机器人侧/第三方 ROS 包 |
| `elevation_mapping` | 保留 ws/src | `ws/src/30_3rd/elevation_mapping/`；机器人侧/第三方 ROS 包 |
| `message_logger` | 保留 ws/src | `ws/src/30_3rd/message_logger/`；机器人侧/第三方 ROS 包 |
| `path_searching` | 保留 ws/src | `ws/src/30_3rd/path_searching/`；机器人侧/第三方 ROS 包 |
| `plan_env` | 保留 ws/src | `ws/src/30_3rd/plan_env/`；机器人侧/第三方 ROS 包 |
| `plan_manage` | 保留 ws/src | `ws/src/30_3rd/plan_manage/`；机器人侧/第三方 ROS 包 |
| `traj_utils` | 保留 ws/src | `ws/src/30_3rd/traj_utils/`；机器人侧/第三方 ROS 包 |

### 30_perception（6）

| 包 | 归属判定 | 依据 |
| --- | --- | --- |
| `deeprobotics_local_height_map` | 保留 ws/src | `ws/src/30_perception/deeprobotics_local_height_map/`；机器人侧/第三方 ROS 包 |
| `kindr` | 保留 ws/src | `ws/src/30_perception/libraries/kindr/`；机器人侧/第三方 ROS 包 |
| `kindr_msgs` | 保留 ws/src | `ws/src/30_perception/libraries/kindr_ros/kindr_msgs/`；机器人侧/第三方 ROS 包 |
| `kindr_ros` | 保留 ws/src | `ws/src/30_perception/libraries/kindr_ros/kindr_ros/`；机器人侧/第三方 ROS 包 |
| `kindr_rviz_plugins` | 保留 ws/src | `ws/src/30_perception/libraries/kindr_ros/kindr_rviz_plugins/`；机器人侧/第三方 ROS 包 |
| `multi_dof_joint_trajectory_rviz_plugins` | 保留 ws/src | `ws/src/30_perception/libraries/kindr_ros/multi_dof_joint_trajectory_rviz_plugins/`；机器人侧/第三方 ROS 包 |

## 2. 债 O 29 项状态

- **0/29 已逐项销项**：不复制台账、不代替裁决；唯一权威 `note/08_技术债台账.md`。R4-07 出口评估列为 NOT_RUN。
- 可复算基线：`R4-07_CLOSURE_INVENTORY.md`。

## 3. 链接与重复源

- `ws/README.md`、`configs/lite3/README.md` 的 safety/note/paths/mux/registry 链接已修复，落点检查 0 悬空。
- 第三方消息双份（livox `CustomMsg`/`CustomPoint` vs 仿真插件）登记“分离分发、内容对齐”；若改复用须另片并复验消息注册。

## 4. S3 消息双份处置（2026-12-07）

**不做 + 理由**：livox 驱动包与仿真插件包含同名 `CustomMsg/CustomPoint`，因 ROS1 消息定义须随包分发、跨包复用需改造第三方原件（OPN-05 不改），且两者 blob 内容对齐；保留双份、不做合并。若未来插件改为依赖驱动包，须另片并复验消息注册。
