# gazebo_sim（SIM 仿真域·测试台本体）

> 最新更新时间：2026-12-20 CST。现行规划见仓库[v9.1 正式计划书](../../../../../note/计划书v9.1/README.md)；本次补写统一测试场 `test_yard.world`（8 件单资产同场，`stairstudy.launch` 默认）与 NIST 单夹具口径（原 `nist_stairs_120` 降 legacy 按需对照），历史指标仍只适用于各原记录。

**统一索引头**（模块导航；职责以本轮源码核对与原运行范围为准）
层 `gazebo_sim`（仿真域，自 2026-11-14 起在 `subprojects/simulation/ws/src/`）｜ 角色 `SIM 仿真域（测试台本体）` ｜ Gazebo 世界、机体仿真描述、推进插件、M2 判据载体与全部仿真侧验收件都在这里；另含楼梯可行性离线预检旁路。
**全局索引**：`ws/README.md`（工作区定位图·红线速记·调用姿势）｜ `note/进度/00_总览.md`（版本成果与版本差异）｜ `note/进度/01_批次.md`（历史批次审计定位）｜ `.ai`（当前任务与交接）｜ `note/04_配置改动diff.md`（哪些改动被许可）｜ `note/07_判据载体代际对照表.md`（判据载体代际现值）｜ `note/05_复验作业单.md`（验收纪律 A–F 段）
**路径读法**：本表一律以 `subprojects/simulation/ws/src/` 为根（如 `gazebo_sim/verify/m2_smoke.sh`）；容器内为 `/opt/ros1-slam/subprojects/simulation/ws/src/`；以 `note/`、`data/`、`scripts/` 开头的以仓库根为起点；`/xxx` 形如 `/cmd_vel` 的是 ROS 话题名不是路径。

本包速查：

> **容器口径**：`sim`（headless，容器内 Xvfb）与 `sim-viz`（宿主 X/GUI）共用 11313/11345，
> **一次只起一个**；首次 `--build`、之后 `--no-build`，启动/自检/排障见
> [`docker/README.md`](../../../../../docker/README.md)。端口被占时先
> `docker compose --profile viz stop sim-viz`；容器 Up 但无端口则
> `docker compose --profile sim up -d --no-build --force-recreate sim`。

| 要做 | 位置 |
|---|---|
| 起世界 | `launch/m1_gazebo.launch`、`m2_gazebo.launch`（世界件本体 `assets/maps/worlds/m1_world.world`＝**红线件**，各跑取 `world_before.sha`／`world_after.sha`） |
| 仿真传感/建图/规划 | `launch/m1_mapping.launch`、`m2_mapping.launch`（默认 `estimator:=super_lio`，加载 `config/super_lio_sim.yaml`；显式 `estimator:=faster_lio` 保留对比入口）、`launch/lio_sim.launch`（默认 super_lio，显式 faster_lio 对比）、`m2_hdl.launch`、`m2_sim_base.launch` |
| 交互式 2D 导航（已退役） | 2D 交互/算法链已随 R3-06F 及后续残留清理移除；请使用下方 3D 入口 |
| 交互式 3D / 自建图导航 | `framework/nodes/app_runner.py --execute --interactive --rviz` + `framework/fixtures/rviz/nav3d.rviz`；自建图入口见 `map_from_pcd.py` 生成物 |
| 键盘建图（仿真 GT 位姿） | `scripts/mapping_recorder.py` + `scripts/keyboard_teleop.py`；RViz 用 `docker/rviz_mapping3d.rviz` |
| Console 建图自动行驶 | `scripts/mapping_drive.py`（仅 m1 走廊世界；`/sim/odom_gt` 闭环前进 2.5 m 后掉头，`mapping_save` 就绪后启动） |
| 机体描述（仿真实际用的） | `assets/robots/lite3/urdf/lite3_planar.urdf.xacro`——刚体盒子（只有 fixed 关节）＋雷达位置由 `lidar_z=0.34`、`lidar_pitch_deg=15` 与 `base_to_rslidar` 的 xacro 展开共同确定；参数不是旧固定 `0.38` |
| 推进插件源码 | `src/planar_drive.cpp`（dynamic 分支 `SetLinearVel`/`SetAngularVel` 保留接触；kinematic 回退 `SetWorldPose`；打戳统一 SimTime 的坑25 根除改点在此） |
| **判据载体** | `verify/m2_smoke.sh` ＋ `verify/m2_exitclean_lib.sh` ⇒ **改这两个＝代际加行**（现值见 `note/07_判据载体代际对照表.md`） |
| 批跑与自测件 | `verify/m2_batch_runner.sh`、`retake_driver.sh`、`v_m2_exitclean_selftest.sh`、`v_g35_branch_calibration.sh`、`v_b3_timebase_contract.sh`、`v_pose_source.sh`、`v_br_expect_negative_selftest.sh`、`v_rd_archive_selftest.sh`、`v_w3_terrain_design_contract.sh` |
| 统一测试场（Console 场景） | `assets/maps/fixtures/test_yard.world`（8 件单资产同场、2 列×4 行；`stairstudy.launch` 默认，`stairstudy` 栈启动）；由 `stairstudy/fixtures.py` 生成 |
| 离线预检夹具（不作 Console 页面选项） | `stairstudy/{fixtures,precheck,sweep,bandstudy}.py` ＋ `assets/maps/fixtures/stair_lab_*.world`（九件单变量/空控 Gazebo 夹具，含 blank 对照，仍可用 `world_file:=` 单件启动） |
| 探针小件 | `scripts/m2_tf_fresh.py`、`m2_cmd_relay.py`、`m2_pose_source_audit.py`、`wait_sim_clock.sh` |

