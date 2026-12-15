# T-20261215-05 · Console 可用化：后端栈 / launch / agent / 录包（2026-12-15）

> 交接：`note/进度/00_专题/交接给qoder_Console按当前需求清理与可用化_2026-12-15.md` §2。
> 本卡是 host-only P3 demo 控制面的后端可用化；页面 2D/旧地图清理与全 world 覆盖在 T-06。

## 0. 结论

- `scan_nav_sim.launch` 增 `estimator`（默认 `faster_lio`）并透传 `m2_mapping.launch`；
  默认/`faster_lio` → `/faster_lio_online`，`super_lio` → `/velodyne_relay+/super_lio_online+
  /super_lio_output`（`static_expand.txt`：flat 默认/`faster_lio`/`super_lio` 三态 + ramp `super_lio`）。
- `stacks.json` 17 栈：新增 `mapping_m1_super`、`scan_flat_super`、`scan_ramp_super`、
  `sim_nist_s020x170`、`loc_sim_hdl`；`mapping_save` 改为 Console 自有存图链；`bag_record`
  扩话题；`voxel_stream` 现行路径。world_registry 同步栈绑定并通过 `--check`（20 bindings）。
- 实跑（经宿主 agent 真实启停）：`mapping_m1_super` `/Odometry` 9.99–10.19 Hz、frame
  `camera_init→body`；`scan_flat_super` super_lio 三节点 + `/Odometry` 10.07–10.31 Hz +
  关键话题齐；`loc_sim_hdl` `/hdl_odom` 10.13–10.23 Hz、`/hdl_odom_gated` ~10.0 Hz；
  `mapping_save` 停机归档 `data/console/saved_maps/archive/map_20261215_174800.pcd`（622,969 B）；
  `bag_record` 两跑 bag 可被 `rosbag info` 读出（见 §3）。
- 修陈旧路径：agent `build_maps_index.py` 改用 `console/ops` 实测路径；`regrid_map.py` 的
  `build_maps_index` 导入路径修正（`scripts/ops` 在 scope 内）；`save_map/finalize_saved_map`
  改 Console 自有目录，不再写 `data/maps` 受管面（地图铁律：无 PCD）；README/check_console
  路径同步。

## 1. 验收表

| 判据 | 读数 / 证据 |
| --- | --- |
| scan_nav_sim estimator 默认 faster_lio 并传 m2_mapping；两值静态展开通过，默认不变 | `static_expand.txt`：默认与 faster_lio 同（`/faster_lio_online`），super_lio 出现 super 节点；flat/ramp 均验 |
| stacks 显式建图/导航栈；super_lio 至少一栈实跑留读数 | 17 栈见 `stacks.json`；`super_mapping_reading.txt`（9.99–10.19 Hz，camera_init→body，cloud width 516）、`scan_flat_super_reading.txt`（10.07–10.31 Hz，BT `/nav/bt/status` running） |
| 新增可启动仿真定位测试栈；如实标注 R5-01 HDL 阻塞，不宣称 PASS | `loc_sim_hdl`（`mode_sim_hdl.launch map_name:=collections/m1_world_20261211_175756/scan_fasterlio`）；`hdl_odom_reading.txt`：/hdl_odom 10.13–10.23 Hz、gated 9.98–10.07 Hz、frame map→base_link、节点 hdl_localization_nodelet/hdl_gate/hdl_status_adapter。**如实披露：R5-01 已知 HDL 仿真发散阻塞在册未解除，本栈仅测试/观测，不代表定位 PASS**；底图为 collections 采集证据 PCD，未新增/修改 `data/maps/registry.json` |
| bag_record 从 Console 启停并产出有效 bag；rosbag info 含所需话题 | 经 `/api/stacks/bag_record/start|stop`：`bag_info_nav.txt`（4.3 s/1818 条：/Odometry /LIO/odom_vehicle /rslidar_points /livox/imu /nav/local/pose /scan_planner/cmd_vel /nav/bt/status /tf /tf_static）；`bag_info_loc.txt`（4.3 s/1250 条：含 /hdl_odom、/hdl_odom_gated 各 43 条）；`/cloud_registered` 默认不录已在 stacks 说明与 README |
| 修陈旧路径：build_maps_index/regrid/voxel_stream/save_map/start_agent/README/check_console | `agent.py` 3 处 build_maps_index→`str(OPS_DIR/'build_maps_index.py')`、regrid→`ROOT/scripts/ops/regrid_map.py`；`scripts/ops/regrid_map.py` 导入 console/ops 修正（`--help` rc=0）；voxel_stream cmd 指 `/opt/ros1-slam/subprojects/console/console/voxel_stream.py`；`mapping_save` 改 `pcd_save_path:=/opt/ros1-slam/data/console/saved_maps/mapping_save.pcd`，finalize 归档见 `mapping_save_reading.txt`；README/check_console 现行路径 |
| stacks 世界选择覆盖登记 world（含 nist s020x170），无坏选项；world_registry --check 通过 | `stacks_world_check.txt` bad=0；`world_registry --check` PASS：17 worlds, 2 maps, 20 stack bindings（新增 sim_nist_s020x170/scan_flat_super/scan_ramp_super/loc_sim_hdl 绑定） |
| 活文档/测试同步；note/04 追加；证据落盘 | `tests_console.txt`、`test_executor_ros.txt`、`test_bt_config_baseline_HEAD.txt`、`check_console2.txt`、`agent_api_snapshot.txt`；note/04 追加 |

## 2. 改动文件

