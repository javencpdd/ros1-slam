# 全仓去 v8/lite3：话题名与组件 ID 改名（T-20261215-04，2026-12-15）

> 总说明书 §6。话题 `/v8/`→`/nav/`、`/lite3/`→`/robot/`；组件 ID `v8.`→`nav.`
> 并去 `lite3_/_lite3`；manifest/fixture 文件名与 registry 同步；不设旧名别名/relay，
> 历史 note 零回改。

## 0. 结论

- 话题：`/v8/` 2400 次、`/lite3/` 159 次、`/v8_*` 279 次（git grep -o 规范口径，改前提交 3bc88d3a）；
  复扫 `/lite3/`、`v8.*` 组件 ID 均 **0**；`/v8/` 余 122 次、`/v8_` 余 27 次全为历史路径引用
  （`note/进度/v8/`、`00_专题/v8_map_loc_*`、`ws/src/.../v8_*`），见 §5 与 `residual_scan_final.txt`。
- 组件 ID：865 次 `v8.*` 及 6 个 lite3 专用 ID 全部对表（`nav.fw.carrier|robot|safety_mux`、
  `nav.odometry.slam`、`nav.global_localization`、`nav.safety_arbiter`、`nav.simulator.gazebo`）；
  11 个 manifest/fixture 文件随 ID 改名（`mapping_table.md` §2/§3）。
- 回归：x86_sim 增量 `--install` **rc=0（544 targets）**；宿主 10 套件 + 算法/地图/接口 16 面
  通过（失败项均为 HEAD 基线同集，见 §4）；m2 smoke **stageA PASS 10/0**、**stageB PASS 8/0**
  （BT 链在新话题下闭环 + 到达）；安全链静态读写者表＋`navigation_safety` **201 passed**。
- 真机三图 `cli check` 全 `ok:true`（新 digest）；lint 断链 40 基线。

## 1. 验收表

| 判据 | 读数 |
| --- | --- |
| 话题改净（参数默认值/launch/manifests/graphs/配置/测试/探针/活文档），无回落/别名 | 改前 2400+159+279 次；复扫 live 面 0（历史路径引用白名单，`residual_scan_final.txt`）；不设别名 |
| 组件 ID `v8.`→`nav.` 去 lite3；manifest/fixture 文件名与 registry 同步 | 对表 `mapping_table.md` §2/§3；registry 13 清单 id 全 nav.*；套件见 §4 |
| 安全链专项：各路径有真实写者/读者 | `safety_chain.txt`（12 话题逐条读写者）；m2 stageB 就绪门全 PASS；`tests_safety.txt` 201 passed |
| 旧名扫描清零；对照表落盘；manifest ports/namespace 与 graph 校验 | 0（白名单见 §5）；`mapping_table.md`；三图 `graph_check.txt` ok:true |
| x86_sim 构建；框架/图/SCAN/取消/BT 回归；端到端 smoke | `x86_build2.log` rc=0/544；套件见 §4；m2 `m2_stageA.log` 10/0＋`m2_stageB2.log` 8/0；SCAN 入口 `launch_nodes.txt` 静态展开通过 |
| 活文档同步；历史零回改；note/04 登记；只 commit | 避坑指南 04/Runbook/架构/README/configs 活页同步；`note/05`、`note/计划书` 历史面未动；note/04 已追加；lint 40 基线（现跑 41 为归档报告内联引文，见 §4） |

## 2. 关键改动面

- 全仓活面规则替换命中 500 文件（细分见 `mapping_table.md`；本卡提交 577 项＝M516/A50/R11）；`regression.py`/`composer`/`adapters`
  的 ID 常量与测试期望同步；`port_truth.json`/`port_conformance.py` schema 改 `nav_port_truth/v1`。
- T-03 漏面补完（同源披露）：可执行名 `v8_global_planner.py/v8_path_goal.py/v8_local_planner.py`
  → `global_planner.py/path_goal.py/local_planner.py`（CMake RENAME＋launch type＋fixture 同步）；
  `local_native` 导入 `lite3_track`→`track`（T-03 已改文件名但导入漏改，属潜伏断链）；
  节点名 `v8_*`/`lite3_supervisor`/`spawn_lite3_planar` 同步；web 两条死亡链接（lite3_slam 命令、
  lite3_bt 链接）改正；`SENSOR_ODOMETRY_INVENTORY.md` 启动/IMU 路径改为现行 adapter 入口。
- 探针判据面：`^/v8`、`startswith('/v8')`→`^/nav`、`startswith('/nav')`
  （motion_interrupt/p4_nav_hdl/p4_regression/safety_probe），否则改名后计数恒 0 假绿。

## 3. 启动面与安全链

- `launch_nodes.txt`：`bringup lio_mapping/mode_mapping`、`gazebo_sim m2_gazebo/lio_sim`、
  `bringup mode_sim_bt`、`scan 70_scan`、`nav_bt bt_console`、`navigation_safety 90_supervisor`
  全部展开；节点名已是 `supervisor/map_file/global_planner/path_goal/local_planner/goal_gate`。
- m2 stageA（`m2_stageA.log/rc`，最终 harness sha cc3540… 与提交字节一致）：drift 0.494=gt、
  10.0 Hz 点云、200 Hz IMU、飞点 0.0001、RTF 0.445，10/10 PASS（修复前首跑读数留档
  `m2_stageA_pre_fix.log/rc`：drift 0.492、飞点 0.0001，同样 10/0）。
