# Navigation 公共底座

以 3D 导航主链为当前实施优先级。公共契约、地图格集几何、机器人能力和轨迹校验各有独立 Python 分发入口。

| 组件 | 职责 |
|---|---|
| [Interfaces](interfaces/README.md) | 地图、任务与安全等公共 Schema、类型清单和校验器 |
| [Geometry](algorithms/common/geometry/) | 格索引、RLE 格集和支撑面覆盖判定 |
| [Robots Capability](robots/capability/) | 条件能力读取和授权检查 |
| [Trajectory Validation](algorithms/common/trajectory_validation/) | 支撑、净空、连续性、时效与运动学校验 |

```bash
python3 -m pip install ./navigation/interfaces \
    ./navigation/algorithms/common/geometry \
    ./navigation/robots/capability \
    ./navigation/algorithms/common/trajectory_validation
```

轨迹校验直接消费公共地图对象和公共几何。旧 `support_map`、`v8_grid.indexing` 和平台校验入口沿用原 API。Docker 构建的公共包安装段按 [Python 安装清单](../tooling/build/profiles.json)写入 devel 和 install。当前 ROS1 package 和既有装配入口查 [Catkin 工作区](../ws/README.md)。

目录依据 [v9.1 冻结构架](../docs/architecture/13_总体架构整合与冻结审查.md)。
