# ros1-slam · 四足机器人 SLAM 与导航

> 最新更新时间：2026-12-18 CST · 现行重构路线 v9.1

基于 ROS1/Noetic，面向 Lite3 四足机器人的激光建图、定位、规划、跟踪与安全仲裁。x86 用于 Gazebo 仿真、MuJoCo 实验和开发回归，Lite3 使用原生 ROS1 环境。

**计划、进度和下一步从 [v9.1 统一施工入口](note/计划书v9.1/README.md) 查阅。** 施工以已签发的 R0～R5、32 个原工作包及其前置和验收条件为准。当前优先建设 3D 导航架构，按组件迁移、构建和复验。

## 常用入口

| 要查什么 | 入口 |
| --- | --- |
| 当前源码、装配链与运行边界 | [项目架构与目录](note/架构/项目架构与目录.md) |
| 任务、规划、定位及安全接口 | [公共接口契约](docs/contracts/README.md) · [可安装的 Schema 和校验器](navigation/interfaces/README.md) |
| 构建、启动和调试 | [开发维护入口](note/开发维护入口.md) · [目标构建](tooling/build/README.md) · [Docker](docker/README.md) |
| 仿真资产（M20 / Lite3 / Gazebo） | [MuJoCo 资产](subprojects/locomotion_lab/assets/README.md) · [Gazebo 资产分类索引](subprojects/simulation/资产分类索引.md) |
| 工程规则、验收与历史证据 | [工程标准](note/架构/工程标准.md) · [版本成果与证据](note/进度/README.md) · [历史追溯](note/历史追溯入口.md) |

## 源码与迁移现状

| 目录 | 目前的用途 |
| --- | --- |
| [`navigation/`](navigation/README.md) | Navigation 的目标源码根。公共契约、共享格集几何、机器人能力和轨迹校验已提供独立安装入口。 |
| `ws/`（已清退） | 主仓过渡工作区已于 2026-12-08 清退（T-20261208-19）：源码全部在 `navigation/` 与仿真分仓。生成空间自 2026-12-17 统一在 `/data/ros1-slam/workspaces`（`ROS1_SLAM_DATA_ROOT` 可改根），项目根的 bind 挂载已撤除。 |
| [`subprojects/simulation/`](subprojects/simulation/README.md) · [`subprojects/console/`](subprojects/console/README.md) | 仿真使用自己的 `ws/src/` 和构建入口，控制台单独维护。 |
| [`subprojects/locomotion_lab/assets/`](subprojects/locomotion_lab/assets/README.md) | M20 / Lite3 的 MuJoCo 只读资产（MJCF、URDF、网格、ONNX 策略），按机型分层、登记来源哈希；Gazebo 侧资产按类型见 [分类索引](subprojects/simulation/资产分类索引.md)。 |
| [`docs/`](docs/README.md) · [`note/计划书v9.1/`](note/计划书v9.1/README.md) | 接口规格与技术入口在 `docs/`，签发设计、施工计划和实施进度集中在计划书目录。 |

构建器可从目标源码生成 `workspaces/navigation/<target>/<abi>/<build-key>/` 安装空间。签发设计以根 `configs/` 收敛跨组件实例配置，以 `releases/` 或可回取的外部存储管理发布物。过渡装配配置和各组件默认参数继续随实际组件维护。地图数据留在 `data/maps/` 或批准的资产存储。[生成空间与目录分工](note/计划书v9.1/12_构建部署与依赖管理架构.md)

`nav_bt` 已在隔离安装空间通过启动验证。196 主仓的 ROS 包和常驻部署仍使用 `nav_bt`，后续按实际调用方复验并切换。项目改好后，实际架构预览图放在 `docs/architecture/`。[BT 迁移证据](note/进度/00_专题/00_v9.1_BT命名与部署迁移验证_2026-12-03.md)

## 装配与控制职责

传统 ROS launch 通过 `bringup` 组合驱动、SLAM、定位、导航与安全监督。配置装配从 app YAML 选择 graph，按 manifest 校验组件和连线，再由 Assembly 启动进程。

