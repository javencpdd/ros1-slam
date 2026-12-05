# Navigation 源码与迁移状态

本目录是 Navigation 业务源码的唯一权威目标。现有公共契约、地图格集几何、机器人能力和轨迹校验已各自提供 Python 分发入口，Platform 的 Catkin 包也已落到 `platform/` 并可独立构建安装。地图资产登记和 SupportMap 发布已进入 `maps/`。Maps 其他视图、3D 算法、Robots 与 Safety 的后续实物按[专项 13 的职责分层](../note/计划书v9.1/13_总体架构整合与冻结审查.md#3-唯一目标目录与组件归属)逐片落位；Verification 已按同一分层落位。尚未迁出的 ROS 包查 [ws 过渡入口](../ws/README.md)。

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
| [3D 建图装配](algorithms/mapping/lite3_slam/README.md) | Faster-LIO 启动、参数与 ROS 装配 |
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

轨迹校验直接消费公共地图对象和公共几何。旧 `support_map`、`v8_grid.indexing` 和平台校验入口沿用原 API。Docker 构建的公共包安装段按 [Python 安装清单](../tooling/build/profiles.json)写入 devel 和 install。当前 ROS1 package 和既有装配入口查 [Catkin 工作区](../ws/README.md)。

目录依据 [v9.1 冻结构架](../note/计划书v9.1/13_总体架构整合与冻结审查.md)。
