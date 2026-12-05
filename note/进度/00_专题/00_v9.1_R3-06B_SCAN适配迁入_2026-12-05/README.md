# R3-06B lite3_scan 壳包迁入 SCAN 组件根（2026-12-05）

任务卡：`T-20261205-19`（plan_id `R3-06B`），基线 `36da94f7`，前置 `T-20261205-18`。
组件归属依据：用户 2026-12-05 目标改道——SCAN 为与 Local Native 并列的空间局部规划器，
组件根为 `navigation/algorithms/planning/local/spatial/scan`；语义桥不归本包（按 R3-03C 纠正归 `navigation/algorithms/perception/semantic/`）。
迁移依据：`note/计划书v9.1/施工计划.md` 覆盖段（Local Native/TEB/SCAN 及内部依赖）。

## 1. 落位与旧目录退出

- 迁入链：`ws/src/40_navigation/lite3_scan` →（过渡落位 tracking，已撤销）→ **最终** `navigation/algorithms/planning/local/spatial/scan`。
- 53 个跟踪文件，git 重命名记录完整；旧目录 `ws/src/40_navigation/lite3_scan` 已不存在（无 `__pycache__` 残留，盘上 53 件 = 索引 53 件）。
- 新根即包根：`package.xml`、`CMakeLists.txt`、`launch/`（3 件）、`scripts/`（4 个节点）、`verify/`（36 件工具/探针）。
- 构建规划解析到最终路径：代际 `src/lite3_scan -> ../../../../../../navigation/algorithms/planning/local/spatial/scan`。
- ROS 包名保留 `lite3_scan`（package.xml），launch 中 `$(find lite3_scan)` 与 `pkg="lite3_scan"` 引用不变。

## 2. 上游来源与版本记录

- 上游项目：SCAN-Planner <https://github.com/wuyi2121/SCAN-Planner>
- 本仓上游核心：`ws/src/30_3rd/` 的 `plan_manage`（ROS 包名 `scan_planner`，`version 0.0.0`）、
  `plan_env`、`bspline_opt`、`path_searching`、`traj_utils`；`elevation_mapping`、`message_logger` 为其依赖。
- 上游源码原样保留、不修改；本包只承载项目侧 launch、参数、桥接与验证入口
  （goal→`/scan_planner/goal`、cmd_vel 安全网、观测/中继/到达监测）。

## 3. 路径引用闭包（旧路径清零）

仓库代码面（`navigation ws/src scripts tooling docker subprojects`）对 `40_navigation/lite3_scan` 与
过渡位 `algorithms/tracking/lite3_scan` 的引用：**均为 0**。

同步文件（全部仅替换路径字符串）：

- `navigation/platform/nav_platform/registry/data/manifests/manifest_local_planner_lite3_scan.json:29`（uri）
- `navigation/platform/nav_platform/registry/data/provenance_core.json:27`（source）
- `navigation/platform/nav_platform/configs/lite3/SENSOR_ODOMETRY_INVENTORY.md`（行内路径）
- `ws/src/30_perception/deeprobotics_local_height_map/launch/height_map_mini.launch`（注释中的静态防线路径）
- `ws/src/60_safety/lite3_safety/verify/v_mux_sources.sh`（L7 输入清单）
- `scripts/verify/syn_face.txt`、`pyst_face.txt`、`v_deferred_clause_scan.sh`、`vcc_known_findings.tsv`（门面/静态扫描清单）
- 迁入包内 17 个 `verify/*.sh` 的自引用
- 扩围登记（工作笔记已记）：`subprojects/simulation/ws/src/lite3_gazebo_sim/verify/retake_driver.sh`（3 处，纯路径）

门面一致性：写死门面条目数迁移前后不变——SYN **91**、PYST **68**；派生式已加入迁入目录，
实际执行 `v_sh_py_syntax.sh` / `v_py_static.sh` 均 PASS（`r306b_gate_syn_pyst.log`）。

## 4. 安装可运行性修正

迁移验收发现既有安装形态的缺陷：`install(DIRECTORY scripts ...)` 把节点装到 `share/lite3_scan/scripts` 且权限 644，
`rosrun` 报 "Found ... but they're either not files, or not executable"，launch 的 `type=` 节点在安装态不可执行。

本卡在包根 `CMakeLists.txt` 增加：

```cmake
catkin_install_python(PROGRAMS
        scripts/scan_arrival_monitor.py
        scripts/scan_bt_bridge.py
        scripts/scan_cloud_ground_filter.py
        scripts/scan_cloud_ground_segment.py
        DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
```

使四个 ROS 入口安装为可执行副本（`install/lib/lite3_scan/`），share 仍保留 launch/scripts 供 `$(find)` 路径读取。

