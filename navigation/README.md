# Navigation 源码与迁移状态

本目录是 Navigation 业务源码的唯一权威目标。现有公共契约、地图格集几何、机器人能力和轨迹校验已各自提供 Python 分发入口，Platform 的 Catkin 包也已落到 `platform/` 并可独立构建安装。地图资产登记和 SupportMap 发布已进入 `maps/`。Maps 其他视图、3D 算法、Robots 与 Safety 的后续实物按[专项 13 的职责分层](../note/计划书v9.1/13_总体架构整合与冻结审查.md#3-唯一目标目录与组件归属)逐片落位；Verification 已按同一分层落位。主仓 `ws/` 过渡工作区已于 2026-12-08 清退（T-20261208-19），全部 ROS 包按责任域落在本目录或仿真分仓；现行寻址以 [04 算法与路径映射](../note/开发避坑指南/04_算法与路径映射.md) 为准。

| 组件 | 职责 |
|---|---|
| [Interfaces](interfaces/README.md) | 地图、任务与安全等公共 Schema、类型清单和校验器 |
| [Platform](platform/nav_platform/README.md) | 组件登记、装配求解、graph 校验与渲染、运行会话与 BT 编排（包名过渡期保留 `nav_platform`）|
| Platform · assembly（14 模块） | manifest 解析、能力组合与合法性、graph 校验、launch 渲染、计划期 safety 接线检查 |
| Platform · runtime（16 模块） | 运行会话与内部 Task、进程启停/就绪/停止链、受控换选、执行域准入与轨迹校验 |
| Platform · orchestration（3 模块） | 任务接收与身份、mission、换选序列 |
| Platform · adapters（28 模块） | 通用执行协议、设备/仿真边界（boundary）、follower/consensus/recovery 适配 |
| Platform · contracts（2 模块） | 契约校验转发，只消费已安装的 navigation_interfaces |
| [Platform · 任务工具](platform/lite3_task_tools/README.md) | Lite3 位点录制与步态/UDP 指令封装（vendor 工具，不在导航运行链） |
| [3D 建图装配](algorithms/mapping/faster_lio_adapter/README.md) | Faster-LIO 算法启动适配（机器参数在 `robots/lite3_bringup/config/mapping/`） |
| [Maps](maps/nav_maps/README.md) | 地图登记、版本和摘要验证、SupportMap 发布 |
| [Global Planning · Support](algorithms/planning/global/spatial/support/README.md) | 支撑图全局规划与 Route 输出（R3-SPATIAL 拆分自 `lite3_global_planning`，兼容包名保留） |
| [Global Planning · FAR](algorithms/planning/global/spatial/far/README.md) | FAR 项目侧适配、launch 与 WaypointStream 输出（包名 `lite3_global_far`） |
| [Geometry](algorithms/common/geometry/) | 格索引、RLE 格集和支撑面覆盖判定 |
| [Robots Capability](robots/capability/) | 条件能力读取和授权检查 |
| [Trajectory Validation](algorithms/common/trajectory_validation/) | 支撑、净空、连续性、时效与运动学校验 |
| [Verification](verification/README.md) | 统一验证入口：七类主方案＋子方案编目、Runner/Evaluator 与 JSON 判定 |

```bash
python3 -m pip install ./navigation/interfaces \
    ./navigation/algorithms/common/geometry \
    ./navigation/robots/capability \
    ./navigation/algorithms/common/trajectory_validation \
    ./navigation/maps/nav_maps
```

轨迹校验直接消费公共地图对象和公共几何。旧 `support_map`、`v8_grid.indexing` 和平台校验入口沿用原 API。Docker 构建的公共包安装段按 [Python 安装清单](../tooling/build/profiles.json)写入 devel 和 install。当前 ROS1 package 和既有装配入口查下方「按工作查入口」与 [04 算法与路径映射](../note/开发避坑指南/04_算法与路径映射.md)。

目录依据 [v9.1 冻结构架](../note/计划书v9.1/13_总体架构整合与冻结审查.md)。

## 按工作查入口

| 要做什么 | 入口 |
| --- | --- |
| 显式目标构建/只读依赖计划 | [构建说明](../tooling/build/README.md)；`lite3` 与 `x86_sim` 分开输出，`m20` 明确拒绝 |
| 建图/定位组合与 3D 仿真入口 | [`lite3_bringup/launch/`](robots/lite3_bringup/launch/)中的 `mode_mapping` / `mode_localize` / `mode_sim_bt`；2D 专用组合已随 R3-06F 退役 |
| v8 app、task、地图与 graph 绑定 | [`app_runner.py`](platform/nav_platform/framework/nodes/app_runner.py)与[framework 说明](platform/nav_platform/framework/README.md) |
| v3执行域、机器人身份与运行前拒绝 | [`execution.py`](platform/nav_platform/src/nav_platform/assembly/execution.py)和[框架说明](platform/nav_platform/framework/README.md)；声明/静态检查不作硬件许可 |
| Lite3 本机 graph/应用模板 | [`nav_platform/configs/lite3/`](platform/nav_platform/configs/lite3/)；各机覆盖使用 `*.local.app.yaml` |
| 位姿新鲜度与map→机体航向平面 | [`pose_safety.py`](algorithms/common/pose_safety/pose_safety/__init__.py)、[`local ros_node.py`](algorithms/planning/local/spatial/local_native/ros_node.py)、[`Lite3 carrier`](platform/nav_platform/framework/nodes/lite3_carrier_node.py)；物理停止链另验 |
| v8 装配/算法/协议阅读地图 | [项目架构与目录](../note/架构/项目架构与目录.md) |
| 仿真键盘建图和可视化命令 | [Docker 说明](../docker/README.md)；记录器 [`mapping_recorder.py`](../subprojects/simulation/ws/src/lite3_gazebo_sim/scripts/mapping_recorder.py)与转换器 [`map_from_pcd.py`](platform/nav_platform/framework/tools/map_from_pcd.py) |
| Gazebo world/launch | [`lite3_gazebo_sim/`](../subprojects/simulation/ws/src/lite3_gazebo_sim/) |
| MuJoCo 力矩/接触与阶面障碍 | [`dynamics/README.md`](../subprojects/locomotion_lab/dynamics/README.md) |
| 安全源表与最后速度仲裁 | [`cmd_vel_mux.yaml`](platform/navigation_safety/config/cmd_vel_mux.yaml)、[`safe_cmd_vel_mux.py`](platform/navigation_safety/scripts/safe_cmd_vel_mux.py)（R3-06C 并入 `platform/navigation_safety`） |
| 组件单测、场景与仿真回归 | [`nav_platform/`](platform/nav_platform/)各模块的 `test_*.py`、[`regression/`](platform/nav_platform/regression/) |
| 正式门禁 | [`scripts/verify/gate_chain.txt`](../scripts/verify/gate_chain.txt)及[复验作业单](../note/05_复验作业单.md) |

## 自研包与接口索引

| 包 | 入口 |
| --- | --- |
| `lite3_drivers` | [README](robots/drivers/lite3_drivers/README.md)（R4-07I-1 迁入 `robots/drivers`） |
| `faster_lio` | [PROVENANCE](algorithms/mapping/faster_lio/PROVENANCE.md)（2026-12-15 自仓外归档内迁；与 `super_lio` 同层同构） |
| `faster_lio_adapter` | [目标目录](algorithms/mapping/faster_lio_adapter/README.md) |
| `super_lio_adapter` | [目标目录](algorithms/mapping/super_lio_adapter/README.md)（2026-12-15 新建；输入 relay＋输出 /Odometry//cloud_registered/TF） |
| `super_lio`（含 `basic`） | [PROVENANCE](algorithms/mapping/super_lio/PROVENANCE.md)（上游 GPLv3 原件同字节；在用算法，按 2026-12-14 主理人裁定落位 algorithms、不作存档） |
| `lite3_localization` | [目标目录](algorithms/localization/lite3_localization/README.md)（R3-06-G7 适配层迁入；HDL 包装与状态适配，第三方 hdl_localization 已随 R4-07I-2 迁 `external://third_party/navigation/vendored/20_localization`） |
| `lite3_perception` | [目标目录](algorithms/perception/lite3_perception/README.md)（R3-06-G6 按 v9.1 目标归位；w3 高程节点仍属搁置能力，不在构建闭包） |
| `lite3_scan` | [目标目录](algorithms/planning/local/spatial/scan/README.md)（R3-06B 迁入） |
| ~~`lite3_costmap_layers`~~ | 2026-11-22 退役（B 链取消）→ [archive](../archive/2026-11-22_lite3_costmap_layers/) |
| ~~`lite3_task`~~ | 2026-11-21 归档 → [archive](../archive/lite3_task/) |
| `lite3_safety` | 已并入 [navigation_safety](platform/navigation_safety/README.md)（R3-06C，不并存第二套授权） |
| `lite3_bringup` | [README](robots/lite3_bringup/README.md) |
| `lite3_supervisor` | 已并入 [navigation_safety](platform/navigation_safety/README_SUPERVISOR.md)（R3-06C） |
| `lite3_gazebo_sim` | [README](../subprojects/simulation/ws/src/lite3_gazebo_sim/README.md) |
| `v8_simulation` | [仿真薄入口与依赖](../subprojects/simulation/ws/src/v8_simulation/README.md) |
| `lite3_description` | [README](../subprojects/simulation/ws/src/lite3_description/README.md) |
| `nav_platform` | [README](platform/nav_platform/README.md) |
| `lite3_global_planning` | [README](algorithms/planning/global/spatial/support/README.md)（支撑图全局规划与 ROS 入口；R3-01 迁入，R3-SPATIAL 拆至 `spatial/support`） |
| `lite3_global_far` | [README](algorithms/planning/global/spatial/far/README.md)（FAR 项目侧适配与 launch；R3-SPATIAL 拆分） |
| `navigation_geometry` | [几何公共包](algorithms/common/geometry/)（含 `v8_grid` 栅格化基元与 `support_map` 支撑图生产者；R3-03A 迁入，差异自测在 `tests/test_differential.py`） |
| `nav_bt` | [README](platform/nav_bt/README.md)（BT 编排、三棵树与 goal gate） |
| `ndt_odom_monitor` | [README](algorithms/localization/ndt_odom_monitor/README.md)（R3-06G 自 `v8_ndt_odom` 更名迁入定位域） |
| `nav_msgs_ext` | [消息定义与构建入口](interfaces/)（R3-06E 自 `v8_msgs` 迁入 interfaces 并更名） |
| `lite3_task_tools` | [README](platform/lite3_task_tools/README.md)（R3-06H 按正式名迁入） |

## 工作边界

- 第三方副本保持原件；配置与接缝优先改自研包装。历史许可例外和隔离规则见 [硬规则](../note/00_README.md)。
  **例外（2026-12-14 主理人裁定）**：`algorithms/mapping/super_lio/` 是在用算法、不作第三方存档，
  其原件同字节与补丁清单由该目录 [PROVENANCE.md](algorithms/mapping/super_lio/PROVENANCE.md) 单独承担。
- 真机运动桥 `ros2qnx` 仅属于获授权的真机模式。文档导航不构成现场运行授权。
- 传统/真机 M6 mux 与 v8 仿真 `cmd3d_mux_node.py` 是不同适配器，同一运行图不得争写 `/cmd_vel`。SUP 只给 hold。
- 控制台已迁至 [subprojects/console](../subprojects/console/README.md)（页面在 `console/ui`）；`data/console` 是 host-only 测试面，不进入 `lite3`/M20 target 或机器人镜像；`web/` 官网只提供文档面。源码/生成物边界见[项目架构 §7](../note/架构/项目架构与目录.md)。
- 仿真 Gazebo carrier、动态平面方盒和 MuJoCo 四足实验各有范围；运行结果不能跨载体、地图或策略移用。
- `framework/fixtures/` 包含 app 实际读取的 manifest/graph；不按名称把它当临时目录删除。旧证据、冻结判据及当前检查输入按引用与实际消费者核对后清理。
- ROS 检查须使用当前机器的 Noetic 与已构建的目标安装代际（或容器内既有工作区卷）；宿主缺环境时使用适用容器，不能把前置缺失当算法结论。

历史分层去向（原 `ws/src/*` 逐目录迁出记录）见 [`R4-07I_EXIT.md`](../note/进度/00_专题/00_v9.1_R4-07I_第三方归宿裁决_2026-12-07/R4-07I_EXIT.md) §2 与 [04 算法与路径映射](../note/开发避坑指南/04_算法与路径映射.md) 的「历史位置」列。
