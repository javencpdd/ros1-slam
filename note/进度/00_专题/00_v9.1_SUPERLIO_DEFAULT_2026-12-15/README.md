# T-20261215-09 · 默认 estimator 全量切 super_lio 与适配层存图

> 交接：`note/进度/00_专题/交接给qoder_仿真单一路径与super_lio全默认_2026-12-15.md` §2。
> 前置：`T-20261215-08`（仿真单一路径收敛 C）已完成并 L1 PASS；本卡基于该单一路径。
> 目标：所有默认 estimator 入口与 Console 主栈统一 `super_lio`；`super_lio_adapter` 项目侧存图，
> 接入 `mapping_save` 归档；显式 `faster_lio` 仅作对照；真机/ARM 实载仍 NOT_RUN；只 commit 不 push。

## 0. 结论

- **默认入口统一**：7 个 launch 的 `estimator` 默认改为 `super_lio`：
  `subprojects/simulation/ws/src/gazebo_sim/launch/{m1_mapping,m2_mapping,lio_sim}.launch` 与
  `navigation/robots/bringup/launch/{lio_mapping,mode_mapping,m2_mapping_sim,scan_nav_sim}.launch`
  （真机 `lio_mapping`/`mode_mapping` 默认走 `super_lio_adapter` + `bringup/config/mapping/super_lio.yaml`）。
  活面 `default="faster_lio"` 独立扫描 **0** 命中；保留的显式 `estimator:=faster_lio` 对比入口可用。
  `localization_compare.sim_lio_command` 默认改 `super_lio_adapter` + `super_lio_sim.yaml`。
  `gazebo_sim`/`bringup`/`scan` 的 `package.xml` 增 `super_lio_adapter` exec_depend。
- **Console 主栈统一并去重**：`subprojects/console/console/stacks.json` **13 栈**；`mapping_m1`、`scan_flat`、
  `scan_ramp`、`mapping_save` 默认 super_lio；删除同义 `mapping_m1_super`/`scan_flat_super`/`scan_ramp_super`；
  `world_registry.py --check` PASS（8 worlds, 2 maps, 9 stack bindings）；UI/README 文案同步（faster_lio 仅显式对比）。
- **适配层存图**：`super_lio_adapter/scripts/output_adapter.py` 在进程内累积经首帧重基的
  `/lio/cloud_world` 点（x/y/z/intensity），SIGINT/finally 原子写二进制 PCD 到 `pcd_save_path`；
  拒绝受管 `data/maps` 面；`launch/mapping.launch` 增 `pcd_save_path`/`pcd_voxel_size` 并恒设
  `/lio/map/save_map=false`；不依赖上游编译期 ROOT，**未改上游 `super_lio` 源码**。
- **安装代际**：x86_sim 重建 `build_key=c5587021ea144a9bdf8332343fa2158b71fec82e5a8c50d6932756bcf354843f`
  （构建容器 exit 0；`install.ready.json` identity/setup/python inventory sha `3c5c6b29…`/`42e35f97…`/`e4be182d…`）；
  源与安装的 super_lio_adapter launch/output_adapter、`super_lio_sim.yaml`、7 个默认 launch、`a6_recovery_node.py`、
  `localization_compare.py` sha256 全同；`docker/.env`（ignored）`NAV_INSTALL_PREFIX` 指向本代际，
  `ros1-slam-sim` 按 compose 重建（无 `/opt/ros1-slam/sim_ws`），`verify_install.py` rc0。
- **实跑回归**：安装态容器 `m2_smoke.sh stageA` PASS（10/0，posesrc `/super_lio_output`，drift 0.487、点云 10.0Hz、
  IMU 200Hz、飞点 0.0014、RTF 0.445）；`stageB` PASS（8/0，到达 13.88s、偏差 0.063m、pose 错误 0）。
  Console（sim-viz 源视图，agent 重启 PID 3106968）：`mapping_m1`/`mapping_save`/`scan_flat`/`scan_ramp` 默认
  super_lio 节点（`/super_lio_online` `/super_lio_output` `/velodyne_relay`，无 `/faster_lio_online`）；`mapping_save`
  停机经 adapter 导出并归档 `data/console/saved_maps/archive/map_20261215_224219.pcd`（61,488 点 / 983,996 B，
  finite true；日志 `saved PCD ... points=61488`），`data/maps` 根 PCD 0、registry 未改；`bag_record` 有效 bag；
  `loc_sim_hdl` 有读数但不宣称定位 PASS（R5-01 HDL 仿真发散阻塞在册）。显式 faster_lio 对照可运行。
