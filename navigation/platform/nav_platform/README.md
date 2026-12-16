# nav_platform · 配置装配、规划与运行适配

> 最新更新时间：2026-11-30 CST。本次为文档与源码核对；验收状态以[项目进度](../../../../note/进度/README.md)为准。

本包保存 v8 平台自研代码：组件契约、注册与组合、进程编排、地图表征、全局/局部规划、ROS 适配和回归工具。计划与设计文档在[计划书 v9.1](../../../../note/计划书v9.1/README.md)，历史运行证据在[进度入口](../../../../note/进度/v8/README.md)。

普通运行依赖不含 Gazebo；活动 carrier/独立评价仿真入口由 [simulation](../../../../subprojects/simulation/ws/src/simulation/README.md) 声明并提供。原源码/launch 继续作为仿真测试兼容路径，仅支持 source/devel，尚未完成 install-only 拆包；[目标构建](../../../../tooling/build/README.md) 分离 Lite3 与 x86 清单闭包，目标环境编译仍未验证。

## 从哪里开始

| 目录 | 当前职责 |
| --- | --- |
| [framework](framework/README.md) | app/task/map registry、v3 执行域 manifest 与 graph、Assembly 运行、选面/可视化、安全接线与热替换 |
| [contracts](contracts/README.md) | manifest/robot/map/task/map_delta 契约与语义校验；map v1/v2/v3 |
| [registry](registry/README.md) / [composer](composer/README.md) | 注册、证据与溯源分离、角色/地图/运动学兼容和确定性锁 |
| [orchestrator](orchestrator/README.md) | 任务生命周期、条件就绪、进程回收、停止链和预算 |
| [adapters](adapters/README.md) | 消息匹配、信息损失声明、定位跟踪/租约与 A6 恢复接口 |
| representation（R3-03 已迁 `navigation/maps` 与 `navigation/algorithms/perception/semantic`） | 多层支撑图、真实格集、版本/增量/持久化、语义地图与 ROS 查询 |
| planner（R3-01/R3-SPATIAL 已迁 `navigation/algorithms/planning/global/spatial/support`） | 支撑图有界 A*、障碍/净空、ROS 服务和话题接口 |
| local_planner（R3-02 已迁 `navigation/algorithms/planning/local/spatial/local_native`） / [validator](validator/README.md) | 原生三维局部规划、三维命令与安全仲裁接口、独立轨迹/跟踪检查 |
| [boundary](boundary/README.md) | UDP 命令/遥测适配、仿真端点、记录与回放 |
| [scenarios](scenarios/README.md) / [probe_mode3](probe_mode3/README.md) | SC01—SC14 定义与独立评价；SCAN 接缝数学探针 |
| [configs/robot](configs/robot/README.md) | Lite3 app/graph/局部配置模板与现场边界 |
| calibration（`regression/calibration.py`） / `regression/` / `delivery/` | 冻结定标、运行矩阵、规模曲线与复现清单 |

`framework/fixtures/manifests/`、`graphs/`、`apps/` 中既有测试替身，也有实际运行装配输入；按 manifest 的 launch 和证据逐件判断，不能把整个 fixtures 当作可删样例。

## 使用入口

在仓根执行（Python 工具按源码路径导入；本包 CMake 只声明 catkin 包，不安装 Python 模块）：

```bash
python3 -B navigation/platform/nav_platform/framework/cli.py check \
  navigation/platform/nav_platform/framework/fixtures/manifests \
  navigation/platform/nav_platform/framework/fixtures/graphs/graph_3d_cache.yaml
python3 -B navigation/platform/nav_platform/framework/nodes/app_runner.py \
  --app navigation/platform/nav_platform/framework/fixtures/apps/nist_sensor_3d.yaml
```

组件运行域由 manifest/v3 的 `execution.modes/robot_id` 显式声明；graph/app 传递 `execution_mode/robot_id`，plan 使用 `assembly_plan/v2`。旧 v2 清单和未声明旧图继续用于离线分析，不能据静态兼容启动硬件。运行守卫详见 [framework](framework/README.md)。

第二条缺省为 dry-run。`--execute` 会启动实际 ROS/仿真进程，运行前按[作业单](../../../../note/计划书v9.1/25_v9.1执行与迁移规则.md)准备隔离环境。完整 app、建图与交互用法见 [framework](framework/README.md)、[Docker 运行指南](../../../../docker/README.md)。本机地图与 `*.local.app.yaml` 各机独立。

离线测试按模块运行，例如：

```bash
python3 -B navigation/platform/nav_platform/contracts/test_contracts.py
python3 -B navigation/algorithms/planning/global/spatial/support/tests/test_support_planner.py
python3 -B navigation/algorithms/planning/local/spatial/local_native/tests/test_local_native.py
python3 -B navigation/platform/nav_platform/framework/tests/test_preflight.py
```

测试数量随源码变化；本文不把旧批次数或文档更新时间作为新的运行结果。

## 已接入与未接入的范围

命名端口 graph/Assembly 已有三维全局/局部规划、地图增量和仿真载体入口；2D 导航栈已随 R3-06F 退役并从注册声明/启动链清理。Gazebo 运动学 carrier、Gazebo 动态方盒和 MuJoCo 四足接触实验各有独立范围，见[架构说明](../../../../note/架构/项目架构与目录.md)。

旧注册表 `registry/data/manifests/` 中的 SCAN 与 3D 组件条目主要用于声明、组合与接线检查：这些声明**未接入**命名端口图的实际启动，不能凭登记即计为运行支持。framework 中另有安全仲裁/测试替身组件；2D DWA/TEB/NavFn/MBF 导航栈及已退役的 2D 声明条目已清理。

NDT 包 [ndt_odom_monitor](../../algorithms/localization/ndt_odom_monitor/README.md)（R3-06G 自 `v8_ndt_odom` 更名迁入定位域）仍仅为 monitor，不承担连续导航定位。formal、真机与各 A 项状态统一查[进度](../../../../note/进度/README.md)，本文件不签署验收。