**载体边界**：当前 M1/M2 xacro 默认 `driveMode=dynamic`，使用 `SetLinearVel`/`SetAngularVel` 的动态平面方盒；不是四足步态。`gazebo_carrier3d` 是另一种运动学载体，MuJoCo 接触执行见 [dynamics]( ../../../locomotion_lab/dynamics/README.md)。三者的执行和验收证据不能互代。传感器外参/扫描覆盖应取实际装配，不沿用早期 gen0 数字代表现态。

**当前驱动口径（R1109/R1113）**：URDF 实际 `driveMode=dynamic`；插件 beat 实测
cmd `.2→v_phy .199`、cmd `.5→w_phy .481`，z 稳定 `.11`。它是**动态平面方盒＋Gazebo 接触**，
不是 kinematic pose sink；仍无四足步态/接触状态估计。A5 同 lab 四例的 `reap` stdout 死锁
已在 R1113 修复（5/5、20/20 case VALID），测试台不再靠 500 s 外层 timeout。

## 说明

本 README 是新建件（文档批次）：包内此前无 README，内容以上表为准；进度与证据不在本目录，见 `note/进度/`。

## 完整两层规划测试世界

新增 [two_floor_nav](scenarios/two_floor_nav/README.md)：16×12 m室内、1.1 m上层平台、10级楼梯（级高0.11 m、踏深0.8 m、宽2 m）、护栏与家具障碍。world、精确支撑格、体积障碍、私有registry、四个task/app从同一几何定义生成，不依赖本机data/maps/registry.json，不下载额外模型。

默认命令只做离线配置/全局规划检查：`python3 -B scripts/sim/two_floor_nav.py --case upstairs`（从仓根执行）。实际运行使用同一入口的显式执行选项，按[场景说明](scenarios/two_floor_nav/README.md)登记窗口并通过窗口预检；上楼、下楼、楼上绕障和楼梯阻断均需过程trace验证。交付/运行证据见[场景记录](../../../../../note/进度/00_完整Gazebo规划场景_2026-11-06.md)。

这是已知几何地图与仿真真值定位的规划集成场景；载体为现有运动学可视箱体。世界有静态碰撞几何，载体不提供四足接触物理；不据此声称SLAM、完整全局走廊跟随、真实Lite3包络或四足步态通过。以下原NIST/demo/Hospital记录按各自历史范围解释。

## 交互式与自建图入口（R1116—R1121）