- **门禁**：容器新前缀平台套件 6/6/2/31/13/20/16 全 OK；Console 宿主 43 passed、ops 7 passed、JS ALL PASS、
  Docker 11 OK、`world_registry --check` PASS、`check_console.sh` 仅既有 BT profile keys 基线红。
  `docs --check` 既有 `04 段数 560≠537`；`lint`、坑位预检读数见证据 `docs_lint.txt`、`pitfall_validate.txt`。

## 1. 验收表

| 判据 | 读数 / 证据 |
| --- | --- |
| 所有默认 estimator 入口统一 super_lio：`m1_mapping`/`m2_mapping`/`lio_sim`/`scan_nav_sim` 默认值；真机 `lio_mapping`/`mode_mapping` 默认走 `super_lio_adapter` + `super_lio.yaml`；活面 `default="faster_lio"` 零命中 | `code_checks.txt`：7 处 `<arg name="estimator" default="super_lio"/>` 列举；`active default=faster_lio grep` COUNT=0；`tests.txt`：`test_sim_backends` 6 OK（含 `test_default_estimator_entries_are_super_lio`）；`build_generation.txt`：安装态 launch 默认 super_lio、源/安装 sha 全同；`tests_console.txt`：Console 43 passed/JS ALL PASS |
| Console 主栈统一 super_lio 并去重：`mapping_m1`/`scan_flat`/`scan_ramp`/`mapping_save` 默认 super_lio；删除/合并 `*_super` 同义栈；若保留 faster 对照，命名 `*_faster_lio` 且标非默认，UI/README 文案一致 | `code_checks.txt`：`Console stacks count=13`、`super_suffix=[]`、`cmd_faster_lio=[]`、逐栈 cmd/label/list、`world_registry.py --check` PASS（8 worlds, 2 maps, 9 stack bindings）；`agent_smoke.txt`：重启后 `/api/health` stacks=13、`/api/stacks` 13 栈标签、HTTP 200；`runtime_mapping_m1.txt`/`runtime_mapping_save.txt`/`runtime_scan_flat.txt`/`runtime_scan_ramp_bag.txt`：实际启动默认 super_lio；Console README/UI 文案同步（HEAD 既有 `scan_fasterlio.pcd` 证据底图名与 note 历史不改） |
| super_lio 存图在适配层实现：`super_lio_adapter` 导出 PCD 并接入 `mapping_save` 停止归档到 `data/console/saved_maps/archive`；不依赖上游编译期 `save_map`，不写 `data/maps` 正式面；必要时改上游逐条回填 PROVENANCE §2 | `code_checks.txt`：`super_lio upstream untouched`（`git diff --stat navigation/algorithms/mapping/super_lio` 空）、`data/maps untouched`/`root_pcd=0`；`build_generation.txt`：安装态 `super_lio_adapter/launch/mapping.launch` 含 `pcd_save_path`、`/lio/map/save_map=false`，`output_adapter.py` 源/安装 sha `fd23c823…`；`runtime_mapping_save.txt`：`/super_lio_output` armed，停机消息 `stopped；saved data/console/saved_maps/archive/map_20261215_224219.pcd`，PCD 61,488 点 / 983,996 B、头 `FIELDS x y z intensity`/`DATA binary`、finite true；`runtime_logs/mapping_save.log`：`[super_lio_output] saved PCD: ... points=61488 bytes=983996` |
| 实跑回归：m2 stageA/stageB、scan_flat/scan_ramp 默认 super_lio、mapping_m1、mapping_save（默认 super_lio 产出 PCD 并在 Console 可见）、bag_record、loc_sim_hdl 受影响项有读数；默认节点为 super_lio，无 faster_lio_online | `runtime_m2_stageA.txt`：PASS 10/0、posesrc `/Odometry` Publisher `/super_lio_output`、drift 0.487≤0.5、rate_pts 10.0、rate_imu 200.0、fly 0.0014、RTF 0.445、退净三面 PASS；`runtime_m2_stageB.txt`：PASS 8/0、到达 13.88s、偏差 0.063m、pose 错误 0；`runtime_mapping_m1.txt`：节点 `/super_lio_online` `/super_lio_output` `/velodyne_relay`、faster_lio_online=0、`/Odometry` frame `camera_init→body`、10.128Hz；`runtime_mapping_save.txt`：cloud_registered `frame_id=camera_init width=495 point_step=32 fields x/y/z/intensity`、hz 7.481、PCD/归档、data/maps 根 0；`runtime_scan_flat.txt`：默认 super_lio 节点、`/Odometry` 8.692Hz、`/nav/local/pose` 9.310Hz、BT `NavigateWithPlanner/RUNNING`；`runtime_scan_ramp_bag.txt`：默认 super_lio 节点、`/Odometry` 8.384Hz、`/nav/local/pose` 9.122Hz、bag 4.0s/1660 条（`/Odometry 34` `/nav/local/pose 34` `/rslidar_points 34` 等）；`runtime_loc_sim_hdl.txt`：`/hdl_odom` 8.355Hz、`/hdl_odom_gated` 8.687Hz（仅启停/话题观测，R5-01 HDL 仿真发散阻塞在册，不宣称定位 PASS）；`runtime_logs/*.log` 归档；`agent_smoke.txt` 13 栈 |
| 保留的显式 faster_lio 对照入口可运行（或删净无残留）；真机/ARM 实载 NOT_RUN 与安全边界在文档/证据写明，不宣称真机已验证 | `runtime_faster_contrast.txt`：新代际 `roslaunch gazebo_sim m2_mapping.launch estimator:=faster_lio` 起 `/faster_lio_online`，`/Odometry` `average rate: 10.026`、frame `camera_init→body`、super_lio 节点 0；关停宽限时 `left_proc_count=2`（退出中），`post shutdown verification` 为 `left_proc_count=0 (procs_clean)` 且 `ports_11311_11312_11313_11345_free`；`code_checks.txt`：保留显式对照入口注释/调用列表；本卡未做真机/ARM 实载（见 §5 披露） |
| 不新增 v8 命名；所有变更基于 T-08 单一路径；`note/04` 追加；证据落 `00_v9.1_SUPERLIO_DEFAULT_2026-12-15`；L1；只 commit 不 push | `code_checks.txt`：`paths_added_with_v8=0`、`paths_modified_with_v8=0`、`added_lines_v8=0`；`git diff` 修改面均基于 canonical 路径（无旧 `sim_ws`/`V8_SIM_ROOT` 新引入）；`note/04_配置改动diff.md` 尾部 T-09 段；本目录证据；L1 独立报告归档于本目录；只本地 commit 不 push（提交/未推送数见本轮收口回执） |

