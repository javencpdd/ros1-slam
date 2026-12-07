# ws/ · ROS1 过渡工作区

> 最新更新时间：2026-12-06 CST。[计划书 v9.1](../note/计划书v9.1/README.md) · [项目架构与目录](../note/架构/项目架构与目录.md) · [进度入口](../note/进度/README.md)。

**R4-07I-5 起 `ws/src` 已物理清空**：全部源码从 [navigation](../navigation/README.md)（及仿真分仓）读取，正式生成工作区归根 `workspaces/`。下表 `src/*` 行仅保留历史迁移去向，现行寻址以 [04 算法与路径映射](../note/开发避坑指南/04_算法与路径映射.md) 为准。当前 `build/`、`devel/`、`install/` 为空/过渡产物。地图、日志与验收分别查 `data/maps/`、`logs/` 和 `note/`。

## 源码分层

| 目录 | 作用 |
| --- | --- |
| `src/00_drivers/` | 已迁（R4-07I-1）：`lite3_drivers` → [`navigation/robots/drivers`](../navigation/robots/drivers/lite3_drivers/README.md)；livox/lslidar/message_transformer → [`navigation/vendored/00_drivers`](../navigation/vendored/00_drivers/) |
| `src/10_slam/` | 已迁（R4-07I-2）：faster_lio → [`navigation/vendored/10_slam`](../navigation/vendored/10_slam/)；pcd2grid → [`navigation/algorithms/mapping`](../navigation/algorithms/mapping/pcd2grid/) |
| `src/20_localization/` | 已迁（R4-07I-2）：fast_gicp/hdl 族/ndt_omp → [`navigation/vendored/20_localization`](../navigation/vendored/20_localization/) |
| `src/30_3rd/` | 已迁（R4-07I-3）：SCAN 上游七包 → [`navigation/vendored/30_3rd`](../navigation/vendored/30_3rd/)，保持其基线 |
| `src/30_perception/` | 已处置（R4-07I-4）：kindr 族 → [`navigation/vendored/30_perception`](../navigation/vendored/30_perception/)；`deeprobotics_local_height_map` 退役删除（坑100） |
| `src/40_navigation/` | 已退出（R3-06F/R3-06B）：2D 导航专用栈退役，SCAN 适配族迁 [`planning/local/spatial/scan`](../navigation/algorithms/planning/local/spatial/scan/) |
| `src/50_task/` | 已退役（R3-06H）：任务工具包按正式名 [`lite3_task_tools`](../navigation/platform/lite3_task_tools/) 迁入 `navigation/platform`（位点录制与步态/UDP 指令封装，不在运行链）；2D 专用的任务加载/转移器已随 R3-06F 退役 |
| `src/60_safety/` | 已退役（R3-06C）：`lite3_safety` 适配层并入 [`src/navigation/safety`](../navigation/platform/navigation_safety/) |
| `src/70_bringup/` | 传统 mode 顶层 launch |
| `src/80_algorithm/` | 已退役（R3-06I）：标定判据迁 [`nav_platform/regression`](../navigation/platform/nav_platform/regression/)、地形守卫迁 [`geometry/tests`](../navigation/algorithms/common/geometry/tests/)；全局规划已于 R3-01 迁往 [`spatial/support`](../navigation/algorithms/planning/global/spatial/support/)，`support_map` 与 `v8_grid` 已于 R3-03A 迁往 [`geometry`](../navigation/algorithms/common/geometry/)，局部规划已于 R3-02 迁往 [`local_native`](../navigation/algorithms/planning/local/spatial/local_native/) |
| `src/90_supervisor/` | 已退役（R3-06C）：`lite3_supervisor` 并入 [`src/navigation/safety`](../navigation/platform/navigation_safety/README_SUPERVISOR.md) |
| `src/90_platform/` | 已退出（R3-06 系列）：平台包迁 [`navigation/platform/nav_platform`](../navigation/platform/nav_platform/)、`nav_bt` 归 `navigation/platform`；NDT 监测（原 `v8_ndt_odom`）已于 R3-06G 按正式名 `ndt_odom_monitor` 迁入 `navigation/algorithms/localization`；旧 `v8_msgs` 已于 R3-06E 迁入 `navigation/interfaces` 并按正式名 `nav_msgs_ext` 接入；目录现无受管源码 |
| `src/95_simulation/` | **2026-11-14 迁入 `subprojects/simulation`**：见 [subprojects/simulation](../subprojects/simulation/README.md)（独立 `ws/` 工作区） |

