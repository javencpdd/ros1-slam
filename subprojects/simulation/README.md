# ros1-slam-simulation · P2 仿真能力子项目

> 2026-11-14 由同级仓 `d394bd1` 以 `git subtree` 并入 [ros1-slam](https://local/ros1-slam) 主仓的 `subprojects/simulation/`（历史保留）；独立 `ws/` 与发布物保留。
> 自持运动学载体/真值/支撑格与 17 个 Gazebo 世界；**不持有**平台装配、BT、任务台。

## 布局

```
ws/src/                 # 独立 catkin 工作区源码（7 个包）
  simulation/        # 自持 carrier/truth/support_cells + sim_backends.yaml
  gazebo_sim/     # 世界/场景/launch/verify
    assets/       # 按类型分类的 Gazebo 资产：maps/{worlds,fixtures}、robots/lite3/urdf
  description/ local_sensing/ map_generator/ mockamap/
  Mid360_simulation_plugin/livox_laser_simulation/
ws/{build,devel,install}  # 本仓独立编译产物（不入库）
config/ tools/          # 原 95_simulation/config、tools
```

资产按机型 / 类型的分类导航（world、机器人模型、地图、传感器、孤儿件）见
[`资产分类索引.md`](资产分类索引.md)。2026-12-18 已物理迁移：展示 worlds、stairstudy
夹具 worlds、Lite3 载体 xacro 迁入 `gazebo_sim/assets/`，引用/registry/测试同步更新。
场景私有生成物（`scenarios/*/worlds`）与 `description` 包、Livox 插件仍原地保留。

## 依赖顺序

1. ROS1 Noetic（容器 `ros1-slam:noetic-sim` 已含）。
2. **P1 安装空间**（只为 `livox_ros_driver2` 等驱动/消息的编译期发现）：先构建 P1，或把 `P1_DEVEL` 指向其 `ws/devel/setup.bash`。
3. 本仓 `ws` 独立 `catkin_make`，产物留在本仓 `ws/install`。

`gazebo_sim` 对 `drivers`/`faster_lio`/`faster_lio_adapter` 只有 `exec_depend`：**构建不需要 P1 源码**，运行期由 P1 安装空间提供。

## 构建 / 测试 / 发布

```bash
# 容器内（推荐）：源码位于唯一权威路径 /opt/ros1-slam/subprojects/simulation/ws
docker exec ros1-slam-sim bash -lc 'cd /opt/ros1-slam/subprojects/simulation/ws && source /opt/ros/noetic/setup.bash && source /opt/ros1-slam/ws/devel/setup.bash && catkin_make -DCMAKE_BUILD_TYPE=Release'

make build      # 需已 source Noetic；P1_DEVEL=... 可选
make test       # simulation 独立单测
make release    # install + dist/ros1-slam-simulation-<version>.tar.gz + manifest.json
```

## 与 P1 的契约

- P1 manifest 以 `launch.package: simulation` / `gazebo_sim` 装配本仓包，包名不变。
- 容器内源码位于 `/opt/ros1-slam/subprojects/simulation/ws`（唯一权威路径；历史别名已退役），入口 source `/opt/ros1-slam/subprojects/simulation/ws/devel/setup.bash`；`roslaunch <pkg>` 经 `ROS_PACKAGE_PATH` 解析。
- 场景脚本 `scenarios/two_floor_nav/scene.py` 的 `PLATFORM` 走 `NAV_PLATFORM_ROOT`（集成期依赖 P1 平台源码），不硬编码单仓路径。
- 本仓**不 import** P1 包源码；`grep -rn "import nav_platform\|from nav_platform"` 为空。

## 来源

- 2026-11-14 由同级仓 `d394bd1` 以 `git subtree` 并入主仓；更早来源 `ros1-slam@2d0c32a5` 的 `ws/src/95_simulation/`。
- 历史随 subtree 进入主仓；主仓 `origin` 是唯一远端。
