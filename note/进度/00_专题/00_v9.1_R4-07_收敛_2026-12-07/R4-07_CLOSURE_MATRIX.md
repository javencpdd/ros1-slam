# R4-07 收敛矩阵（26 包与债 O 状态）

- 生成：2026-12-07（R4-07E）；数据源 `ws/src/*/*/package.xml`。
- 判定口径：驱动、第三方、SLAM/定位/感知等机器人侧 ROS 包保留在 `ws/src`（catkin 源），导航应用算法/地图/平台已迁 `navigation/`；保留项不得再被导航代码以源码路径反向 import（R4-06 安装导入已验）。

## 1. ws/src 26 包归属

### 00_drivers（5）

| 包 | 归属判定 | 依据 |
| --- | --- | --- |
| `lite3_drivers` | 保留 ws/src | `ws/src/00_drivers/lite3_drivers/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |
| `livox_ros_driver2` | 保留 ws/src | `ws/src/00_drivers/livox_ros_driver2/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |
| `lslidar_driver` | 保留 ws/src | `ws/src/00_drivers/lslidar_driver/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |
| `lslidar_msgs` | 保留 ws/src | `ws/src/00_drivers/lslidar_msgs/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |
| `message_transformer` | 保留 ws/src | `ws/src/00_drivers/message_transformer/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |

### 10_slam（2）

| 包 | 归属判定 | 依据 |
| --- | --- | --- |
| `faster_lio` | 保留 ws/src | `ws/src/10_slam/faster_lio/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |
| `pcd2grid` | 保留 ws/src | `ws/src/10_slam/pcd2grid/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |

### 20_localization（4）

| 包 | 归属判定 | 依据 |
| --- | --- | --- |
| `fast_gicp` | 保留 ws/src | `ws/src/20_localization/fast_gicp/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |
| `hdl_global_localization` | 保留 ws/src | `ws/src/20_localization/hdl_global_localization/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |
| `hdl_localization` | 保留 ws/src | `ws/src/20_localization/hdl_localization/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |
| `ndt_omp` | 保留 ws/src | `ws/src/20_localization/ndt_omp/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |

### 30_3rd（7）

| 包 | 归属判定 | 依据 |
| --- | --- | --- |
| `bspline_opt` | 保留 ws/src | `ws/src/30_3rd/bspline_opt/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |
| `elevation_mapping` | 保留 ws/src | `ws/src/30_3rd/elevation_mapping/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |
| `message_logger` | 保留 ws/src | `ws/src/30_3rd/message_logger/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |
| `path_searching` | 保留 ws/src | `ws/src/30_3rd/path_searching/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |
| `plan_env` | 保留 ws/src | `ws/src/30_3rd/plan_env/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |
| `plan_manage` | 保留 ws/src | `ws/src/30_3rd/plan_manage/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |
| `traj_utils` | 保留 ws/src | `ws/src/30_3rd/traj_utils/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |

### 30_perception（1）

| 包 | 归属判定 | 依据 |
| --- | --- | --- |
| `deeprobotics_local_height_map` | 保留 ws/src | `ws/src/30_perception/deeprobotics_local_height_map/`；机器人侧/第三方 ROS 包，构建见 profiles local_packages |

## 2. 债 O 29 项状态

- **0/29 已逐项销项**：本片不复制台账、不代替裁决。唯一权威为 `note/08_技术债台账.md`；R4-07 出口评估已将其列为 NOT_RUN。
- 可复算基线：`R4-07_CLOSURE_INVENTORY.md`（包数、内容重复、旧引用）。

## 3. 链接与重复源

- `ws/README.md`、`configs/lite3/README.md` 的 safety/note/paths/mux/registry 链接已按新址修复，落点检查 0 悬空。
- 第三方消息双份（livox `CustomMsg`/`CustomPoint` vs 仿真插件）未裁：登记为“分离分发、内容对齐”，若改复用须另片并复验消息类型注册。