> 子项目：仿真源码在 `subprojects/simulation/`，控制台在 `subprojects/console/`；主仓 `origin` 一次同步全部，两者保留独立 `ws/` 与发布物。

## 按工作查入口

| 要做什么 | 入口 |
| --- | --- |
| 显式目标构建/只读依赖计划 | [构建说明](../tooling/build/README.md)；`lite3` 与 `x86_sim` 分开输出，`m20` 明确拒绝 |
| 建图/定位组合与 3D 仿真入口 | [`lite3_bringup/launch/`](../navigation/robots/lite3_bringup/launch/)中的 `mode_mapping` / `mode_localize` / `mode_sim_bt`；2D 专用组合已随 R3-06F 退役 |
| v8 app、task、地图与 graph 绑定 | [`nav_platform/framework/nodes/app_runner.py`](../navigation/platform/nav_platform/framework/nodes/app_runner.py)与[framework 说明](../navigation/platform/nav_platform/framework/README.md) |
| v3执行域、机器人身份与运行前拒绝 | [`execution.py`](../navigation/platform/nav_platform/src/nav_platform/assembly/execution.py)和[框架说明](../navigation/platform/nav_platform/framework/README.md)；声明/静态检查不作硬件许可 |
| Lite3 本机 graph/应用模板 | [`nav_platform/configs/lite3/`](../navigation/platform/nav_platform/configs/lite3/)；各机覆盖使用 `*.local.app.yaml` |
| 位姿新鲜度与map→机体航向平面 | [`pose_safety.py`](../navigation/algorithms/common/pose_safety/pose_safety/__init__.py)、[`local ros_node.py`](../navigation/algorithms/planning/local/spatial/local_native/ros_node.py)、[`Lite3 carrier`](../navigation/platform/nav_platform/framework/nodes/lite3_carrier_node.py)；物理停止链另验 |
| v8 装配/算法/协议阅读地图 | [项目架构与目录](../note/架构/项目架构与目录.md) |
| 仿真键盘建图和可视化命令 | [Docker 说明](../docker/README.md)；记录器 [`mapping_recorder.py`](../subprojects/simulation/ws/src/lite3_gazebo_sim/scripts/mapping_recorder.py)与转换器 [`map_from_pcd.py`](../navigation/platform/nav_platform/framework/tools/map_from_pcd.py) |
| Gazebo world/launch | [`lite3_gazebo_sim/`](../subprojects/simulation/ws/src/lite3_gazebo_sim/) |
| MuJoCo 力矩/接触与阶面障碍 | [`dynamics/README.md`](../subprojects/locomotion_lab/dynamics/README.md) |
| 安全源表与最后速度仲裁 | [`cmd_vel_mux.yaml`](../navigation/platform/navigation_safety/config/cmd_vel_mux.yaml)、[`safe_cmd_vel_mux.py`](../navigation/platform/navigation_safety/scripts/safe_cmd_vel_mux.py)（R3-06C 并入 `navigation/platform/navigation_safety`） |
| 组件单测、场景与仿真回归 | [`nav_platform/`](../navigation/platform/nav_platform/)各模块的 `test_*.py`、[`regression/`](../navigation/platform/nav_platform/regression/) |
| 正式门禁 | [`scripts/verify/gate_chain.txt`](../scripts/verify/gate_chain.txt)及[复验作业单](../note/05_复验作业单.md) |

## 自研包与接口索引