## 2. 改动文件

- **平台/脚本/配置**：`super_lio_adapter/scripts/output_adapter.py`（项目侧 PCD 累积 + SIGINT/finally 导出 + 原子写 + 拒绝 `data/maps`）、
  `super_lio_adapter/launch/mapping.launch`（`pcd_save_path`/`pcd_voxel_size`、恒 `save_map=false`）、`super_lio_adapter/README.md`；
  `faster_lio_adapter/README.md`；`gazebo_sim/launch/{m1_mapping,m2_mapping,lio_sim}.launch`、`gazebo_sim/config` 不变、
  `gazebo_sim/package.xml`、`gazebo_sim/README.md`、`gazebo_sim/verify/{m1_smoke,m2_smoke}.sh`（清理/Stage C 显式对照）；
  `bringup/launch/{lio_mapping,mode_mapping,m2_mapping_sim,scan_nav_sim}.launch`、`bringup/package.xml`、`bringup/README.md`、
  `bringup/config/mapping/super_lio.yaml`；`scan/package.xml`、`scan/verify/scan_locloss_probe.py`；
  `nav_platform/framework/localization_compare.py`、`smokes/demo_slam_survey.py`、`tests/test_sim_backends.py`、
  `configs/robot/SENSOR_ODOMETRY_INVENTORY.md`；`scripts/verify/m2_loc_loss_trigger.py`、`m2_loop_runner.sh`、
  `scripts/mapping/README.md`、`navigation/README.md`、`docker/restart_slam_clean.sh`。
- **Console**：`subprojects/console/console/stacks.json`、`world_registry.json`、`agent.py`（docstring）、`ui/console.html`、
  `test_agent_contract.py`、`test_mission_events.js`、`subprojects/console/README.md`、`console/README.md`。
- **文档/证据**：`note/04_配置改动diff.md` T-09 段；`note/开发避坑指南/04_算法与路径映射.md`；本目录证据与 L1 报告。

## 3. 测试与门禁读数

