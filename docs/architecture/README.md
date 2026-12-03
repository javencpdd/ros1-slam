# 正式设计基线与架构附录

> 最新更新时间：2026-12-03 CST · `ROS1-SLAM-v9.1-20261130` · [入口与授权](../../note/计划书v9.1/README.md) · [逐页映射](版本映射.json)

## 签发正文

| 对象 | 受控文件 |
| --- | --- |
| 总体 | [ROS1-SLAM｜总体系统架构设计基线](总体系统架构设计基线.md) |
| 01 | [01｜多组件运行平台与 BT 编排架构](01_多组件运行平台与BT编排架构.md) |
| 02 | [02｜算法组件库与公共接口架构](02_算法组件库与公共接口架构.md) |
| 03 | [03｜地图管理与同源异视图架构](03_地图管理与同源异视图架构.md) |
| 04 | [04｜机器人适配与传感器接口架构](04_机器人适配与传感器接口架构.md) |
| 05 | [05｜安全与运行监督架构](05_安全与运行监督架构.md) |
| 06 | [06｜主系统测试方案与评价架构](06_主系统测试方案与评价架构.md) |
| 07 | [07｜Gazebo 仿真与桥接架构](07_Gazebo仿真与桥接架构.md) |
| 08 | [08｜Visualization 独立可视化系统架构](08_Visualization独立可视化系统架构.md) |
| 09 | [09｜Mission Console 任务控制台架构](09_MissionConsole任务控制台架构.md) |
| 10 | [10｜MuJoCo 独立运动能力实验架构](10_MuJoCo独立运动能力实验架构.md) |
| 11 | [11｜Website 与文档发布架构](11_Website与文档发布架构.md) |
| 12 | [12｜构建部署与依赖管理架构](12_构建部署与依赖管理架构.md) |
| 13 | [13｜总体架构整合与冻结审查](13_总体架构整合与冻结审查.md) |
| 32 个原工作包 | [ROS1-SLAM 项目重构总体施工计划](施工计划.md) |

Git 正文以签发提交固定。源审查点、Notion 页面与双摘要见映射清单。原文的现场状态保留审查时点，R0-01 已认可，R0-02 待主理人明确授权。实际源码与生产端口查[项目架构与目录](../../note/架构/项目架构与目录.md)。

## 历史架构附录与图源

| 补充材料 | 用途 |
| --- | --- |
| [current-2026-11-15.md](current-2026-11-15.md) | 11-15 历史拓扑：单一主仓+subprojects、BT 取消/恢复/多目标、标准接口、门禁现状与设计评价（[证据索引](current-2026-11-15.evidence.md)） |
| [current-2026-11-14.md](current-2026-11-14.md) | 11-14 三仓物理拆分与 BT A/B/C 切片时点 |
| [current-2026-11-13.md](current-2026-11-13.md) | 11-13 三项目边界、全量源码分层/命令链/功能盘点（[证据索引](current-2026-11-13.evidence.md)） |
| [current-system.md](current-system.md) | 早期当前态系统建模与命令链分析 |
| [algorithm-swap.md](algorithm-swap.md) | 建图、定位、全局、局部和中间件替换机制分析 |
| [target-framework.md](target-framework.md) | 目标框架与差距分析 |
| [framework-v0.md](framework-v0.md) | YAML 组件图、运行装配和 MapDelta 的设计说明 |
| [framework-selector.html](framework-selector.html) | 图形化选配示例；不据此证明现场组件可运行 |
| [architecture-ros1-slam.html](architecture-ros1-slam.html) | 早期建模结果的单页展示 |
| [evidence.md](evidence.md) | 建模时使用的 sourceRefs、置信度与未知项 |

| 图 | 源文件 | 派生图 |
| --- | --- | --- |
| 单一主仓+subprojects 与运行拓扑（11-15） | [monorepo-2026-11-15.dot](diagrams/monorepo-2026-11-15.dot) | [SVG](diagrams/monorepo-2026-11-15.svg)、[PNG](diagrams/monorepo-2026-11-15.png) |
| BT 编排/取消/恢复/多目标（11-15） | [bt-orchestration-2026-11-15.dot](diagrams/bt-orchestration-2026-11-15.dot) | [SVG](diagrams/bt-orchestration-2026-11-15.svg)、[PNG](diagrams/bt-orchestration-2026-11-15.png) |
| 三项目边界与运行拓扑（11-14 复核时点） | [three-projects-2026-11-13.dot](diagrams/three-projects-2026-11-13.dot) | [SVG](diagrams/three-projects-2026-11-13.svg)、[PNG](diagrams/three-projects-2026-11-13.png) |
| 系统上下文（11-12 时点，历史对照） | [system-context-2026-11-12.dot](diagrams/system-context-2026-11-12.dot) | [SVG](diagrams/system-context-2026-11-12.svg)、[PNG](diagrams/system-context-2026-11-12.png) |
| SCAN＋BT 链（11-12 时点，历史对照） | [scan-bt-chain-2026-11-12.dot](diagrams/scan-bt-chain-2026-11-12.dot) | [SVG](diagrams/scan-bt-chain-2026-11-12.svg)、[PNG](diagrams/scan-bt-chain-2026-11-12.png) |
| 系统上下文 | [system-context.dot](diagrams/system-context.dot) | [SVG](diagrams/system-context.svg)、[PNG](diagrams/system-context.png) |
| 运行与模块分层 | [system-runtime.dot](diagrams/system-runtime.dot) | [SVG](diagrams/system-runtime.svg)、[PNG](diagrams/system-runtime.png) |
| 命令与反馈链 | [command-path.dot](diagrams/command-path.dot) | [SVG](diagrams/command-path.svg)、[PNG](diagrams/command-path.png) |

在仓库根执行以下命令可重绘；需 Graphviz 与可用的中文字体（原图使用 `Noto Sans CJK SC`）：

```bash
cd docs/architecture/diagrams
for f in system-context system-runtime command-path system-context-2026-11-12 scan-bt-chain-2026-11-12 three-projects-2026-11-13 monorepo-2026-11-15 bt-orchestration-2026-11-15; do
  dot -Tsvg "$f.dot" -o "$f.svg"
  dot -Tpng -Gdpi=110 "$f.dot" -o "$f.png"
done
```

图的绿色/橙色/蓝色/灰色/红色及实虚线表示原材料中的运行、实验、设计、待接与 L2 边界；它们不是本轮重新验收的结果。版本成果及相较上版改进见[成果总览](../../note/进度/00_总览.md)，旧批次定位见[审计索引](../../note/进度/01_批次.md)，当前任务和交接以 `.ai` 为准。