同批安装态核查发现两处链路级缺口（非本包引起，属既有安装形态缺陷，已按扩围登记）：

- `lite3_bringup`：仅有 `catkin_package()`，`scan_nav_sim.launch`/`scan_bt_nav.launch` 不在安装态 share，`$(find lite3_bringup)/launch` 解析失败。
- `lite3_safety`：仅有 `catkin_package()`，`60_safety.launch`、`config/cmd_vel_mux.yaml` 与 `scripts/safe_cmd_vel_mux.py` 均未安装。

修复（仅新增安装规则，不改运行语义）：

```cmake
# lite3_bringup
install(DIRECTORY launch DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})

# lite3_safety
catkin_install_python(PROGRAMS scripts/safe_cmd_vel_mux.py
        DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
install(FILES scripts/velocity_limit.py
        DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
install(DIRECTORY launch config DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})
```

`velocity_limit.py` 一行是 SCAN 坡道探针暴露的第二个缺口：`safe_cmd_vel_mux.py:20`
`from velocity_limit import clamp`，而 `catkin_install_python` 只安装入口脚本，
安装态启动报 `ModuleNotFoundError: No module named 'velocity_limit'`。该行按同类安装规则修复登记扩围。

## 5. 构建与安装代际

最终验收代际：`56bcc757e62811b924ae2c4c2c8740bb697dab884d06b0cd1e8552b14162c16a`
（`workspaces/navigation/x86_sim/x86_64/<build_key>/`，含 build/devel/install/src 与 identity.json）。

- 一次性 builder 容器全量构建：`BUILD_RC=0`，`install.ready.json` 于 2026-12-05 19:16 落盘。
- 指纹（均可由证据文件复算）：
  - identity.json sha256 = `ace7dfdd9c94bd90786313d8e9f8bb4cc2646bc3e39c9110ba4ede705c0121b7`
    （install.ready 内 `identity_sha256` 同值）
  - install.ready.json sha256 = `6ff08752115816717cd3d7b79b74986f50cbfdaa5cba758c6f054813d1514cae`
  - `setup_sha256` = `42e35f97…`，`python_inventory_sha256` = `1c242967…`，profiles_sha256 = `12d749f0…`
  - 构建日志 r306b_build2.log sha256 = `78ceb99b3d0feea784e2ddf89f68a822063e749e83029819f31782bb7d558a8a`
- 安装树关键项（r306b_install_tree.txt，165 行）：
  - `install/share/lite3_bringup/launch/{scan_nav_sim,scan_bt_nav}.launch` 存在（§4 新安装规则生效）；
  - `install/share/lite3_safety/{launch,config,package.xml}`、`install/lib/lite3_safety/safe_cmd_vel_mux.py`（可执行）
    与 `install/lib/lite3_safety/velocity_limit.py`（§4 第二个修复生效）；
  - `install/lib/lite3_scan/` 四入口 `-rwxr-xr-x`；`install/lib/scan_planner/` 五个二进制（scan_planner_node、
    closed_loop_controller、open_loop_controller、go2_gait_publisher、go2_kinematic_sim）。
- 代际更替说明：本代际替代 `8dfaae12…`（其安装树通过 launch/config 修复已可启动空间组件，但缺
  `velocity_limit.py`，safety mux 一启动即 `ModuleNotFoundError`，SCAN 链不可用），亦替代更早的
  `2cf6de22…`（缺 launch/config 安装规则）。被替代代际身份与理由留底 `r306b_superseded_2cf6de22.txt`。

## 6. 无源码安装态运行验收

### 6.1 四组件加载路径与原生输出（无源码回退）

探针容器仅挂载 `workspaces`（只读）与 `/tmp`，source 目标代际 `install/setup.bash`，不挂源码/工作空间
（`r3_spatial_run2.sh` + `installed_runtime_probe.py`）。最终代际 `56bcc757…` 上复跑读数：
`r3_spatial_probe3_gen56bcc757.out`（`PROBE_RC=0`，见 `r3_spatial_run3_gen56bcc757.log`）；
旧代际 `8dfaae12…` 读数留档 `r3_spatial_probe2_gen8dfaae12.out` / `.json`（被替代，仅供追溯）。

- rospack 路径：`lite3_global_planning` / `lite3_global_far` / `lite3_local_planning` 均指向
  代际 `install/share/<pkg>`（Support 先单独启动并先于 FAR 就绪，不依赖 FAR 安装件）。
- 入口命中：`run_topic_node.py` / `run_global_far.py` / `run_local_ros_node.py` 的 `find_node`
  结果均为代际 `install/lib/<pkg>/…`。
- R3-03C 延续：`map_service.__file__ = <gen>/install/lib/python3/dist-packages/map_service.py`
  （`map_cache` / `map_router` 同），无源码回退。