- 容器（新安装前缀 c5587021…）：`tests.txt`：`test_sim_backends` 6 OK、`test_localization_compare` 6 OK、
  `test_demo_slam_survey` 2 OK、`test_framework` 31 OK、`test_asset_paths` 13 OK、`test_navigation_app` 20 OK、
  `test_app_carrier_mode` 16 OK；`build_generation.txt`：`verify_install.py` rc0。
- 宿主 Console/ops：`tests_console.txt`：Console 6 套 43 passed；ops `test_world_registry` + `test_world_scenes` 7 passed；
  `node test_mission_events.js` ALL PASS；`docker/test_build_entrypoints.py` 11 OK；语法检查（改动 `.sh` `bash -n`/`.py` `py_compile`）全 OK；
  `world_registry.py --check` PASS（8 worlds, 2 maps, 9 stack bindings）；`two_floor scene.py` `{"ok": true, "changed_or_missing": []}`；
  `check_console.sh` 仅既有 `FAIL BT config profile keys`（基线，非本卡引入；rc=1，`tests_console.txt`）。
- 文档门：`docs --check` 既有 `04 段数 560 ≠ 期望 537`（rc=9，本卡追加后；未改 scope 外 `scripts/ops/compile_notes.py`）；
  `lint` 快照（`docs_lint.txt`）：范围 727 份 md、断链 41、孤儿 571、戳失真 24、空件 0（rc=5，既有基线；
  独立 L1 r1/r2 报告归档后 md/孤儿各累计 +2：r1 随本订正提交、r2 随文档提交）；
  坑位预检 `pitfall_preflight.py validate --task T-20261215-09 --require-reviewed` `[ok]`（`pitfall_validate.txt`）。

## 4. 运行读数摘要

| 项目 | 读数 | 证据 |
| --- | --- | --- |
| m2 stageA（安装态） | PASS 10/0；posesrc `/Odometry` Publisher `/super_lio_output`（无 odom 族）；drift 0.487m≤0.5、gt_drift 0.487、rate_pts 10.0Hz、rate_imu 200.0Hz、fly_ratio 0.0014、rtf_motion 0.445；退净端口/身份/进程三面 PASS | `runtime_m2_stageA.txt`、`runtime_logs/m2_stageA/` |
| m2 stageB（安装态） | PASS 8/0；全部门控 PASS；到达 `reached` 13.88s、dev_odom/dev_gt 0.063m≤0.35、pose 错误 0；退净三面 PASS | `runtime_m2_stageB.txt`、`runtime_logs/m2_stageB/` |
| `mapping_m1`（Console） | 节点 `/super_lio_online` `/super_lio_output` `/velodyne_relay`；`/Odometry` frame `camera_init→body` 10.128Hz；无 faster_lio_online | `runtime_mapping_m1.txt`、`runtime_logs/mapping_m1.log` |
| `mapping_save`（Console） | 默认 super_lio；停机归档 `data/console/saved_maps/archive/map_20261215_224219.pcd`（61,488 点 / 983,996 B；头 x y z intensity 二进制；finite true）；日志 `saved PCD ... points=61488 bytes=983996`；`data/maps` 根 PCD 0、registry 未改；`/cloud_registered` width 495 point_step 32 | `runtime_mapping_save.txt`、`runtime_logs/mapping_save.log` |
| `scan_flat`（Console） | 默认 super_lio 三节点；`/Odometry` 8.692Hz；`/nav/local/pose` 9.310Hz；`/nav/bt/status` `NavigateWithPlanner/RUNNING` | `runtime_scan_flat.txt`、`runtime_logs/scan_flat.log` |
| `scan_ramp` + `bag_record` | 默认 super_lio 三节点；`/Odometry` 8.384Hz；`/nav/local/pose` 9.122Hz；bag `nav_2026-12-15-14-44-51_0.bag` 4.0s/1660 条（`/Odometry 34`、`/nav/local/pose 34`、`/rslidar_points 34`、`/nav/bt/status 17` 等） | `runtime_scan_ramp_bag.txt`、`runtime_logs/scan_ramp.log` |
| `loc_sim_hdl`（Console） | 启停成功；`/hdl_odom` 8.355Hz、`/hdl_odom_gated` 8.687Hz、frame `map→base_link`；仅启停与话题观测，**R5-01 HDL 仿真发散阻塞未解除，不代表定位 PASS** | `runtime_loc_sim_hdl.txt`、`runtime_logs/loc_sim_hdl.log` |
| 显式 faster_lio 对照（新代际） | `m2_mapping.launch estimator:=faster_lio`：`/faster_lio_online`，`/Odometry` `average rate: 10.026`、frame `camera_init→body`、super_lio 节点 0；停机后进程 0、四端口空闲 | `runtime_faster_contrast.txt` |

