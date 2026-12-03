# v9.1 正式技术文档

> 最新更新时间：2026-12-03 CST · `ROS1-SLAM-v9.1-20261130`

[正式设计目录](architecture/README.md)收总体、01～13 及[施工计划](architecture/施工计划.md)。[版本映射](architecture/版本映射.json)登记每一页的 Notion 身份、时点、签发依据与 SHA-256。设计正文中的审查记录按其原时点阅读。R0 放行、各阶段证据和当前工作包见[计划书 21～25 的实施进度快照](../note/计划书v9.1/README.md#实施进度快照)。

源码实物查[项目架构与目录](../note/架构/项目架构与目录.md)，原实验与判据查[进度与证据](../note/进度/README.md)。计划和运行状态由不同证据支持。

本次签发实施修订采用目标目录优先、逐组件迁移构建与验证。原 32 包及 AND 前置由同一[施工计划](architecture/施工计划.md)管理。[同步核验](../note/进度/00_专题/00_v9.1_渐进目录迁移正式裁决同步_2026-12-03.md)

## 历史模型、拓扑与图源

| 文件 | 身份 | 何时读 |
| --- | --- | --- |
| [current-2026-11-15.md](architecture/current-2026-11-15.md) | 2026-11-15 拓扑快照 | 查当时单仓结构 |
| [current-2026-11-14.md](architecture/current-2026-11-14.md) | 时点快照：三仓物理拆分那一天 | 想追分仓动作与判据 |
| [current-2026-11-13.md](architecture/current-2026-11-13.md) | 时点快照：目录迁移与删除卡片复核（§7、§8） | 想追某次迁移的逐项复核 |
| [framework-v0.md](architecture/framework-v0.md)、[target-framework.md](architecture/target-framework.md) | 2026-10-30 的建模与目标框架分析 | 想看设计出发点，不看执行状态 |
| [three-repos-migration-2026-11-14.md](architecture/three-repos-migration-2026-11-14.md) | 分仓迁移设计稿 | 想复原迁移方案 |