- 原生输入输出（组件级）：
  - Support：`/v8_support_map` + start/goal → `/global_path` 6 点，末点 `[3.45, 1.95, 0.6]`，frame `map`。
  - FAR：mission + `/far/waypoint_tagged` → `/global_path` 2 点 + `/v8/local/waypoint_stream`
    （`type_id=v9.waypoint_stream/1`，`request_id=probe-far-ref-1`）。
  - Local：pose/goal/obstacles 心跳 → `/v8/local/trajectory`，`ok=true, reason=arrived`，
    `estimated_pose=[3.0, 2.0, 0.6]`。
  - 探针总判定 `ok=true`，PROBE_RC=0。

### 6.2 SCAN 坡道 navi_mode=3（安装态）

夹具限制（非本包引起）：第三方 `livox_laser_simulation` 的 `livox_points_plugin.cpp:53-55` 用编译期
`__FILE__` 拼 `<src>/../scan_mode/*.csv` 扫描图案路径。安装态代际的 `src/livox_laser_simulation`
符号链接指向 `subprojects/simulation/...`（本机 workspace 链接），无源码回退容器中该路径不存在，
点云不产出、faster_lio 无 odom。探针 runner 因此以只读方式挂载该 6 个 CSV 的 `scan_mode` 目录
（不挂任何源码）；组件本身仍全部从代际 install 加载。该夹具要求已登记于 runner 脚本注释。

探针脚本与 runner（哈希见 `r306b_source_sha256.txt` 第 2-3 行）：
`installed_scan_probe.py` 1fa5bec9…、`r306b_scan_run.sh` b80f67af…。

#### 6.2.1 取消停稳（实测：未停稳，标记待验并登记缺口）

取消轮（`RUN_MODE=cancel`，目标 `(3.6,0,0)`，行至中途发 `/v8/bt/cancel`，读数
`r306b_scan_probe_cancel.json`，sha256 `a912fd10…`）：

- 发取消前物理速度 **0.146 m/s**；取消后速度采样先升至约 0.22 再衰减，最低 0.001/0.02，
  但随后回升，**2 s 漂移 0.212 m、末速 0.2 m/s**，`stopped_verified=false`。
- `cmd_vel` 出现过 0.0（mux 短暂锁零），但未保持。
- bt_console 已连发 5 条 `v9.stop_request/1`（`reason=bt_cancel`，stop_seq 1-5），
  **无消费者、无 ack**（`bt_status_last` 为 `cancel_unacked`）。

根因（链路缺口，非 lite3_scan 迁移引起）：`scan_nav_sim.launch` 只 include
`m2_gazebo/m2_mapping/60_safety/70_scan/scan_bt_nav`；`60_safety.launch` 仅
`safe_cmd_vel_mux`+`liveness_m6`，mux 的 hold 唯一来源是 `/lite3/supervisor/hold`（SUP）。
`/v8/safety/stop` 的生产消费者是平台侧 `navigation/platform/nav_platform/framework/safety_bridge.py`，
只存在于 `graph_3d_*.yaml` 平台装配（3D 主链 R5 路径），本仿真 launcher 未含。

结论：**SCAN 停稳按目标要求标记待验**；缺口登记为「sim launcher 无 stop→hold 链路」，
由 R3-06 矩阵 safety/supervisor 切片（平台 graph 装配）承接复验，不在本卡扩围硬改运行语义。

#### 6.2.2 full 轮（参考跟随/注入避障：观测成立；全程到达：未达成，夹具 LIO 漂移）

同探针同 runner，`R306B_RUN_MODE=full`、目标 `(2.5,0,0)`，代际 `56bcc757…`。共三轮读数
（`r306b_scan_probe.json` 首轮、`r306b_scan_probe_full_attempt1.json`、
`r306b_scan_probe_full_run2.json` 最终轮；sha256 见 `r306b_scan_json_sha256.txt`），
三轮探针 `ok=false`，但目标要求的观测项均落地：

- 栈就绪与采样 Path：`stack_ready_s=19.8`、`rosnode=23`、`launch_rc=0`；
  `/initial_path` 11 点（首 `[-0.132,-0.055,0]`、末 `[2.5,0,0]`，frame `map`）；
  桥接 `/planning/bspline`→`/global_path` 120 采样（frame `camera_init`，首 `[-0.132,-0.053,0]`、
  末 `[2.5,0,0]`），`path_status={ok:true, points:120}`，BT `path_state=ready`、`planner_mode=signal`。
- 参考跟随/闭环：全程发出 6 条 B-spline（traj 1 起于 1.491 s、n_pos=24；随后 3/4/5/6 持续重规划），
  即 navi_mode=3 下闭环跟踪器消费外部参考并持续产出可行轨迹。
