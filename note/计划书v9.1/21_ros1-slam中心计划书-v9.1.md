# 21 · ros1-slam 中心计划书（v9.1 准备稿）

> 2026-11-30 CST · R0-01 准备材料，待主理人审阅。

## 项目定位与设计依据

以真实机器人的自主导航为生产目标。Navigation、Gazebo Simulation、Visualization、Mission Console、MuJoCo Locomotion Lab 和 Website 各自具有可验证的边界。ROS1/Noetic、Catkin、现有算法与实验资产按目标职责、数据所有权和证据适用范围选择复用、重构、替换或退役。[总体设计](https://app.notion.com/p/42680c1f022081428361fdf0046c6593) · [专项 13 冻结审查](https://app.notion.com/p/42780c1f022081638d95ef419525bc86)

## 当前工程基线与目标架构差距

R0-01 在 196 主工作区 `/home/jack/ysc-code/ros1-slam` 取证。架构审查点为 `562ee3de`，当次工作机 HEAD 为 `f4e4ecd7`；两者间业务树的变化是 `5c6376af` 补登记 start_relay。此后入仓的准备稿由 Git 另行追踪。取证时 Bridge epoch 为 1756，holder 为空，未结束卡为零。BT01～04 已获本机正式放行；真实跨机 BT05 仍为 NOT_RUN。[基线、交接与 CI 证据](../进度/00_专题/00_v9.1_R0-01_准备审查_2026-11-30.md#当前工程基线与目标架构差距)

当前源码存在算法反向导入平台、BT 发布停止速度、Console 直接发 ROS 消息等接缝；sim/dev 实际构建产物位于 Docker 命名卷。各项源码证据、组件处置和对应施工包见[22 架构与接口差距](22_架构与接口契约.md)。

## 阶段与授权

原施工阶段依次为 R0 准备与放行、R1 公共基础、R2 控制链、R3 算法与机器人、R4 六系统独立交付、R5 回归与交付。各含 5、5、6、6、7、3 个工作包。认领以原 DAG 的 AND 前置为准，保留 AR、X、OPN 原编号。设计由主理人签发后受控同步 Git；业务进入 R1 还须 R0-05 的原五项裁定、回退基线和独立复核。[唯一施工计划](https://app.notion.com/p/42780c1f02208140ad12e23c614ccdc7) · [落册与切换](25_v9.1执行与迁移规则.md)