**技术面归属（先读）**：楼梯导航与 3D 导航是**同一技术面**，共用
`app_runner` + support_map + `support_planner` + `local_native` + `cmd3d_mux` +
`gazebo_carrier3d`，只是楼梯场景使用图上的 `step/slope` 边和踏面边界语义；
不是独立栈。2D 导航栈及其交互入口已随 R3-06F 及后续残留清理移除；3D 建图是产图环节；
四足物理/真机爬楼是另一执行面。下面 R1119 平层与 R1121 楼梯是同一 3D 栈的两个场景。

**world vs scene**：`m1_gazebo`／`m2_gazebo` 的参数是完整 `world:=...`（`assets/maps/worlds/*.world`），没有 `scene` 参数；
`stairstudy.launch` 默认 `world_file:=test_yard.world`（统一测试场：8 件单资产同场，2 列×4 行）；
九件单变量/空控 `stair_lab_*.world` 仍是离线预检/回归夹具，按需 `world_file:=stair_lab_*.world` 单件启动，
不再作为 Console 页面世界选项。`sim_scene.py --scene` 是运行中 spawn/delete 模型（glob 仅认 `stair_lab_*`，
不把 `test_yard.world` 当单场景），不换 world，也不更新静态导航图。它们是 **Gazebo SDF 世界/场景资产**，
不是 MuJoCo 地图，也不是导航 support_map；MuJoCo 走 MJCF/`make_stairs_xml` 生成链，不加载这些 world。

**楼梯级高统一口径（2026-12-20）**：除统一测试场 `test_yard.world` 外，项目自建 Gazebo 场景 `two_floor_nav`（`open`/`blocked`）与 `demo_two_floor.world` 的楼梯统一为单级高 **0.11 m**（10 级）；对应上层/夹层顶面随之为 1.1 m。统一测试场 `test_yard.world` 及其同源 `stairstudy` 单变量离线夹具 `stair_lab_*.world` 保留原多级高设计用于离线预检/回归；NIST 缩放件 `nist_stairs_120_s020x170` 是外部标准网格夹具（用于 P4/定位/集成对照），不在此次自建场景调整范围内，级高仍取原模型几何。

**换 scene 为什么存在**：9 个 `stair_lab_*.world` 场景是 `stairstudy` 离线预检的受控自变量（`fixtures.py` 头：验证「坡度与台阶高分不开『可上楼梯 vs 矮墙』，能分的是踏步深度＋周期性」）；统一测试场 `test_yard.world` 把 8 个非空单资产同场摆放（`2 列 × 4 行`，`blank` 空控不入场）供 Console/可视化一屏查看，不改变离线单变量结论。`stairs_easy/mid/steep` 扫踏步深与级高，`wall_h045/h080` 是等高、无踏步的负样本，`ramp_envelope/sidewall_envelope` 分别去掉竖直段／只改 y 向厚度，`blank` 是空控（区分「世界件没加载，静默退化成纯地面」与「加载了但几何不对」，两者点云读数极像），`stairs_blocked_mid` 是第 5 级临时障碍。换场景＝在同一世界、同一机器人位姿／传感器／光照／静态地图下只变一个几何变量，前后读数才能归因到布景。

**什么时候换（热插拔）**：感知／点云可行性预检、扫可判距离窗（`sweep.py` 的 8 个距离）、比较传感型号、Foxglove／gzclient 演示与截图、临时加撤障碍看局部反应。这些只看得见的模型，秒级切换、不重启 gzserver，适合扫 9 场景 × 多距离 × 多传感的组合。

**什么时候必须重启世界**：正式导航跑批、goal 选面、TF／可达性／代价图等判据依赖静态地图的场合。静态地图／support_map／代价图在启动世界时加载，不随 `--scene` 更新（R858:11、42）⇒ 用 `roslaunch gazebo_sim stairstudy.launch world_file:=...` 重启对应世界再判分（默认 `test_yard.world`；单变量复检传 `stair_lab_*.world`）。采证中途不要换场景，否则同一批数据混入两种几何、读数作废；开跑前先定死布景。`blank` 是故意摆的空景做对照，`--clear` 才是撤掉本工具放过的全部模型回到基线。