## 5. 披露与残余

- **真机/ARM NOT_RUN**：真机 `lio_mapping.launch`/`mode_mapping.launch` 仅做默认值/静态装配与 `package.xml` 依赖更新，
  **未做实机/ARM 实载验证**；不宣称真机已验证，安全授权边界不变。
- **语义标识保留**：`a6_recovery_node.py --backend-name` 默认 `faster_lio`、`m2_extrinsic_ab.py --estimator-mode`
  默认 `faster_lio`、`robot_extrinsics.json` 标定 Profile `estimator.mode=faster_lio` 属定位源/标定 profile 选择标识
  （非 estimator 启动入口），与 `localization_node.py` 的定位源枚举同源，本卡未改；其余 `faster_lio` 引用均为显式对比入口、
  历史证据、fixture 或旧组件 ID（`nav.fw.faster_lio` 等）。`code_checks.txt` 已逐项列出。
- **保留的旧对照口径**：`scripts/verify/m2_loop_runner.sh` 使用 C16 旧 lio_config，显式传
  `estimator:=faster_lio` 并给 `m2_loc_loss_trigger.py` 传 `--lio-node /faster_lio_online`；
  `m2_smoke.sh` Stage C 为保留旧 HDL 样张路径测试显式选 `estimator:=faster_lio`（默认仍 super_lio）。
- **镜像未重建**：本卡只重建 x86_sim 安装代际并重建 `ros1-slam-sim` 容器；沿用 T-08 披露：容器登录环境由
  `runtime_env.sh` 覆盖为新安装前缀（`build_generation.txt` 实读），静态 `.Config.Env` 仍含镜像期旧 `GAZEBO_*`
  `sim_ws` 路径（镜像 `a1a86ddd…` 未重建）。
- **构建日志截断**：后台构建包装命令在 600s 被工具超时截断（`/tmp/t09_build2.log` 停在 89%），构建容器继续完成，
  `docker wait` 返回 0，`install.ready.json` identity/setup/inventory 哈希与安装树齐全（`build_generation.txt`）。
- **范围外未改**：`localization_node.py` 定位源默认 `faster_lio` 属定位源抽象枚举（允许 `faster_lio|hdl|ndt`），
  本卡未改；`data/maps/collections/.../scan_fasterlio.pcd` 为旧采集证据底图名，不改受管地图面。
- **残余默认路径**：`m2_mapping.launch` 的 `pcd_save_path` 默认仍为旧 `/home/ros1-slam/data/maps/lite3.pcd`，
  但 `pcd_save` 默认 false、super_lio 适配层拒绝 `data/maps` 路径，Console `mapping_save` 显式传
  `data/console/saved_maps/mapping_save.pcd`；实际运行不写受管面（L1 r1 F-06 观察）。
- **R5-01**：`loc_sim_hdl` 只证启停与话题；R5-01 出口未达不变。`two_floor` 运行级阻塞属 T-08，本卡未改判据载体。
- **证据环境**：Console 实跑使用 `ros1-slam-sim-viz`（源视图 `/outws`，devel 已 build）与宿主 agent
  `127.0.0.1:8780`（PID 3106968）；容器内临时 roscore 11312 在本轮实跑后已停止清理；sim-viz 无 init 导致已停栈
  `roslaunch` 僵尸进程（`ps` defunct，不影响状态/端口）；`m2_smoke` 在 `ros1-slam-sim`（init=tini）新安装前缀执行，
  退净三面 PASS。

## 6. 证据清单

`README.md`、`code_checks.txt`、`build_generation.txt`、`tests.txt`、`tests_console.txt`、`agent_smoke.txt`、
`runtime_mapping_m1.txt`、`runtime_mapping_save.txt`、`runtime_scan_flat.txt`、`runtime_scan_ramp_bag.txt`、
`runtime_loc_sim_hdl.txt`、`runtime_m2_stageA.txt`、`runtime_m2_stageB.txt`、`runtime_faster_contrast.txt`、
`runtime_logs/`（`mapping_m1.log`、`mapping_save.log`、`scan_flat.log`、`scan_ramp.log`、`loc_sim_hdl.log`、
`m2_stageA/*`、`m2_stageB/*`）、`docs_lint.txt`、`pitfall_validate.txt`、L1 独立复核报告（本目录归档）。