- m2 stageB（`m2_stageB2.log/rc`）：gate_support_map/bt_lease/loc_ok/tf_robot/pose_fresh/
  obs_fresh/G5c1 全 PASS（4.4 s 就绪），BT 3 m goal 到达，8/0 PASS。
- 安全链静态表 `safety_chain.txt`：`/robot/supervisor/hold`（hold_pub/graph 参数→mux）、
  estop/cancel/joy/app/task 五源（mux 订阅）、`/robot/scan/arrived`（scan_bt_bridge→BT）、
  五路 liveness（rostopic 发布→health_watch）、`/cmd_vel` 单写者语义不变。

## 4. 测试读数（失败项均与 HEAD 基线同集）

| 面 | 读数 | 备注 |
| --- | --- | --- |
| geometry/build/contracts/localization/adapters/validator/orchestrator | 35/44/32/35/48/33/28 全过 | `tests_*.txt` |
| registry | 3F/26P | 与 T-03 基线同集（TEB 退役遗留 provenance） |
| composer | 2F/20P | 与基线同集 |
| verify | 3F/12P | 与基线同集 |
| framework（容器） | 401 项 2F+12E | 与 T-03 基线**完全同集**（`tests_framework2.txt` vs RENAME 专题同件） |
| nav_bt 主机 | rc=0 | `tests_bt_host.txt` |
| navigation_safety | 201 passed | `tests_safety.txt` |
| local_native / support | 3F+240P / 2F+71P | 与 HEAD 基线同集（`_baseline_HEAD` 对照件） |
| far/tracking/nav_maps/maps_service/interfaces/verification/capability/gait/semantic/perception/local_motion/trajectory/traversability | 72/18/3/56/66/38/6/14/14/（unittest OK）/3/5/13 全过 | `tests_*.txt` |

SCAN verify 的 pytest 件需 ROS 容器且镜像无 pytest（宿主缺 rospy），按“受影响者可跑必跑”以
静态展开＋核心链 stageB 覆盖，单独披露。

## 5. 白名单（逐类见 `mapping_table.md` §6 与 `residual_scan_final.txt`）

数据地图 id（v8_m1_hdl*、lite3_real*）、硬件模型/部署名（lite3_planar*、Lite3 URDF、
lite3_ros_bridge*）、历史叙事（lite3_navigation/costmap_layers/task、v8_algorithm/platform/
ndt_odom/msgs、v8_flat2d 产物名）、冻结件（v3_isolation.sh 夹具 token、nav_isolation 批准快照）、
研究代号 a5_v8x1、协议/接口（lite3_console_mission/v1、V8_* 环境变量、v8.1 计划版本号）、
范围外（note/计划书v9.1、note/05 历史证据段、note/进度 历史面）。

## 6. 披露

- **m2 工具链 install 模式修复（非判据变更）**：`stageB` 在 `M2_WS` 缺省路径不存在时回退成
  不带 launch 文件名的 `roslaunch bringup`（立即退出 → `/clock` 超时）；`m2_cmd_relay.py`
  把 roslaunch 追加的 `__name:=` 当第 4 位置参崩溃。已修（回退带 `mode_sim_bt.launch`；
  argv 过滤 `__` 前缀）。判据/阈值/stage 数未改；HARNESS sha 随跑自打可核。
- **install 旧代际残留清理**：catkin install 不退旧文件，重建后 install 树仍留 6+3+2 个旧名
  清单/夹具；已按清单删除（仅安装产物，源码/仓内不受影响）。
- **历史路径引用白名单**：`note/进度/v8/`、`00_专题/v8_map_loc_*`、`ws/src/.../v8_*` 是
  历史目录/快照引用，不属于活面话题/ID；L1 round1 曾指出批量替换误伤（已全部还原），
  现复扫为零仅剩这些历史引用。
- **裸 `.lite3` 段口径**：`v8.global_localization.lite3`/`v8.safety_arbiter.lite3` 按“去机器名段”
  映射为 `nav.global_localization`/`nav.safety_arbiter`（总表例子只示 `lite3_/_lite3`，此为
  同义延伸，已在 `mapping_table.md` §2 与 note/04 披露）。
- m2 A④ 首跑偶发口径沿用 T-03 记录；本卡两段均一次通过（飞点 0.0001）。
- `pyst_face/syn_face/_window_receipt`（扫描基线清单）中的 `note/进度/v8/` 历史路径不回改。
- `/robot/safety/cancel_cmd_vel` 仓内只有 mux 订阅者（写者为真机急停/取消源），与父提交同态，
  非本卡新增。

## 7. 证据

`mapping_table.md`、`residual_scan_final.txt`、`safety_chain.txt`、`launch_nodes.txt`、
`graph_check.txt`、`x86_build.log`＋`x86_build2.log`（rc=0/544）、`m2_stageA.log/rc`（＋`m2_stageA_pre_fix.log/rc`）、
`m2_stageB.log/rc`（修复前环境失败）、`m2_stageB2.log/rc`（PASS）、`tests_*.txt`
（含 `_baseline_HEAD` 对照件）。