**NIST 链定位**：`nist_stairs_120_s020x170.world` + `nist_stairs_120_nav@1` + `app_runner` 是
**formal 前的受控回归/集成夹具**，用于验证局部台阶语义、地图死带、goal 选面、TF 和 3D 栈集成；
它**不签 A1—A7 formal**，也不代表四足物理步态或真机。R1121 的 39 点到 step5 是这条夹具的
scoped 读数，不是 formal/物理成功率。2026-12-15 起 Console 只展示缩放件 `nist_stairs_120_s020x170`
（唯一 NIST 世界/栈 `sim_nist_s020x170`）；原始 `nist_stairs_120.launch/world` 降为 legacy 按需对照，
无 Console 栈、不展示。

**Rich world 不是替代品**：多层室内 world 可用于感知/SLAM/演示，但视觉/碰撞网格不等于 support_map；
换世界后仍要声明地面/踏面、step 边、z 和足迹交叠，低台阶高度只是参数之一，还需 >0.18 m 的负控。
推荐 NIST/m1 做 formal 前回归，另开一个许可明确的多层 demo 世界；真机/物理四足不在本仿真线验收范围。
只验证 SLAM 时不需要 support_map/app/step 语义——这些是导航链的输入；09 演示线不消费它们。

**既有多层 world（旧演示线）**：已有受控两层 `demo_two_floor.world`（12×8 m 底层、1.1 m 上层、
10×0.11 m 楼梯、墙/家具特征），用于演示线 v1 的纯 SLAM survey；它**不是 rich 公开
多层建筑**，也没有 support_map/app 导航链。AWS Hospital 已做导入探针（R1124）：单层 182 模型、
两层 361、三层 540 可在 Gazebo 11 加载；R1125 大厅小环 + R1126 安全走廊 3 seeds 已跑单层 scoped，
两层/三层未跑；未接专用 launch/support_map。另有顶层世界 m1/m1_v2/NIST 缩放（原始 NIST 降 legacy 按需对照）
＋统一测试场 `test_yard.world`＋9 个单层 stairstudy 单变量离线夹具＋2 个 NIST 导入件；NIST 的 6 层
是楼梯支撑面，不是多层楼板；
`two_level_boxes` 只是地图契约夹具。m1/NIST/stairstudy 仍是 Gazebo 导航测试世界。

**演示线（09）**：丰富/多层公开 world 单独做 demo/scoped，用于建图、定位（SLAM）算法效果；
演示结果带截图/录包/指标，但不签 formal，也不代表 Lite3 物理通行；流程与指标见官网
「仿真与界面 → 09 演示线」。v0 已跑通 `m1_world_v2` + faster-lio vs GT：20 s / 0.25 m/s，
translated xy mean **9.5 mm**、max **22.7 mm**，rigid yaw mean **5.3 mrad**；单次 scoped，
只测 SLAM，不跑导航/运动学。证据 `note/进度/v8/M5/26-11-03/evidence/R1122/`；AWS Hospital
先做导入探针（R1124），R1125 已跑大厅小环 scoped；R1126 实时 LiDAR 发现该环 min clearance
0.168 m（不合格），改跑 y=-8 安全走廊。两层/三层未跑，rich 多层仍不是正式 demo 世界。v1 受控两层
`demo_two_floor.world` + `demo_slam_survey.py`：35 s GT teleport survey，
恒定 yaw 版 translated xy mean **248.7 mm**、rigid yaw **2.4 mrad**；首轮 yaw 突变版
translated 409.9 mm／rigid yaw 2.97 rad 作为负例；LIO PCD 已留证。v2 AWS Hospital 单层大厅
（R1125）：8 m 小环、0.2 m/s、40 s GT teleport，3 次重复；translated xy mean
**0.355/0.451/0.460 m**、max **0.756/0.979/0.826 m**，z mean ~**0.138 m**，rigid yaw mean
~**10.1 mrad**；静止对照 **0.057 m**。v2b 安全走廊（R1126）：实时 LiDAR 先筛路径，R1125
大厅小环 min 0.168 m（9/41<0.35）不合格；改走 y=-8 走廊 3 条 8 m 段（safe A/B/C，min 0.52 m）；
translated xy mean **0.2695 m**、max **0.4175 m**，RPE trans **0.0423 m**、yaw **1.16 mrad**，
z mean **0.9713 m**、max 2.03 m；0 个 >1 s 间隔/xy>0.5 m 段。仍只测 SLAM，无 `/cmd_vel`、
无导航/运动学、非 formal。只验证 SLAM 时不需要 support_map/app/step 语义；
地图/楼梯语义缺口只影响 03 导航全链。

