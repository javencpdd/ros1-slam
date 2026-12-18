# T-20261217-03 · mcl_3dl 定位接入与 FAR / PCT / mcl_3dl 组合测试

> 日期：2026-12-17；负责人：qoder；基线：`a3842c3e9bea3fed67f16607b22b52024d42ea7b`。
> 边界：仅仿真；真机 / ARM **NOT_RUN**；只 commit 不 push。

## 1. 接入内容（仓内落盘）

- **上游原样内迁**：`navigation/algorithms/localization/mcl_3dl/`（at-wat/mcl_3dl 0.7.0，
  commit `2b66b5db…`，tarball SHA256 `9393a46d…`，BSD）、`mcl_3dl_msgs/`（0.6.0，commit
  `1d50f113…`，tarball SHA256 `b88c87cb…`，BSD）；各自 `PROVENANCE.md` 记录来源/哈希/许可。
  `mcl_3dl` 唯一本地补丁：移除镜像未提供的 `tf2_sensor_msgs` 依赖，在
  `src/mcl_3dl.cpp` 增加 `transformPointCloudTF` 本地实现；算法与参数语义未改。
- **适配包**：`navigation/algorithms/localization/mcl_3dl_adapter/`
  - `launch/mcl_3dl.launch`：PCD→`/mcl_3dl/mapcloud`；`mcl_3dl` 订阅 `/rslidar_points`、
    `/sim/odom_gt`（默认，可参数覆盖）、`/livox/imu`，发布 `/mcl_3dl/amcl_pose` 与 map→odom TF。
  - `config/mcl_3dl_m1.yaml`：`odom_frame=odom`、`fake_odom=false`、`publish_tf=true`、
    原点小方差初值、`num_particles=128`、`fix_dist=0.4`、`fix_ang=0.25`。
    （调试记录：`fake_odom=true` + `odom_frame=base_link` 会与仿真 `odom→base_link` 冲突，
    使 map→rslidar TF 不可达，已改为标准 `odom` 输入；地图必须喂 **map 系** PCD，
    否则 mcl 匹配倾斜点云导致 z 偏置约 0.3–0.5 m。）
  - `scripts/mcl_status_bridge.py` + `mcl_status_policy.py`：`mcl_3dl_msgs/Status` →
    `/mcl_3dl/quality`（converged / relocalizing / lost / unknown）。
  - `scripts/prepare_map_pcd.py`：按地图 `source.uri` 的声明变换把 LIO 相机初始系 PCD 变到
    map 系；M1 实采图变换为 `0,0,0.45,0,15`（x,y,z,yaw_deg,pitch_deg）。
- **定位适配链**：`localization_contract.resolve_source` 白名单加入 `mcl_3dl`；
  `localization_node.py` 支持 `source=mcl_3dl`（输入 `/mcl_3dl/amcl_pose`，`t2_source=identity_base`，
  `lio_to_map=false`，零 T1/T2 变换）；`manifest_localization_source.json` selector、
  `app_config.LOCALIZATION_SOURCES`、`execution` 允许源同步。
- **测试图**：新增 `graph_3d_m1_mcl_bt.yaml`（Support）、`_pct.yaml`（PCT）、`_far.yaml`（FAR）。
  三图：`loc` 输出 `pose_plan`（`plan_ref_z=-0.11`）供 local 消费；local 使用既有
  `local_native_app_mapped_m2_r401c.yaml`（`support_assoc_tol_m=0.01`、受控接触投影、
  `goal_tolerance_m=0.005`，匹配 BT `WaitArrival 0.05`）；BT 显式携带
  `map_id=m1_world`、`map_version=1`、`robot_id=generic_sim`。
  FAR 图另设 local `waypoint_stream_topic=/nav/local/waypoint_stream_unused`：FAR 的
  `path_task→path_goal→goal_task` 与原生 `waypoint_stream` 同时驱动 local 会因同 mission
  的 path_revision/waypoint 身份不一致触发 `E_LOCAL_STALE_TASK_VERSION`，且滚动航点更新
  会被 local 去重吞掉；只保留 path_task 通道后滚动目标正常更新。
- **PCT 修正（T-20261217-03 实跑暴露）**：
  - `pct_node.py` 发布状态补 `points`（BT `WaitForPath` 判据）；Path 点补四元数 `w=1`；
    新增原子 `/nav/3d/global/path_task`（含 mission/revision/waypoint/generation/reference_type/poses），
    否则 local 原子任务身份模式下忽略 legacy goal；
  - 重复 trigger（`goal_meta`/`start` 同目标重发）不再取消在飞规划，仅在 start/goal 变化时取消
    并挂起重规划；identity 变化只挂起重规划，避免 `E_PLAN_CANCELLED`。
  - `pct_stack.launch` 增加 `path_task_topic` 参数。
