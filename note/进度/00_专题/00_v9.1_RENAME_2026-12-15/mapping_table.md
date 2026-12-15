# T-03 旧名→新名对照表（包/目录/文件/构建 target；话题与组件 ID 留 T-04）

## ROS 包名与目录
| 旧包名 | 新包名 | 旧目录 | 新目录 |
| --- | --- | --- | --- |
| lite3_bringup | bringup | navigation/robots/lite3_bringup | navigation/robots/bringup |
| lite3_calibration | calibration | navigation/robots/lite3_calibration | navigation/robots/calibration |
| lite3_drivers | drivers | navigation/robots/drivers/lite3_drivers | navigation/robots/drivers/drivers |
| lite3_description | description | subprojects/simulation/ws/src/lite3_description | .../description |
| lite3_gazebo_sim | gazebo_sim | subprojects/simulation/ws/src/lite3_gazebo_sim | .../gazebo_sim |
| lite3_global_planning | global_planning | navigation/algorithms/planning/global/spatial/support（目录不改） | 同左 |
| lite3_global_far | global_far | .../global/spatial/far（目录不改） | 同左 |
| lite3_local_planning | local_planning | .../local/spatial/local_native（目录不改） | 同左 |
| lite3_scan | scan | .../local/spatial/scan（目录不改） | 同左 |
| lite3_localization | localization | navigation/algorithms/localization/lite3_localization | .../localization/localization |
| lite3_perception | perception | navigation/algorithms/perception/lite3_perception | .../perception/perception |
| lite3_tracking | tracking | navigation/algorithms/tracking/lite3_tracking | .../tracking/tracking |
| lite3_task_tools | task_tools | navigation/platform/lite3_task_tools | navigation/platform/task_tools |
| v8_simulation | simulation | subprojects/simulation/ws/src/v8_simulation | .../simulation |

## 构建 target / 配置 / 脚本 / 文件
- build target：lite3 → robot（profiles targets、target_workspace TARGETS、脚本/测试/README 命令）
- configs/lite3 → configs/robot；graph_3d_lite3* → graph_3d_robot*；lite3_real_3d*.app.yaml → robot_real_3d*.app.yaml
- v8_grid → nav_grid（pyproject packages 与 import）；v8_isolation.*/test_v8_isolation.* → nav_isolation.*/test_nav_isolation.*；v8_window_preflight.sh → nav_window_preflight.sh
- framework/nodes/lite3_carrier_node.py → carrier_node.py；test_lite3_carrier.py → test_carrier.py；tracking/lite3_track.py → track.py；gazebo_sim/src/lite3_planar_drive.cpp → planar_drive.cpp
- tooling/systemd/lite3-*.service → robot-*.service（5 件）；web demo start_lite3_mujoco_demo.sh → start_robot_mujoco_demo.sh