- `navigation/robots/bringup/launch/scan_nav_sim.launch`：+estimator arg 并传 m2_mapping。
- `subprojects/simulation/ws/src/gazebo_sim/launch/m2_mapping.launch`：+`pcd_save_path` arg
  （默认仍 `/home/ros1-slam/data/maps/lite3.pcd`，行为不变；pcd_save 时写 `/pcd_save/path`）。
- `subprojects/console/console/stacks.json`：新栈 5 个 + mapping_save/bag_record/voxel_stream 更新。
- `subprojects/console/console/agent.py`：ops 路径修正、ensure_dirs、finalize 归档改 Console 目录、
  `/api/stacks` 并行取状态（17 栈 8 s→1.3 s）。
- `subprojects/console/console/world_registry.json`：增 4 条 stack-file 绑定。
- `scripts/ops/regrid_map.py`：修 `build_maps_index` 导入路径。
- `subprojects/console/console/{README.md,check_console.sh,test_agent_contract.py}`：文档/路径/测试同步。

## 3. 实跑读数摘要

| 栈 | 结果 |
| --- | --- |
| sim_m1 → mapping_m1_super | started running；节点 `/super_lio_online /super_lio_output /velodyne_relay`；`/Odometry` 10.000/9.988/10.187 Hz；`frame_id=camera_init, child_frame_id=body`；`/cloud_registered` width=516 |
| scan_flat_super | 经 agent started running；同三节点；`/Odometry` 10.309/10.139/10.067 Hz；`/nav/local/pose`、`/nav/bt/status`（tree=NavigateWithPlanner, root=RUNNING）、`/robot/scan/arrived`、`/cloud_registered` 均在 |
| loc_sim_hdl | started running；`/hdl_odom` 10.127/10.230/10.156 Hz，`/hdl_odom_gated` 9.975/10.067 Hz；frame map→base_link；5 s echo 20 条 |
| mapping_save | 起停成功；停时消息 `saved data/console/saved_maps/archive/map_20261215_174800.pcd`；622,969 B 有效 PCD 头；`data/maps` 根 PCD 数 0、registry 未改 |
| bag_record | nav 态 4.3 s/1818 条；loc 态 4.3 s/1250 条（含 /hdl_odom、/hdl_odom_gated 43 条） |
| sim_nist_s020x170 | 经 agent 起停成功 |

## 4. 测试与门禁

- Console 宿主套件：`test_agent_contract` 18、`test_deploy_guard` 3、`test_maps_guard` 3、
  `test_runs_api` 4、`test_tasks_api` 10、`test_voxel_stream` 5（共 43）；ops `test_world_registry`
  **4 passed**（ops 目录合计 1 failed + 5 passed：scenes 2 项中 1 过 1 基线红）；
  JS `test_mission_events.js` ALL PASS。
- `test_executor_ros.py` 容器内（ROS）`Ran 1 test OK`（`test_executor_ros.txt`）。
- `check_console.sh`（`check_console2.txt`）：除 `BT config profile keys` 外全 PASS；
  **该红为既有基线**：HEAD 工作树同跑 `test_bt_config.py` 仍 2 FAIL（`test_bt_config_baseline_HEAD.txt`），
  本卡未触碰 `nav_bt`。
- `ops/test_world_scenes.py::test_generated_scenes` 基线红（m1 boxes 期望 8 实测 9，未改 world/生成器）；
  归 T-06（场景重生成/测试同步）处理，本卡不新增红。
- x86_sim 增量 `--install`：`x86_build.log` BUILD_RC=0，544 targets。
- `world_registry.py --check`：PASS 17 worlds / 2 maps / 20 stack bindings。

## 5. 披露

- `mapping_save` 保存语义改为 Console 自有原始采集：`data/console/saved_maps/→archive/map_*.pcd`；
  原 `data/maps/imported/` GAP-5 样张备份/恢复随 PCD 面清空（T-20261211-05）退役，不在
  `data/maps` 写任何文件，也不自动进规划地图库（T-06 清理旧地图库/页面时按此归属说明）。
- `loc_sim_hdl` 的 map 参数用 `data/maps/collections/m1_world_20261211_175756/scan_fasterlio.pcd`
  采集证据（唯一可用 PCD 面所在），未新增/改 `data/maps/registry.json`；`/hdl_odom` 有 ~10 Hz
  输出只是连接/话题实测，**不代表定位精度/通过**（R5-01 发散阻塞在册）。
- 实跑使用本机临时容器 `ros1-slam-sim-viz`（挂载 repo/归档 thirdparty/sl03_ws devel+install）
  与宿主 agent（127.0.0.1:8780）；容器未配置 init→已停栈进程留 defunct 僵尸（不影响状态判定，
  属 smoke 环境注记）。镜像内 root 属主 `console/__pycache__` 已清理（生成物，未入库）。
- `check_console.sh` 的 `/api/stacks` 超时由 3 s 提到 8 s，agent 侧改为并行取 17 栈状态
  （实测 1.3 s）。
- `bag_record` 话题清单含可能当栈不存在的话题（如 /hdl_odom、/global_path、/cmd_vel）；
  `rosbag record` 对未发布话题静默等待不报错，bag 实测只含运行中已发布者（读数见 §3）。
- super_lio 栈的导航判据未变；本卡只证实节点/话题/里程计读数，未做到达判据验收（另卡/另单）。

## 6. 证据清单

`static_expand.txt`、`stacks_world_check.txt`、`super_mapping_reading.txt`、
`scan_flat_super_reading.txt`、`hdl_odom_reading.txt`、`mapping_save_reading.txt`、
`bag_info_nav.txt`、`bag_info_loc.txt`、`agent_api_snapshot.txt`、`check_console.txt`、
`check_console2.txt`、`tests_console.txt`、`test_executor_ros.txt`、
`test_bt_config_baseline_HEAD.txt`、`x86_build.log`。
