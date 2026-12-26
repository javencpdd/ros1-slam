# 第三方源码路径与自建图导航回归

> 最新更新时间：2026-12-27 CST。任务 `T-20261226-32`，基础提交 `dede6cbd`。

## Docker 与第三方源码

- Compose 清空旧镜像继承的外部源码变量。构建器按现行目录布局跳过以前镜像中的重复源码路径。显式添加的其他来源仍参与包名冲突检查。FAR 从在用算法索引移到退役记录。
- 先完整构建 Noetic x86 镜像，然后验证安装态和隔离 ROS master。最终镜像在已编译的镜像上纳入本批 Python 与 launch 修改，复核文件字节与源码一致。六个容器均已使用 `ros1-slam:noetic-sim-t32-final`，镜像 ID 为 `sha256:d41049d9a2355fea87eed415415e258179f21b895c3238e543af7b241c9807bc`。
- 三个开发和仿真容器都通过安装校验，x86 仿真解析 48 包，旧外部根与缓存冲突均为零。机器人目标只核到 35 包的计划。Web 返回 HTTP 200，ROS master 看到 `/rosbridge_websocket`。本机安装空间固定在 `data/archive/x86_sim_t32_final/ws`，旧安装和镜像可供回退。相关命令见 [Docker 说明](../../../../docker/README.md)。
- 独立复核后的 PCT 节点与两份地图工具先在隔离容器的安装路径验证，再更新到三容器共用的安装树。开发、仿真和可视化容器内的三个文件均与隔离验证版本一致。校验值见 `data/console/t32_isolation/runs/installed_guards.json`。

## 地图、坐标和接线

- 转换核对采集世界、PCD 文件尺寸、SHA-256 和坐标变换。转换器在隔离目录生成地图，结果与采集声明一致并找到可达默认目标后才登记。Console、PCD 转换与支撑面外扩共用登记锁，已登记自建图的版本和文件在命令行首次写出前受检查。
- 隔离容器用原 M1 点云复验了命令行转换。私有目录成功生成支撑图，随后用已有自建图任务路径及版本登记做反控，两个命令都拒绝覆盖，原登记和任务文件的字节保持一致。回执见 `data/console/t32_isolation/runs/cli_publication_guards.json`。
- 本机登记了 `selfbuilt_m1_map2026122301`。输入为 M1 场景的 Super-LIO 采集 `m1_world/map2026122301`。默认路线选到了可达的较近目标。该条目和对应文件依赖本机采集数据，属于运行配置。
- 两层 PCD 原始 SHA-256 为 `dac7cd50e16b508e9b54fb1397b09fab4c19bd87018b14bf9ae660975f6ee55f`。新转换保留上下层，消解相邻台阶的重叠格，并检查留下的邻接边界。输出有 17 个支撑面、158 个障碍。Support 和 PCT 在同一图上分别得到 54 点和 52 点的上下行路径，均有 10 次跨面连接。选中路径的跨面 XY 步长最大为 0.20 m。
- 自建图的四种组合可从 Console 下发。Native 接收带地图和任务身份的 Route，并按任务的位置容差判断到达。SCAN 的 Path 模式补订实际 B 样条。固定几何场景仍用于原有回归。
- PCT 的 Route 绑定模式只接收原子任务入口。隔离 ROS 实跑在同一张实测两层图上发布 11 点 Route，地图版本和任务身份均匹配。普通 PCT 部署在接手原子任务前仍可接收旧式规划请求。
- 控制台在自建图 runner 退出成功且结果文件确认到达后显示「已到达，未独立验收」。API 返回 `execution_ok=true`、`acceptance_status=not_evaluated` 和 `success=null`。历史记录只有退出码时，页面显示「运行已结束，未独立验收」。

## Gazebo 回归

各次执行使用隔离 master，且窗前置通过。定位输入是 Gazebo 载体位姿。独立判据与原始轨迹均保留。

| 场景 | 组合 | 结果 |
| --- | --- | --- |
| 自建图同层 | Support + local_native | PASS。距终点约 0.122 m，5 条本地轨迹绑定 Route |
| 自建图同层 | PCT + local_native | PASS。距终点约 0.130 m，5 条本地轨迹绑定 Route |
| 自建图同层 | Support + SCAN、PCT + SCAN | 两组均到达停车，载体位姿扫掠通过。独立验收 FAIL，Path 模式缺少 Route 身份，预测样条有采样点超出实测支撑容差 |
| 自建图上楼 | Support + local_native | 载体到达。独立验收 FAIL，阶间存在超出实测支撑容差的位姿 |
| 自建图下楼 | PCT + local_native | FAIL。全局有路，局部锁存 `E_LOCAL_COLLISION`，距目标约 8.09 m |
| 原图无跨层路线反控 | Support + local_native | PASS。规划报无路，169 条采样命令均为零，载体保持起点 |

从 Console API 向已登记的 M1 自建图实际下发 Support + local_native。HTTP 返回 202，载体到达后距目标约 0.130 m，结果保留地图版本、采集 SHA-256 和未独立验收状态。原始回执为 `data/console/t32_isolation/runs/console_mapped_m1_smoke.json`。

全量构建和安装校验通过。Console 148 项、构建器 42 项、构建入口 8 项（另有 5 项跳过）、坐标和资产检查 20 项、PCT 17 项及 SCAN bridge 5 项通过。第三方路径和覆盖面检查 9 项通过，文档索引和 lint 通过。复核覆盖了原子目标、实际轨迹订阅、登记并发和结果状态，并保留了失败样本。

可复核读数见本目录的 `summary.json`。原始轨迹、窗前置记录、逐次应用结果和采集转换文件在本机 `data/console/t32_isolation/`。日志命名按 `final-<全局>-<局部>-<用例>` 和 `no-route-control`。

## 仍待验证

跨层物理执行、SCAN 的 Route 约束以及配对同源 PCD 的估计定位闭环仍需验收。以本机 M1 自建图执行配置预检，`carrier` 通过。仅改定位源时，`faster_lio`、`mcl_3dl` 和 `ndt` 均被载体夹具检查拒绝，`hdl` 不在该应用入口的定位源枚举中。估计定位需要独立运行图与匹配的雷达、IMU、里程计和地图坐标。MCL 的仿真配置默认使用真值里程计。此次验证范围限 Gazebo，真机未运行。
