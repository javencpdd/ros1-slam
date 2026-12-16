# mcl_3dl_adapter · 3D MCL 定位适配

> T-20261217-03。算法本体在 `../mcl_3dl`（上游 BSD 0.7.0，附 `../mcl_3dl_msgs` 0.6.0，见各自 PROVENANCE）。

- `launch/mcl_3dl.launch`：`pcl_ros/pcd_to_pointcloud` 加载 **map 系** PCD 地图 → `/mcl_3dl/mapcloud`；
  `mcl_3dl` 订阅 `/rslidar_points`、`/sim/odom_gt`（默认，可 `odom_topic:=` 覆盖）、`/livox/imu`，
  发布 `/mcl_3dl/amcl_pose` 与 map→odom TF；`mcl_status_bridge.py` 将 `mcl_3dl_msgs/Status`
  折为 `/mcl_3dl/quality`（`converged` / `relocalizing` / `lost` / `unknown`）。
- `config/mcl_3dl_m1.yaml`：M1 仿真参数（`odom_frame: odom`、`fake_odom: false`、`publish_tf: true`、
  初始位姿绕原点小方差、`num_particles: 128`、`fix_dist: 0.4`、`fix_ang: 0.25`）。
- 原始 LIO PCD 位于 camera_init 系，需先按地图声明的 `source.uri` 中变换（M1 为 `T=0,0,0.45,0,0.261799`）
  转到 map 系再喂给 launch：
  `python3 scripts/prepare_map_pcd.py --input data/maps/collections/m1_world_20261211_175756/scan.pcd --output /tmp/m1_world_map.pcd --transform 0,0,0.45,0,15`
- 已接入 `nav_platform/framework/nodes/localization_node.py` 的 `source=mcl_3dl`
  （`mcl_pose_topic` 输入、`identity_base`、无 T1/T2 变换、输出 `/nav/local/pose` 与
  `localization_ok`）；`localization_contract.resolve_source` 白名单加入 `mcl_3dl`。
- 测试图 `graph_3d_m1_mcl_bt{,_pct,_far}.yaml`：定位源 mcl_3dl；local 消费 `loc.pose_plan`
  （`plan_ref_z=-0.11`）与 R4-01C 夹具 `local_native_app_mapped_m2_r401c.yaml`；
  BT 显式携带 `map_id=m1_world`/`map_version=1`；FAR 图关闭与 `path_task→goal_task` 冲突的
  native `waypoint_stream` 订阅（见该图 local 参数注释）。
- 边界：真机/ARM NOT_RUN；PCD 地图为 M1 实采集合；`mcl_3dl` 未做上游语义改写，仅打补丁移除
  `tf2_sensor_msgs` 系统依赖并本地实现点云刚体变换（见 `../mcl_3dl/PROVENANCE.md`）。
