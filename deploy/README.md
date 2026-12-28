# 按运行目标交付

> 最新更新时间：2026-12-29 CST。对应 [v10 A3](../note/计划书v10/23_实施与验收.md)。

三份清单在 [profiles](profiles)。Lite3 与 Gazebo 分别解析自己的包根和控制台，MuJoCo 使用独立 Python 环境。公共算法的输入接口由导航平台维护。地图和任务由各自目标管理。

| 目标 | 控制台与运行代码 | 可写目录 |
| --- | --- | --- |
| Lite3 | `apps/lite3_console/server.py`，`targets/lite3/{maps,operations}` | `data/lite3/{maps,sites,patrols,runs}` |
| Gazebo | `apps/sim_console/server.py`，`targets/gazebo/{maps,operations}` | `data/gazebo/{collections,generated,tasks,runs,bags}` |
| MuJoCo | 仿真台的能力实验，`targets/mujoco/experiments/capability_runner.py` | `data/mujoco/experiments`，可用 `ROS1_SLAM_MUJOCO_DATA` 单独覆盖 |

## Lite3 原生源码包

在有 Git 历史的开发仓执行 `python3 -B deploy/lite3/package.py /tmp/lite3-source.tar.gz`。只导出当前提交，目标文件必须不存在。解包后可按 `lite3-source.json` 核对文件摘要、依赖、入口和目标。按[现场台说明](../navigation/platform/nav_platform/patrol_console/README.md)在独立目录构建与检查，禁止覆盖在用版本。当前输出为 `ws/.profiles/robot/install`。没有 ARM64 实机安装或运动放行。

现场图和巡航草稿分别使用 `lite3.site/v1` 与 `lite3.patrol/v1`。新草稿通过 `serve-pair` 在本地逐段预览后生成。`serve` 只读打开旧图，原草稿只按原现场图摘要显示。旧库在其他位置时，用 `python3 -B targets/lite3/migrate.py /旧库 /新历史库` 复制指定目录下的 `sites`、`patrols`，再用 `--store /新历史库 serve 图名` 查看。检查 `import.json` 和现场坐标依据。升级地图需重新选点验证，工具不会自动重绑。

## Gazebo 的迁移与安装检查

如有旧采集，在首次创建新库前从仓库根运行 `python3 -B targets/gazebo/migrate.py`。该命令只读旧 `data/maps`，核对世界、采集目录、坐标变换、点云与生成物摘要、任务和应用引用。有效副本与排除报告一起发布到 `data/gazebo`。遇已有目标目录即退出，重新演练请用独立副本和 `--root`。新部署没有旧库时，以开发用户创建 `data/gazebo` 后再启动 Compose。变更挂载需要重建相应容器，运行中不要替换。

仿真巡航文件为 `data/gazebo/tasks/<run_id>.patrol.json`。`gazebo.patrol/v1` 固定起点、点序、停留和圈数，通过 `gazebo.world/v1` 绑定世界文件和输入摘要。运行目录另存展开后的 BT 输入。HDL 观察栈仅取同一世界内最新已登记并核验的标准采集。旧版 `data/console` 运行记录和能力实验保留为历史证据，新服务不自动混读。

使用 Noetic 开发容器，在有 `data/third_party_profiles` 的完整源码树运行。选择新的工作区和输出目录。

```bash
source /opt/ros/noetic/setup.bash
ws=/data/ros1-slam/ws/gazebo
python3 -B tooling/build/target_workspace.py build --target gazebo --workspace "$ws" --jobs 2 --install
python3 -B deploy/x86/install.py --workspace "$ws" --output "$ws/console-a3"
```

安装器核验固定前缀、目标清单、组件与资源，复制已安装的场景和兼容配置。它在隔离目录检查仿真台入口、算法目录、三例 two_floor 静态规划和两点两圈任务输入，成功后写出 `manifest.json`。`install` 链接仍指向构建时的绝对前缀，保留两者才可复用。这份产物用于离线核验，不包含完整的外部场景服务、实验模型和历史验证工具。在线联调仍使用开发仓和 x86 容器。

## 兼容期与回退

`scripts/build/target_workspace.py`、`scripts/deploy/package_lite3.py`、`navigation/platform/nav_platform/patrol_console`、`subprojects/console/console` 的旧调用路径只做转发或保留开发回归。`robot` 和 `x86_sim` 仍是 Catkin 身份。调用方切换且干净安装和回归复验通过后移除旧入口。回退使用 `c36138af` 的独立源码和原资产目录。保留新版数据与报告，切勿用旧库覆盖新库。