- **2D 交互（已退役）**：原 `roslaunch bringup interactive_2d.launch rviz:=true` 入口
  已随 R3-06F 退役删除（证据见 `note/进度/00_专题/00_v9.1_R3-06F_2D导航退役_2026-12-05/`）；
  现行 3D 主链入口为 `roslaunch bringup mode_sim_bt.launch`（见下表 3D 交互）。
- **3D 交互（预生成图）**：`app_runner.py --app .../nist_sensor_3d.yaml --execute --interactive --rviz`；
  RViz 显示 support surface、Lite3 和路径，Publish Point 选面。
  **这张卡本身只做 3D 导航**：固定预生成 `nist_sensor@2` 图、`localization.source=carrier`、
  默认 NIST 台阶世界，因此它自己不建图、不启动 faster-lio、也没有数据集/世界选择菜单；
  **这不等于仓库不能做**。选世界用 `m2_gazebo.launch world:=... model_path:=...` 或 app YAML 的 `carrier.world*`；
  建图见 §4.7/§4.8；LIO 定位需 `nist_sensor_3d_lio.yaml` + 另起 faster-lio 源。
- **键盘建图 → 自建图 3D 导航（R1119）**：
  `m2_gazebo.launch gui:=true` + `mapping_recorder.py` + `rviz_mapping3d.rviz` +
  `keyboard_teleop.py`（四个独立进程）；记录器用 `/rslidar_points` + `/sim/odom_gt`
  写 PCD，再由 `nav_platform/framework/tools/map_from_pcd.py` 生成 support_map/app/task，
  最后 `app_runner.py` 用自建图起 3D 交互导航。完整命令见 `docker/README.md` §4.7。
- 端口：2D/建图 11313/11345；3D app 11537/11538；`sim` 与 `sim-viz` 一次只起一个。
- 边界：R1119 是**仿真 GT 位姿建图**，不是 LIO/SLAM；自建图目前是一层平地支撑面，
  导航载体是 `app_carrier` 运动学箱体，不是四足物理步态/真机。
- **导入 NIST 世界（R1120）**：`m2_gazebo.launch world:=... model_path:=... spawn_*:=...`
  可带 Lite3 进导入世界；键盘采点/RViz 3D 点云可跑，但地面遥操看不到上层踏步。
- **声明 NIST 楼梯导航（R1121）**：对声明图跑 `inflate_support_map.py --margin .20`
  生成 `nist_stairs_120_nav@1`，再用 `app_runner.py --app
  .../nist_stairs_120_nav_v1_app.yaml --execute --interactive --rviz`；
  点 step5 后全局 39 点、局部 `arrived`、载体 `(0.075,1.275,0.890358)`，app 六项 checks 全 true。
  局部规划把声明台阶的下一踏面当可跨越边界（真低顶仍拒绝），并把 tick 调到 1.2 s、
  max_step .30 m、wall watchdog 90 s。详见 `docker/README.md` §4.8。
- 边界：R1121 仍是 `app_carrier` 运动学箱体 + 声明支撑面外扩，不是键盘建图直接产出的
  完整楼梯图、不是四足物理步态/真机；平层 m1 的 §4.7 链不受影响。

原 2D 交互编排入口已随 R3-06F 退役删除；旧入口由 Git 历史追溯，不保留反向 include 代理。