- 注入避障：路径 60% + 0.35 侧偏注入箱体后，新 B-spline 出现——首轮 `traj_id=2,n_pos=12`、
  attempt1 `traj_id=2,n_pos=6`、run2 `traj_id=2,n_pos=12`（起于 3.802 s）；
  最小机器人-箱体间距 0.665/0.353/0.396 m（首轮/attempt1/run2），未穿越注入体。
- 到达：未达成。首轮 `max_abs_y=8483.127`（LIO 发散；「物理倾覆」为依 beat 日志的推断，非直证）、attempt1 `max_abs_y=2797`、
  run2 `max_abs_y=0.951` 但前向漂移 `end_error_m=44.026`、`bt_outcome=''`。
- 判定：参考跟随、局部重规划、避障响应均有观测证据；**end-to-end 到达不作为本卡判据**，
  三轮失败均为夹具物理/LIO 退化（低速行走下 faster_lio 位姿漂移，非规划链缺陷；
  run2 的 beat 未见倾覆、仅前向漂移即 44 m）。缺口登记：ramp 夹具的里程计稳定性，
  由 R3-06 矩阵（平台 graph 装配 + supervisor/safety_bridge）复验时一并收敛。

## 7. 证据清单

| 文件 | 说明 |
|------|------|
| `r306b_pre_migration.txt` | 迁移前文件数、门面数、引用清单、逐文件 sha256 |
| `r306b_post_migration.txt` | 迁移后目录/计数/旧路径清零读数（最终布局） |
| `r306b_source_sha256.txt` | 迁入包 53 文件 sha256 + 运行器/探针脚本哈希 |
| `r306b_face_counts.txt` | 门面派生与写死清单、manifest/provenance 指向 |
| `r306b_gate_syn_pyst.log` | SYN 91 / PYST 68 PASS |
| `r306b_oldgen_exec_defect.txt` | 旧代际入口不可执行缺陷留底 |
| `r306b_build.log` / `r306b_build_rc.txt` | 前一代际全量构建日志与 RC（留档） |
| `r306b_build2.log` / `r306b_build2_rc.txt` | 最终代际 56bcc757 全量构建日志与 RC=0 |
| `r306b_generation_identity.json` / `r306b_install_ready.json` | 最终代际身份（sha 见 §5）与安装就绪 |
| `r306b_install_tree.txt` | 安装树与入口权限 |
| `r3_spatial_probe3_gen56bcc757.out` / `r3_spatial_run3_gen56bcc757.log` | 最终代际四组件无源码安装态探针（PROBE_RC=0） |
| `r306b_scan_probe_cancel.json` | SCAN 取消轮载体速度读数（未停稳，缺口登记见 §6.2.1） |
| `r306b_scan_probe.json` | SCAN 坡道安装态探针首轮读数（前版探针产出；LIO 发散，随本提交留档，sha 在清单末行） |
| `r306b_scan_probe_full_attempt1.json` | full 轮 attempt1 读数（注入后新 B-spline；LIO 发散） |
| `r306b_scan_probe_full_run2.json` | full 轮最终读数（参考跟随/注入避障成立；前向漂移 44.0 m，未到达） |
| `r306b_scan_json_sha256.txt` | 三份 SCAN 探针 JSON 的 sha256（可复算） |

## 8. 后续

- G2 safety/supervisor、G3 cmd3d/kinematic3d、G5 v8_msgs 等按 R3-06A 矩阵接续。
- `lite3_scan` 的运行语义未改：仍是 SCAN 独立进程壳（观测/中继/桥接），SCAN 核心仍在第三方 `scan_planner`。

## 9. 独立 L1 复核与订正（2026-12-05）

复核单元 `qoder-l1-63585e1b`（独立 session `1305ad14-ded6-4cee-854e-c8e961172bef`）
对 `df5751fb` 独立复算，总评 **PASS**，阻断 0、非阻断 6，报告见 `L1_复核_T-20261205-19.md`。
本文件按复核意见订正如下（均在 docs(verify) 提交内）：

- D1：首轮 `r306b_scan_probe.json` 已归档入本目录并补入 `r306b_scan_json_sha256.txt` 末行
  （sha256 `55ea71a7f52e…`），「sha256 见清单」对首轮自此成立。
- D2：§6.2.2 首轮最小间距笔误订正为 `0.665`（原 0.353 系 attempt1 值误植；方向为低估，结论不变）。
- D3：§1「盘上 53 件」为迁移快照时点读数；复核时点 67 件 = 53 跟踪件 + 2 个 `__pycache__` 下 14 个
  `.pyc`（gitignore，不入跟踪面）。
- D4：「物理倾覆」降格为「LIO 发散，倾覆为依 beat 日志的推断」。
- D6：`ws/README.md:54` 旧路径文档残留不在本卡作用域，列入 R3-06 后续文档同步项。