| 组件 | 职责与验证范围 |
| --- | --- |
| BT 编排（`nav_bt`） | 管理目标、任务流程、取消与恢复。停止分支发布 Safety 停止请求。 |
| 局部执行（`local_native`） | 消费规划参考，结合位姿时效、支撑和净空检查产出候选速度。公共 Route 接线和真实 Trajectory 生产能力随 R3-02 验证。 |
| 安全仲裁（Safety） | 独立处理许可、撤权、停止和候选命令。在 R2-06 验收组合里，`safety_core` 是最终 `/cmd_vel` 的唯一写者。 |

组件接线以实际 graph、manifest、launch 和配置为准。[控制链验收](note/进度/00_专题/00_v9.1_R2-06_正式L1复核_五轮_2026-12-02.md) · [局部规划接续核验](note/进度/00_专题/00_v9.1_R3-02_接续核验_2026-12-03.md)

## 运行入口与配置

| 类型 | 位置 |
| --- | --- |
| 传统启动 | [`bringup/launch/`](navigation/robots/bringup/launch/) 的 `mode_sim_bt.launch`（3D 主链入口）、`mode_mapping.launch`、`mode_localize.launch`；2D 导航 launch 已随 R3-06F 退役 |
| 装配图和本机模板 | [`nav_platform/configs/robot/`](navigation/platform/nav_platform/configs/robot/) 的 `graph_3d_robot_bt.yaml`、`graph_3d_robot_far.yaml`、`local_native.yaml` |
| 组件声明与仿真 app | [manifest 目录](navigation/platform/nav_platform/framework/fixtures/manifests/) · [app 目录](navigation/platform/nav_platform/framework/fixtures/apps/) |
| 地图与本机覆盖 | [地图登记模板](data/maps/registry.template.json)。各机独立维护地图与 `*.local.app.yaml`。 |

在仿真环境中，`mode_sim_bt.launch` 的 `global_backend` 可选 Support 或 FAR。Support 使用仓内支撑图规划器。FAR 使用第三方 overlay，需要显式传入到达反馈话题。

```bash
roslaunch bringup mode_sim_bt.launch global_backend:=support
roslaunch bringup mode_sim_bt.launch global_backend:=far arrival_topic:=/nav/bt/arrived
```

基于 graph 的 Assembly 装配会拒绝 FAR 与需要目标层选择能力的组合。[FAR 实载与适用范围](note/进度/00_专题/00_v9.1_R3-01_正式L1复核_四轮_2026-12-03.md)

## 构建与验证

| 目的 | 命令或入口 |
| --- | --- |
| 查看 x86 仿真构建闭包（只读） | `bash docker/build.sh --plan` |
| 查看 Lite3 构建闭包（只读） | `python3 -B scripts/build/target_workspace.py plan --target robot` |
| 在对应环境构建与安装 | [目标构建](tooling/build/README.md)说明过渡构建及生成工作区参数 |
| 检查环境或运行单测 | `python3 scripts/dev/dev.py status` · `python3 scripts/dev/dev.py test` |
| 跑本机快速集成或逐项门禁 | `python3 scripts/dev/dev.py verify integration --quick` · `python3 scripts/dev/dev.py gate` |
| 核对文档索引与链接 | `python3 scripts/dev/dev.py docs --check` · `python3 scripts/dev/dev.py lint` |

`plan` 读取包闭包和生成路径，外部依赖需要在实际目标环境核验。门禁成员及各自退出码见[正式清单](scripts/verify/gate_chain.txt)。真机启动与运动按[上机 Runbook](note/10_真机上机Runbook.md)及单项授权执行。M20 的硬件协议与 ROS 适配在[目标配置](tooling/build/profiles.json)中仍列为 unsupported。

## 验收证据

2026-11-24 的 P4 记录覆盖正常导航、障碍安全、定位失效和取消安全四项仿真场景。原图、机器判定、读数和复现条件见[历史 P4 专题](note/进度/00_专题/v8_map_loc_2026-11-24/README.md) §52。v9.1 的阶段验收和后续义务以[实施进度快照](note/计划书v9.1/README.md#实施进度快照)为入口。
