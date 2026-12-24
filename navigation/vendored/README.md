# `navigation/vendored` · 活动第三方源码

这里是 Navigation 构建面使用的第三方 ROS 包源码，随主仓跟踪。源码树来自归档仓库的 `navigation/vendored`，来源仓库提交为 `47aa7851f027e096ce0e56bbd70613b81fac476d`。迁入时逐文件对比一致，当前构建无需外部源码目录或 Docker named context。

## 包索引

| 路径 | 包 |
| --- | --- |
| `00_drivers/` | `livox_ros_driver2`、`lslidar_driver`、`lslidar_msgs`、`message_transformer` |
| `20_localization/` | `fast_gicp`、`hdl_global_localization`、`hdl_localization`、`ndt_omp` |
| `30_3rd/` | `elevation_mapping`、`message_logger` |
| `30_perception/libraries/` | `kindr`、`kindr_msgs`、`kindr_ros`、`kindr_rviz_plugins`、`multi_dof_joint_trajectory_rviz_plugins` |

`livox_ros_driver2` 的 ROS 1 清单由 `tooling/build/profiles.json` 中的 `manifest_overrides` 选择 `package_ROS1.xml`。构建规划器扫描 `navigation/`，因此这些包与其他 Navigation 源码一起参与显式目标闭包。

## 适配与来源记录

第三方包和上游算法包允许为本项目直接适配修改。每个包的 `PROVENANCE.md` 记录来源与适配；新增改动登记提交 SHA、文件路径和原因。历史 `baseline_sha256.tsv` 与 `scan_src_baseline_49.sha256` 仅保留作迁移快照。需要比较时使用 `scripts/verify/pin_third_party_tree.py --report`，严格字节验证只用于仍要求原样的历史场景。

SCAN 五包已经位于 `navigation/algorithms/planning/local/3d/scan_planner/`，Faster-LIO 位于 `navigation/algorithms/mapping/faster_lio/`。这两处是各自当前源码位置，不在本目录重复放置。