| 包 | 入口 |
| --- | --- |
| `lite3_drivers` | [README](../navigation/robots/drivers/lite3_drivers/README.md)（R4-07I-1 迁入 `navigation/robots/drivers`） |
| `lite3_slam` | [目标目录](../navigation/algorithms/mapping/lite3_slam/README.md) |
| `lite3_localization` | [目标目录](../navigation/algorithms/localization/lite3_localization/README.md)（R3-06-G7 适配层迁入；HDL 包装与状态适配，第三方 hdl_localization 已随 R4-07I-2 迁 `navigation/vendored/20_localization`） |
| `lite3_perception` | [目标目录](../navigation/algorithms/perception/lite3_perception/README.md)（R3-06-G6 按 v9.1 目标归位；w3 高程节点仍属搁置能力，不在构建闭包） |
| `lite3_scan` | [目标目录](../navigation/algorithms/planning/local/spatial/scan/README.md)（R3-06B 迁入） |
| ~~`lite3_costmap_layers`~~ | 2026-11-22 退役（B 链取消）→ [archive](../archive/2026-11-22_lite3_costmap_layers/) |
| ~~`lite3_task`~~ | 2026-11-21 归档 → [archive](../archive/lite3_task/) |
| `lite3_safety` | 已并入 [navigation/safety](../navigation/platform/navigation_safety/README.md)（R3-06C，不并存第二套授权） |
| `lite3_bringup` | [README](../navigation/robots/lite3_bringup/README.md) |
| `lite3_supervisor` | 已并入 [navigation/safety](../navigation/platform/navigation_safety/README_SUPERVISOR.md)（R3-06C） |
| `lite3_gazebo_sim` | [README](../subprojects/simulation/ws/src/lite3_gazebo_sim/README.md) |
| `v8_simulation` | [仿真薄入口与依赖](../subprojects/simulation/ws/src/v8_simulation/README.md) |
| `lite3_description` | [README](../subprojects/simulation/ws/src/lite3_description/README.md) |
| `nav_platform` | [README](../navigation/platform/nav_platform/README.md) |
| `lite3_global_planning` | [README](../navigation/algorithms/planning/global/spatial/support/README.md)（支撑图全局规划与 ROS 入口；R3-01 自 `v8_algorithm/planner` 迁入，R3-SPATIAL 拆至 `spatial/support`） |
| `lite3_global_far` | [README](../navigation/algorithms/planning/global/spatial/far/README.md)（FAR 项目侧适配与 launch；R3-SPATIAL 自 `lite3_global_planning` 拆分） |
| `navigation_geometry` | [几何公共包](../navigation/algorithms/common/geometry/)（含 `v8_grid` 栅格化基元与 `support_map` 支撑图生产者；R3-03A 自 `80_algorithm` 迁入，差异自测在 `tests/test_differential.py`） |
| `nav_bt` | [README](../navigation/platform/nav_bt/README.md)（BT 编排、三棵树与 goal gate） |
| `ndt_odom_monitor` | [README](../navigation/algorithms/localization/ndt_odom_monitor/README.md)（R3-06G 自 `v8_ndt_odom` 更名迁入定位域） |
| `nav_msgs_ext` | [消息定义与构建入口](../navigation/interfaces/)（R3-06E 自 `v8_msgs` 迁入 interfaces 并更名） |
| `lite3_task_tools` | [README](../navigation/platform/lite3_task_tools/README.md)（R3-06H 自 `50_task/pipeline_tracking` 按正式名迁入） |

## 工作边界

- 第三方副本保持原件；配置与接缝优先改自研包装。历史许可例外和隔离规则见 [硬规则](../note/00_README.md)。
- 真机运动桥 `ros2qnx` 仅属于获授权的真机模式。文档导航不构成现场运行授权。
- 传统/真机 M6 mux 与 v8 仿真 `cmd3d_mux_node.py` 是不同适配器，同一运行图不得争写 `/cmd_vel`。SUP 只给 hold。
- 控制台已迁至 [subprojects/console](../subprojects/console/README.md)（页面在 `console/ui`）；`data/console` 是 host-only 测试面，不进入 `lite3`/M20 target 或机器人镜像；`web/` 官网只提供文档面。源码/生成物边界见[项目架构 §7](../note/架构/项目架构与目录.md)。
- 仿真 Gazebo carrier、动态平面方盒和 MuJoCo 四足实验各有范围；运行结果不能跨载体、地图或策略移用。
- `framework/fixtures/` 包含 app 实际读取的 manifest/graph；不按名称把它当临时目录删除。旧证据、冻结判据及当前检查输入按引用与实际消费者核对后清理。
- ROS 检查须使用当前机器的 Noetic 与已构建工作区环境；宿主缺环境时使用适用容器，不能把前置缺失当算法结论。

## 统一工程约束

工程标准真源：`note/架构/工程标准.md`。[工程标准](../note/架构/工程标准.md)统一阶段验证落账后本地commit、用户决定push、Lite3/M20真机不构建仿真、x86仿真与训练开发，以及算法标准接口。原生与Docker入口共用显式目标构建器和清单闭包检查，目标环境编译/运行尚未验证；受支持框架已增加执行域/机器人身份校验；已增加速度坐标与源时间/单调时钟守卫，真实目标环境、接线与完整热替换仍待闭合；M20真实适配和可复现训练器也尚未提供，详见[审查记录](../note/进度/00_架构与工程标准审查_2026-11-05.md)。规范统一不等于这些能力已实现。
