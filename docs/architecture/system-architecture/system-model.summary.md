# 系统架构 · 摘要

> 代码基线 `06ad7450` · 生成 2026-12-22 · 静态追踪，无运行时重跑。

## 一句话

这是一个 **ROS1 Noetic 的 3D 导航系统**：`navigation/` 是主源码根，`subprojects/simulation` 提供独立 Gazebo 仿真，`subprojects/console` 提供 host-only 任务台；运行链由 BT + nav_platform 装配，Support/Local Native 是默认规划，PCT/SCAN 是可选项，`navigation_safety` 是唯一最终速度仲裁与 `/cmd_vel` 写者；构建由 target_workspace 生成隔离代际，验证与证据在 `navigation/verification`、`scripts/verify`、`note/进度`。

## 重要关系

1. **两条装配链并存**：传统 `bringup/mode_*.launch` 与 v8 配置驱动的 `manifest → graph → Assembly → ProcessRunner`；二者复用算法、传感器与安全组件。Assembly 只管进程生命周期，数据/命令走 ROS 话题，不把规划循环搬进 Python。
2. **主机面与运行面分离**：Console agent/UI 只做白名单启停、只读订阅和任务下发；`web/`、`data/console` 是 host-only，不进 Lite3/M20 target 或机器人镜像。
3. **仿真与真机边界分离**：`subprojects/simulation` 是独立 catkin 工作区，Gazebo carrier 是运动学载体；真机 Lite3 通过 drivers/carrier/步态边界接入，ARM/真机仍 NOT_RUN。
4. **规划默认与备选**：全局默认 Support A*；PCT 是 Console two_floor 可选多层 tomogram 实验；局部默认 Local Native；SCAN 通过 `scan_local_graph` + `scan_local_bridge` 作为可选 local 角色。FAR/SCAN-BT 已退役。
5. **安全是单点**：`navigation_safety` 是唯一最终运动授权和 `/cmd_vel` 写者；候选速度先过时延/定位/步态/限幅/仲裁，再做停止链；Console 不写 ROS。
6. **数据与能力分层**：`navigation/interfaces` 定义公共 schema；`navigation/maps` 管注册/版本/摘要/查询/缓存/增量；`traversability_map/v1` 是可选能力视图，默认未接，`lite3_robot_v2` 能力块 declared+prohibited。
7. **构建与证据是架构的一部分**：`tooling/build` 从 navigation + simulation 生成 `workspaces/navigation/<target>/<abi>/<key>`；`install.ready/identity` 绑定源码、环境与 profile；验证/门禁与 note 证据独立观察运行链。

## 当前状态

- 默认链：`mode_sim_bt.launch` 固定 support + local_native。
- 全局：Support（默认）；PCT（Console two_floor 可选实验）。
- 局部：Local Native（默认）；SCAN（可选 local 角色）。
- 仿真：Gazebo 分仓；Lite3/M20/ARM/真机按现有记录 NOT_RUN/不支持。
- 已退役：FAR/far_planner/visibility_graph_msg、scan_bt_nav/scan_far_sim/scan_bt_bridge/far_scan_bridge、P4 HDL suite（2026-12-22）。

## 未知与验证缺口

- 真机/ARM 运行、M20 硬件协议、真实四足接触动力学：未验证/NOT_RUN。
- Console 远程认证/跨机：OPN-06 约束内仍为有限开放；不要当生产安全边界。
- 能力视图是 x86_sim scoped exception；policy 文件改动会改变 `policy_sha256` 并使既有视图 preflight 失败，必须同步重建。
- 工作区里的 `workspaces/` 是构建产物，不是源码；本页不把其存在当运行验收。
- 行号/清单以当前工作树为准；代码变动后重算并重生成。

## 文件

- [system-architecture.html](system-architecture.html)：交互入口（系统全景 / 运行时链 / 源码分层 / 证据）。
- `system-landscape.dot|svg`、`system-runtime.dot|svg`、`system-layers.dot|svg`：可维护图源/渲染。
- [system-model.evidence.md](system-model.evidence.md)：节点/边证据。
- `build_page.py`：交互页生成器。