- **构建闭包**：`tooling/build/profiles.json` 的 `local_packages` 与 `robot`/`x86_sim` roots 加入
  `mcl_3dl`、`mcl_3dl_msgs`、`mcl_3dl_adapter`。

## 2. 实跑组合测试（M1 Gazebo 仿真）

运行环境：临时容器 `mcl-smoke`（镜像 `ros1-slam:noetic-sim`，基代 `301713f2…`），
overlay `/tmp/mcl_ws` 编译安装 mcl_3dl/mcl_3dl_msgs/mcl_3dl_adapter + nav_platform/global_pct；
地图 `data/maps/generated/m1_world_v1.json`（m1_world v1），mcl 地图云由
`prepare_map_pcd.py --transform 0,0,0.45,0,15` 生成；探针 `scripts/verify/p4_nav_probe.py`
（默认阈值：est arrival 0.50 m、GT arrival 0.15 m、BT reached、cmd 连续）；目标下发
`scripts/verify/bt_goal_once.py`。

| 用例 | 图 | 结果 | 读数 / 备注 |
| --- | --- | --- | --- |
| PCT + mcl_3dl，官方案例任务 start=(0.05,-0.05,0) goal=(-0.85,-1.25,0) | `graph_3d_m1_mcl_bt_pct` digest `6ba8cf85…` | **PASS** | 探针 90 s：`speed_frames=328`、`max_speed_mps=0.5994`、`bt_arrived=true`、`bt_outcome=reached`、`est_dist=0.0177 m`、`gt_dist=0.0426 m`、`est/gt travel 1.480/1.476 m`、checks 全 true。证据 `pct_mcl_probe_final.json` / `pct_mcl_goal_final.json`。 |
| FAR + mcl_3dl，同一官方案例任务 | `graph_3d_m1_mcl_bt_far` digest `a8935203…` | **FAIL** | 机器人移动到 (-0.644,-0.505) 后 local 报 `E_LOCAL_SUPPORT`：mcl 估计的 pose_plan 跨入地图支撑单元 `[-0.7,-0.6]×[-0.6,-0.5]` 的单个 0.1 m 扫描空洞（定位 xy 误差约 1–2 cm），任务未到终点。证据 `far_mcl_probe_fixture.json` / `far_mcl_goal_fixture.json`。 |
| FAR + mcl_3dl，补充直线任务 goal=(0.0,-1.5,0)（per-goal policy `arrival=150`） | 同上 | **PASS** | 探针 120 s：`speed_frames=476`、`max_speed_mps=0.6`、`bt_arrived=true`、`bt_outcome=reached`、`est_dist=0.0152 m`、`gt_dist=0.0083 m`、checks 全 true。说明：本容器仿真实时倍率低，默认 BT arrival budget 约 74.5 s 在到达前先超时；使用 BT 既有 per-goal policy `arrival=150` 后完成。证据 `far_mcl_probe_alt_pass.json` / `far_mcl_goal_alt_pass.json`；默认超时那次读数保留在 `far_mcl_probe_alt.json`。 |

- 说明：Support 图只做了渲染/装配校验（digest `a825e6a2…`），未单独跑导航样本；真机/ARM NOT_RUN。
- 探针读数中 `bt_path_state` 在某些时刻由 FAR 的 path 状态刷新为 `failed`/`idle`，到达闭环以
  `bt_arrived`/`bt_outcome=reached` 与 pose 距离为准，原始 JSON 原样归档。

## 3. 测试 / 闭包 / 构建

- `tests.txt`：本地无 ROS 单测 `test_localization_status` 30 OK、PCT 15 OK、adapter 两项 OK、
  `test_target_workspace.py` 44 OK；三张 mcl 图 `cli.py plan --out-launch` 均 `ok=true`
  （digest 见上）；容器内 `test_localization_contract` 29 OK。
- 既有 `test_graph_3d_assembly`/`test_bt_graph_assembly`/`test_graph_wiring` 在宿主上因既存
  calibration profile 缺失（`simulation/lite3/mid360/faster_lio/generic_sim`）报 6 个既有错误，
  与本卡改动无关；本卡三图单独渲染均通过。
- `build_plan_x86.json` / `build_plan_robot.json`：`target_workspace.py plan` 两目标 rc=0
  （闭包含三个 mcl 包）。完整目标代际重建 **NOT_RUN**；实跑使用临时 overlay `/tmp/mcl_ws`
  （mcl_3dl 二进制 + 三个包 + nav_platform/global_pct 编译安装成功），证据见 `overlay_build.txt`。

## 4. 口径问答（用户提问落档）

1. **局部规划 local3d/local2d test_double、2D DWA/TEB 清理现状**
   - 源码/Dockerfile 已清理：`docker/Dockerfile` 第 184–187 行注释说明 2D apt 包已移除，
     仅保留 `move-base-flex` 供 3D Support 兼容接口引用 `mbf_msgs/GetPathAction`。
   - Docker 镜像尚未重编：`ros1-slam:noetic-sim`（`a1a86ddd199a`，2 天前）与
     `ros1-slam:noetic-sim-builder`（`09e902991212`，12 天前）内仍物理安装
     `ros-noetic-dwa-local-planner`、`ros-noetic-teb-local-planner`、`ros-noetic-move-base`、
     `ros-noetic-move-base-flex`、`ros-noetic-move-base-msgs`、`ros-noetic-costmap-2d`、
     `ros-noetic-base-local-planner`、`ros-noetic-global-planner`、`ros-noetic-map-server`、
     `ros-noetic-nav-core`（`docker run --rm --entrypoint dpkg ros1-slam:noetic-sim -l` 实测）；
     需重建镜像才能从镜像层清除。
   - `local3d`/`local2d` 不是可执行算法：`manifest_local3d.json`/`manifest_local2d.json`
     声明 `type: local3d_test_double`/`local2d_test_double`、`test_double: true`，配套
     `fixtures/configs/local2d.yaml` 与 `fixtures/graphs/graph_2d*.yaml` 是框架夹具，保留用于测试。
2. **SCAN 壳包 + 上游是否应直接改造 scan-plan**
   - 仓内 `navigation/algorithms/planning/local/spatial/scan/` 是壳/适配包（launch/config/
     BT 桥脚本，无算法编译目标）；上游核心在仓外
     `third_party/navigation/vendored/30_3rd/`（ROS 包名 `scan_planner` 位于上游
     `plan_manage/` 目录，另有 `plan_env`、`path_searching`、`bspline_opt`、`traj_utils`、
     `elevation_mapping`、`message_logger`），按第三方原样复制、不改上游。壳包通过
     `launch/scan_bt_nav.launch` 做 BT 桥接（`/scan_planner/goal`、`/global_path/status`、
     `/robot/scan/arrived→/nav/bt/arrived`）。结论：当前是“上游原样 + 项目壳包适配”口径，
     未把上游改造成项目直用；如需改上游需另立任务并登记第三方例外。
3. **Docker 工作空间是否迁移到 /data**
   - 是：仓库 `workspaces` 与 `/data/ros1-slam/workspaces` 为同一 bind mount 目录
     （stat device/inode 相同：`66311/12320770`）；compose 仍以 `../workspaces` 挂到容器内
     `/opt/ros1-slam/workspaces:ro`。
   - 但容器内 `/opt/ros1-slam/ws/{build,devel,install,.profiles/x86_sim}` 仍是 Docker named volumes
     （`ros1_x86_sim_*`，位于 `/var/lib/docker`），尚未迁移到 `/data`。
   - 仓库根另有未跟踪旧拷贝 `workspaces.old-20261217-014447/`（约 111G），本卡未动。

## 5. 证据索引

- `tests.txt`、`overlay_build.txt`、`build_plan_x86.json`、`build_plan_robot.json`
- `pct_mcl_probe_final.json`、`pct_mcl_goal_final.json`
- `far_mcl_probe_fixture.json`、`far_mcl_goal_fixture.json`
- `far_mcl_probe_alt.json`、`far_mcl_goal_alt.json`、
  `far_mcl_probe_alt_pass.json`、`far_mcl_goal_alt_pass.json`
- `far_launch.log`、`live_localization_snapshot.txt`

## 6. 2026-12-18 FAR 旧官方案例失败作废（T-20261218-09）

- 按主理人 2026-12-18 授权：FAR + mcl_3dl + `local_native` 旧官方案例（地图单格空洞 FAIL）及
  同轮默认超时失败尝试全部作废；`far_mcl_probe_fixture.json`、`far_mcl_goal_fixture.json`、
  `far_mcl_probe_alt.json`、`far_mcl_goal_alt.json` 与旧 `far_launch.log` 已物理删除，不再作为验收依据。
- 补充直线任务 PASS 证据 `far_mcl_probe_alt_pass.json` / `far_mcl_goal_alt_pass.json` 与
  PCT+MCL PASS 证据保留；FAR 现行官方评测改用 FAR+SCAN（M1 官方 goal）口径，见
  `../00_v9.1_CONSOLE_CLEANUP_2026-12-18/` 与 R5-01 结果矩阵。
